"""Multi-step incremental 0xA8 characterization of the bench MS12025 V3."""

from __future__ import annotations

import statistics
import sys
import time
from dataclasses import dataclass, field
from typing import Callable, Sequence

from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.cli.incremental_position import POST_COMMAND_SAMPLE_OFFSETS_S
from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError, CommunicationError, DryRunError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import (
    DLC,
    MultiTurnAngle,
    build_incremental_angle,
    build_stop,
    payload_hex,
)
from acrobat.runlog import (
    CsvLogger,
    collect_metadata,
    create_run_directory,
    utc_now_iso,
    write_config_snapshot,
    write_json,
)
from acrobat.safety import (
    FIRST_CHARACTERIZE_MAX_COMMANDS,
    FIRST_CHARACTERIZE_SESSION_S,
    FIRST_INCREMENTAL_SPEED_DPS,
    FIRST_OPERATION_TIMEOUT_S,
    operation_timeout_s,
    require_healthy_state1,
    validate_characterization_sequence,
    warn_and_countdown,
)

CHARACTERIZE_MODES: dict[str, tuple[float, ...]] = {
    "bidirectional-repeatability": (0.25, -0.25, 0.25, -0.25, 0.25, -0.25),
    "positive-repeatability": (0.25, 0.25, 0.25),
    "negative-repeatability": (-0.25, -0.25, -0.25),
    "step-linearity": (0.10, -0.10, 0.25, -0.25),
}

DEFAULT_MODE = "bidirectional-repeatability"
OPERATOR_CONFIRM = "CONFIRM"
STARTUP_DRAIN_S = 0.08
STARTUP_DRAIN_POLL_S = 0.01
STOP_RESIDUE_DRAIN_S = 0.08

CSV_FIELDS = (
    "timestamp_utc",
    "monotonic_s",
    "event",
    "step",
    "requested_delta_deg",
    "speed_dps",
    "direction",
    "can_id",
    "dlc",
    "payload_hex",
    "command",
    "voltage_v",
    "error_byte",
    "angle_deg",
    "angle_lsb",
    "sample_offset_s",
    "settled_delta_deg",
    "command_error_deg",
    "direction_matched",
    "note",
)


@dataclass
class StepRecord:
    step: int
    requested_delta_deg: float
    command_hex: str
    completed: bool = False
    preflight_voltage_v: float | None = None
    preflight_error_byte: int | None = None
    postflight_voltage_v: float | None = None
    postflight_error_byte: int | None = None
    start_angle_deg: float | None = None
    start_angle_lsb: int | None = None
    samples: list[dict[str, float | int]] = field(default_factory=list)
    settled_angle_deg: float | None = None
    settled_delta_deg: float | None = None
    post_stop_angle_deg: float | None = None
    command_error_deg: float | None = None
    direction_matched: bool | None = None
    motion_reply_hex: str | None = None
    stop_sent: bool = False
    settling_change_deg: float | None = None


def planned_characterization_sequence(mode: str) -> tuple[float, ...]:
    """Return the hard-coded 0xA8 deltas for *mode* (at most six commands)."""

    if mode not in CHARACTERIZE_MODES:
        raise SafetyError(
            f"Unknown characterization mode {mode!r}. Choose: "
            + ", ".join(CHARACTERIZE_MODES)
        )
    sequence = CHARACTERIZE_MODES[mode]
    if len(sequence) > FIRST_CHARACTERIZE_MAX_COMMANDS:
        raise SafetyError(
            f"Mode {mode} plans {len(sequence)} commands; cap is "
            f"{FIRST_CHARACTERIZE_MAX_COMMANDS}"
        )
    return sequence


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "Characterize the bench MS12025 V3 with bounded incremental 0xA8 steps. "
        "Default is dry-run. Requires --confirm-characterization. "
        "Pass --live to open CAN. Does not send 0x88, 0xA0, 0xA1, 0xA2, or 0xA4. "
        "Reports internal motor-angle only, not output-shaft accuracy."
    )
    parser.add_argument(
        "--mode",
        choices=tuple(CHARACTERIZE_MODES),
        default=DEFAULT_MODE,
        help=f"Planned 0xA8 sequence (default: {DEFAULT_MODE})",
    )
    parser.add_argument(
        "--confirm-characterization",
        action="store_true",
        help="Required acknowledgement that this process may command motion.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Open CAN and transmit. Without this flag the tool is dry-run.",
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)

    if not args.confirm_characterization:
        print(
            "Refusing characterization: pass --confirm-characterization. "
            "No CAN bus was opened and no frames were sent.",
            file=sys.stderr,
        )
        return 2

    dry_run = (not args.live) or bool(args.dry_run)

    try:
        config = load_cli_config(args)
        sequence = planned_characterization_sequence(args.mode)
        validate_characterization_sequence(
            sequence, config.safety, armed=True, speed_dps=FIRST_INCREMENTAL_SPEED_DPS
        )
    except AcrobatError as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2

    return run_actuator_characterize(
        config,
        mode=args.mode,
        sequence=sequence,
        dry_run=dry_run,
    )


def run_actuator_characterize(
    config: BenchConfig,
    *,
    mode: str,
    sequence: Sequence[float],
    dry_run: bool,
    countdown_fn: Callable[..., None] | None = None,
    confirm_fn: Callable[[], str] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
    drain_window_s: float | None = None,
    drain_sleep_fn: Callable[[float], None] | None = None,
    drain_monotonic_fn: Callable[[], float] | None = None,
) -> int:
    """Run the planned 0xA8 sequence. CAN opens only when dry_run is False."""

    speed_dps = FIRST_INCREMENTAL_SPEED_DPS
    packed = [
        build_incremental_angle(angle_deg=delta, speed_dps=speed_dps)
        for delta in sequence
    ]
    step_timeout_s = operation_timeout_s(config.safety)
    countdown_s = max(5.0, float(config.safety.motion_countdown_s))
    do_countdown = countdown_fn or warn_and_countdown
    drain_window = STARTUP_DRAIN_S if drain_window_s is None else float(drain_window_s)
    do_drain_sleep = drain_sleep_fn or time.sleep
    do_drain_monotonic = drain_monotonic_fn or time.monotonic

    run = create_run_directory(config, "actuator_characterize")
    write_config_snapshot(run, config)
    metadata = collect_metadata(
        config,
        test_name="actuator_characterize",
        dry_run=dry_run,
        armed=True,
        extra={
            "mode": mode,
            "sequence_deg": list(sequence),
            "speed_dps": speed_dps,
            "command_hex": [payload_hex(item) for item in packed],
            "layout": "LK V2.35 / pyLKMotor incremental_position_control",
            "measurement": (
                "internal motor-angle characterization; "
                "not external output-shaft accuracy"
            ),
            "step_timeout_s": step_timeout_s,
            "session_cap_s": FIRST_CHARACTERIZE_SESSION_S,
            "max_commands": FIRST_CHARACTERIZE_MAX_COMMANDS,
            "sample_offsets_s": list(POST_COMMAND_SAMPLE_OFFSETS_S),
            "startup_drain_s": drain_window,
            "stop_residue_drain_s": STOP_RESIDUE_DRAIN_S,
        },
    )
    write_json(run.metadata_path, metadata)

    print("Acrobat actuator_characterize (0xA8 only)", flush=True)
    print("  INTERNAL MOTOR-ANGLE characterization — not output-shaft accuracy")
    print(f"  config: {config.source_path}")
    print(
        f"  command ID: 0x{config.motor.command_id:03X}  "
        f"response ID: 0x{config.motor.response_id:03X}"
    )
    print(f"  mode: {mode}")
    print(f"  dry-run: {dry_run}  (default dry-run; --live required for CAN)")
    print(f"  step timeout: {step_timeout_s:.1f} s  session cap: {FIRST_CHARACTERIZE_SESSION_S:.0f} s")
    print(f"  max powered 0xA8: {len(sequence)} / {FIRST_CHARACTERIZE_MAX_COMMANDS}")
    print("  planned sequence:")
    for index, (delta, command) in enumerate(zip(sequence, packed), start=1):
        print(f"    {index}. {delta:+.2f} deg @ {speed_dps:.1f} deg/s  {payload_hex(command)}")
    print(
        "  after each 0xA8: 0x92 at "
        + ", ".join(f"+{offset:g} s" for offset in POST_COMMAND_SAMPLE_OFFSETS_S)
        + ", then State 1, then 0x81"
    )
    print(
        f"  startup RX drain: {drain_window * 1000:.0f} ms non-blocking "
        "(leftover frames are residue, not replies)"
    )
    print(
        f"  before each step and after completed steps except the last: "
        f"{STOP_RESIDUE_DRAIN_S * 1000:.0f} ms drain; "
        "only exact 0x81 cleanup residue is ignored"
    )
    print("  this tool never sends 0x88, 0xA0, 0xA1, 0xA2, or 0xA4", flush=True)
    print(f"  run dir: {run.path}", flush=True)

    records: list[StepRecord] = []
    abort_reason: str | None = None
    initial_angle_deg: float | None = None
    exit_code = 0
    startup_drain: list[dict[str, object]] = []
    stop_residue_drain: list[dict[str, object]] = []

    with CsvLogger(run.csv_path, CSV_FIELDS) as csv_log:
        for index, (delta, command) in enumerate(zip(sequence, packed), start=1):
            _csv_row(
                csv_log,
                event="plan",
                step=index,
                requested_delta_deg=delta,
                speed_dps=speed_dps,
                payload=command,
                command=command[0],
                can_id=config.motor.command_id,
                note="planned incremental 0xA8",
            )

        if dry_run:
            summary = _build_summary(
                mode=mode,
                sequence=sequence,
                records=records,
                dry_run=True,
                abort_reason=None,
                initial_angle_deg=None,
                startup_drain=startup_drain,
                stop_residue_drain=stop_residue_drain,
                run_dir=str(run.path),
                csv_path=str(run.csv_path),
            )
            summary["ok"] = True
            summary["note"] = "dry-run: no CAN open, no transmit, no countdown"
            write_json(run.summary_path, summary)
            print("Dry-run: planned 0xA8 sequence only. CAN was not opened.", flush=True)
            print(f"  csv: {run.csv_path}")
            print(f"  json: {run.summary_path}")
            return 0

        do_countdown(
            countdown_s,
            message=(
                f"About to run {len(sequence)} incremental 0xA8 steps "
                f"({mode}) on 0x{config.motor.command_id:03X} "
                f"({config.motor.name}). Type {OPERATOR_CONFIRM} after countdown."
            ),
        )
        typed = (confirm_fn or _prompt_confirm)()
        if typed != OPERATOR_CONFIRM:
            print(
                f"Refusing live motion: expected exactly {OPERATOR_CONFIRM!r}. "
                "CAN was not opened.",
                file=sys.stderr,
            )
            summary = _build_summary(
                mode=mode,
                sequence=sequence,
                records=records,
                dry_run=False,
                abort_reason="operator_did_not_confirm",
                initial_angle_deg=None,
                startup_drain=startup_drain,
                stop_residue_drain=stop_residue_drain,
                run_dir=str(run.path),
                csv_path=str(run.csv_path),
            )
            write_json(run.summary_path, summary)
            return 2

        try:
            with MotorCAN(config, armed=True, dry_run=False) as motor:
                # This CLI owns 0x81 (after each step and on abort). Do not also
                # send stop from MotorCAN.__exit__, and send it before disconnect.
                motor._stop_on_exit = False
                exit_stop = {"needed": True}
                session_deadline = monotonic_fn() + FIRST_CHARACTERIZE_SESSION_S
                startup_drain = _drain_startup_residue(
                    motor,
                    csv_log,
                    window_s=drain_window,
                    sleep_fn=do_drain_sleep,
                    monotonic_fn=do_drain_monotonic,
                )
                try:
                    for index, (delta, command) in enumerate(zip(sequence, packed), start=1):
                        if monotonic_fn() >= session_deadline:
                            raise CommunicationError(
                                f"Live session exceeded the {FIRST_CHARACTERIZE_SESSION_S:.0f}s cap"
                            )
                        exit_stop["needed"] = True
                        _drain_stop_residue(
                            motor,
                            csv_log,
                            response_id=config.motor.response_id,
                            step=index,
                            window_s=STOP_RESIDUE_DRAIN_S,
                            sleep_fn=do_drain_sleep,
                            monotonic_fn=do_drain_monotonic,
                            collected=stop_residue_drain,
                            phase="preflight",
                        )
                        record = _run_live_step(
                            motor,
                            csv_log,
                            config=config,
                            step=index,
                            delta_deg=delta,
                            speed_dps=speed_dps,
                            command=command,
                            step_timeout_s=step_timeout_s,
                            session_deadline=session_deadline,
                            sleep_fn=sleep_fn,
                            monotonic_fn=monotonic_fn,
                            mark_stopped=lambda: exit_stop.__setitem__("needed", False),
                            stop_residue_collected=stop_residue_drain,
                        )
                        records.append(record)
                        if initial_angle_deg is None:
                            initial_angle_deg = record.start_angle_deg
                        _print_step(record)
                        if index < len(sequence):
                            _drain_stop_residue(
                                motor,
                                csv_log,
                                response_id=config.motor.response_id,
                                step=index,
                                window_s=STOP_RESIDUE_DRAIN_S,
                                sleep_fn=do_drain_sleep,
                                monotonic_fn=do_drain_monotonic,
                                collected=stop_residue_drain,
                                phase="post_stop",
                            )
                except KeyboardInterrupt:
                    abort_reason = "interrupted"
                    exit_code = 130
                    print(
                        "Interrupted. Stop 0x81 is sent if CAN was opened.",
                        file=sys.stderr,
                    )
                except DryRunError as exc:
                    abort_reason = str(exc)
                    exit_code = 0
                    print(f"Dry-run: {exc}", file=sys.stderr)
                except SafetyError as exc:
                    abort_reason = str(exc)
                    exit_code = 1
                    print(f"State 1 / limit rejected: {exc}", file=sys.stderr)
                except AcrobatError as exc:
                    abort_reason = str(exc)
                    exit_code = 1
                    print(f"characterization aborted: {exc}", file=sys.stderr)
                except Exception as exc:
                    abort_reason = str(exc)
                    exit_code = 1
                    print(f"characterization aborted: {exc}", file=sys.stderr)
                finally:
                    if exit_stop["needed"]:
                        try:
                            motor.stop()
                            _flush_trace(csv_log, motor)
                            _csv_row(
                                csv_log,
                                event="stop",
                                note="exit-path 0x81",
                                payload=bytes((0x81, 0, 0, 0, 0, 0, 0, 0)),
                                command=0x81,
                                can_id=config.motor.command_id,
                                direction="tx",
                            )
                        except Exception:
                            print(
                                "Failed to send stop 0x81 during cleanup",
                                file=sys.stderr,
                            )
                        exit_stop["needed"] = False
        except KeyboardInterrupt:
            abort_reason = abort_reason or "interrupted"
            exit_code = 130
            print("Interrupted. Stop 0x81 is sent if CAN was opened.", file=sys.stderr)
        except AcrobatError as exc:
            abort_reason = abort_reason or str(exc)
            exit_code = 1
            print(f"characterization aborted: {exc}", file=sys.stderr)

    summary = _build_summary(
        mode=mode,
        sequence=sequence,
        records=records,
        dry_run=False,
        abort_reason=abort_reason,
        initial_angle_deg=initial_angle_deg,
        startup_drain=startup_drain,
        stop_residue_drain=stop_residue_drain,
        run_dir=str(run.path),
        csv_path=str(run.csv_path),
    )
    summary["ok"] = abort_reason is None and len(records) == len(sequence)
    write_json(run.summary_path, summary)
    _print_summary(summary)
    print(f"  csv: {run.csv_path}")
    print(f"  json: {run.summary_path}")
    return exit_code


def _drain_startup_residue(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    window_s: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
) -> list[dict[str, object]]:
    """Drain leftover RX after open. Does not send and does not abort."""

    frames = motor.drain_receive_queue(
        window_s=window_s,
        poll_s=STARTUP_DRAIN_POLL_S,
        monotonic_fn=monotonic_fn,
        sleep_fn=sleep_fn,
    )
    logged: list[dict[str, object]] = []
    for can_id, payload in frames:
        row = {
            "can_id": f"0x{can_id:03X}",
            "payload_hex": payload_hex(payload),
            "command": payload[0] if payload else None,
            "dlc": len(payload),
        }
        logged.append(row)
        _csv_row(
            csv_log,
            event="startup_drain",
            direction="rx",
            can_id=can_id,
            payload=payload,
            command=payload[0] if payload else None,
            note="startup residue; not a protocol reply",
        )
    print(
        f"startup RX drain ({window_s * 1000:.0f} ms): "
        f"{len(logged)} leftover frame(s) "
        "(ignored, not treated as replies)",
        flush=True,
    )
    for row in logged:
        print(f"  {row['can_id']}  {row['payload_hex']}", flush=True)
    return logged


def is_expected_stop_residue(
    *,
    can_id: int,
    payload: bytes,
    response_id: int,
) -> bool:
    """True only for the exact local cleanup stop frame on the response ID."""

    return (
        can_id == response_id
        and len(payload) == DLC
        and payload == build_stop()
    )


def _drain_stop_residue(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    response_id: int,
    step: int,
    window_s: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    collected: list[dict[str, object]],
    phase: str,
) -> None:
    """Drain leftover RX after a completed-step 0x81. Does not send.

    Exact stop-frame residue is expected. Any other leftover aborts.
    """

    frames = motor.drain_receive_queue(
        window_s=window_s,
        poll_s=STARTUP_DRAIN_POLL_S,
        monotonic_fn=monotonic_fn,
        sleep_fn=sleep_fn,
    )
    logged: list[dict[str, object]] = []
    unexpected: list[dict[str, object]] = []
    for can_id, payload in frames:
        expected = is_expected_stop_residue(
            can_id=can_id, payload=payload, response_id=response_id
        )
        row = {
            "step": step,
            "phase": phase,
            "can_id": f"0x{can_id:03X}",
            "payload_hex": payload_hex(payload),
            "command": payload[0] if payload else None,
            "dlc": len(payload),
            "expected": expected,
        }
        logged.append(row)
        note = (
            f"expected 0x81 cleanup residue ({phase})"
            if expected
            else f"unexpected leftover ({phase})"
        )
        _csv_row(
            csv_log,
            event="stop_residue",
            step=step,
            direction="rx",
            can_id=can_id,
            payload=payload,
            command=payload[0] if payload else None,
            note=note,
        )
        if not expected:
            unexpected.append(row)
    collected.extend(logged)
    expected_n = len(logged) - len(unexpected)
    phase_label = "before preflight" if phase == "preflight" else "after stop"
    print(
        f"inter-step RX drain {phase_label} for step {step} ({window_s * 1000:.0f} ms): "
        f"{expected_n} expected 0x81 residue frame(s), "
        f"{len(unexpected)} unexpected",
        flush=True,
    )
    for row in logged:
        status = "expected" if row["expected"] else "UNEXPECTED"
        print(f"  {status}  {row['can_id']}  {row['payload_hex']}", flush=True)
    if unexpected:
        detail = "; ".join(
            f"{item['can_id']} {item['payload_hex']}" for item in unexpected
        )
        raise CommunicationError(
            f"Unexpected leftover CAN frame {phase_label} for step {step}: {detail}"
        )


def _run_live_step(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    config: BenchConfig,
    step: int,
    delta_deg: float,
    speed_dps: float,
    command: bytes,
    step_timeout_s: float,
    session_deadline: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    mark_stopped: Callable[[], None],
    stop_residue_collected: list[dict[str, object]],
) -> StepRecord:
    record = StepRecord(
        step=step,
        requested_delta_deg=delta_deg,
        command_hex=payload_hex(command),
    )
    extra = {"step": step, "requested_delta_deg": delta_deg, "speed_dps": speed_dps}
    response_id = config.motor.response_id

    state1 = motor.read_state1()
    _finish_rx(
        csv_log,
        motor,
        extra,
        response_id=response_id,
        step=step,
        stop_residue_collected=stop_residue_collected,
    )
    record.preflight_voltage_v = state1.voltage_v
    record.preflight_error_byte = state1.error_byte
    _csv_row(
        csv_log,
        event="preflight_state1",
        voltage_v=state1.voltage_v,
        error_byte=state1.error_byte,
        payload=state1.payload,
        command=state1.command,
        can_id=config.motor.response_id,
        direction="rx",
        **extra,
    )
    require_healthy_state1(state1, config.safety)

    start = motor.read_multi_turn()
    _finish_rx(
        csv_log,
        motor,
        extra,
        response_id=response_id,
        step=step,
        stop_residue_collected=stop_residue_collected,
    )
    record.start_angle_deg = start.angle_deg
    record.start_angle_lsb = start.angle_lsb
    _csv_row(
        csv_log,
        event="angle_before",
        angle_deg=start.angle_deg,
        angle_lsb=start.angle_lsb,
        payload=start.payload,
        command=start.command,
        can_id=config.motor.response_id,
        direction="rx",
        note=f"layout={start.layout}",
        **extra,
    )

    deadline = min(monotonic_fn() + step_timeout_s, session_deadline)
    reply = motor.incremental_move(angle_deg=delta_deg, speed_dps=speed_dps)
    t0 = monotonic_fn()
    _finish_rx(
        csv_log,
        motor,
        extra,
        response_id=response_id,
        step=step,
        stop_residue_collected=stop_residue_collected,
    )
    record.motion_reply_hex = payload_hex(reply)
    _csv_row(
        csv_log,
        event="a8_reply",
        payload=reply,
        command=reply[0],
        can_id=config.motor.response_id,
        direction="rx",
        monotonic_s=t0,
        note="accepted",
        **extra,
    )
    if t0 >= deadline:
        raise CommunicationError(
            f"Step {step} exceeded the {step_timeout_s:.1f}s timeout after 0xA8"
        )

    samples = _sample_angles(
        motor,
        csv_log,
        config=config,
        extra=extra,
        t0=t0,
        deadline=deadline,
        timeout_s=step_timeout_s,
        sleep_fn=sleep_fn,
        monotonic_fn=monotonic_fn,
        response_id=response_id,
        step=step,
        stop_residue_collected=stop_residue_collected,
    )
    record.samples = [
        {
            "offset_s": offset,
            "angle_deg": reading.angle_deg,
            "angle_lsb": reading.angle_lsb,
        }
        for offset, reading in samples
    ]
    by_offset = {offset: reading for offset, reading in samples}
    latest = samples[-1][1]
    record.settled_angle_deg = latest.angle_deg
    record.settled_delta_deg = latest.angle_deg - start.angle_deg
    record.command_error_deg = record.settled_delta_deg - delta_deg
    record.direction_matched = _direction_matched(delta_deg, record.settled_delta_deg)
    if 1.0 in by_offset and 2.0 in by_offset:
        record.settling_change_deg = by_offset[2.0].angle_deg - by_offset[1.0].angle_deg

    if monotonic_fn() >= deadline:
        raise CommunicationError(
            f"Step {step} exceeded the {step_timeout_s:.1f}s timeout after sampling"
        )

    post = motor.read_state1()
    _finish_rx(
        csv_log,
        motor,
        extra,
        response_id=response_id,
        step=step,
        stop_residue_collected=stop_residue_collected,
    )
    record.postflight_voltage_v = post.voltage_v
    record.postflight_error_byte = post.error_byte
    _csv_row(
        csv_log,
        event="postflight_state1",
        voltage_v=post.voltage_v,
        error_byte=post.error_byte,
        payload=post.payload,
        command=post.command,
        can_id=config.motor.response_id,
        direction="rx",
        **extra,
    )
    require_healthy_state1(post, config.safety)

    motor.stop()
    mark_stopped()
    _flush_trace(csv_log, motor, **extra)
    record.stop_sent = True
    _csv_row(
        csv_log,
        event="stop",
        payload=bytes((0x81, 0, 0, 0, 0, 0, 0, 0)),
        command=0x81,
        can_id=config.motor.command_id,
        direction="tx",
        note="step 0x81",
        **extra,
    )

    if monotonic_fn() >= deadline:
        raise CommunicationError(
            f"Step {step} exceeded the {step_timeout_s:.1f}s timeout before post-stop angle"
        )
    after_stop = motor.read_multi_turn()
    _finish_rx(
        csv_log,
        motor,
        extra,
        response_id=response_id,
        step=step,
        stop_residue_collected=stop_residue_collected,
    )
    record.post_stop_angle_deg = after_stop.angle_deg
    _csv_row(
        csv_log,
        event="angle_post_stop",
        angle_deg=after_stop.angle_deg,
        angle_lsb=after_stop.angle_lsb,
        payload=after_stop.payload,
        command=after_stop.command,
        can_id=config.motor.response_id,
        direction="rx",
        settled_delta_deg=record.settled_delta_deg,
        command_error_deg=record.command_error_deg,
        direction_matched=record.direction_matched,
        note="after 0x81",
        **extra,
    )
    record.completed = True
    return record


def _sample_angles(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    config: BenchConfig,
    extra: dict[str, object],
    t0: float,
    deadline: float,
    timeout_s: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    response_id: int,
    step: int,
    stop_residue_collected: list[dict[str, object]],
) -> list[tuple[float, MultiTurnAngle]]:
    samples: list[tuple[float, MultiTurnAngle]] = []
    for offset in POST_COMMAND_SAMPLE_OFFSETS_S:
        sample_at = t0 + offset
        if sample_at > deadline:
            break
        now = monotonic_fn()
        if now >= deadline:
            raise CommunicationError(
                f"Operation exceeded the {timeout_s:.1f}s timeout during angle sampling"
            )
        wait_s = sample_at - now
        if wait_s > 0:
            sleep_fn(min(wait_s, deadline - now))
        now = monotonic_fn()
        if now >= deadline:
            raise CommunicationError(
                f"Operation exceeded the {timeout_s:.1f}s timeout during angle sampling"
            )
        reading = motor.read_multi_turn()
        _finish_rx(
            csv_log,
            motor,
            extra,
            response_id=response_id,
            step=step,
            stop_residue_collected=stop_residue_collected,
        )
        _csv_row(
            csv_log,
            event="angle_sample",
            payload=reading.payload,
            command=reading.command,
            can_id=config.motor.response_id,
            direction="rx",
            angle_deg=reading.angle_deg,
            angle_lsb=reading.angle_lsb,
            sample_offset_s=offset,
            monotonic_s=now,
            note=f"t+{offset:.3f}s layout={reading.layout}",
            **extra,
        )
        samples.append((offset, reading))
    if not samples:
        raise CommunicationError(
            f"No post-command 0x92 samples fit inside the {timeout_s:.1f}s timeout"
        )
    return samples


def _finish_rx(
    csv_log: CsvLogger,
    motor: MotorCAN,
    extra: dict[str, object],
    *,
    response_id: int,
    step: int,
    stop_residue_collected: list[dict[str, object]],
) -> None:
    peeled = _peel_stop_residue_from_trace(
        motor,
        csv_log,
        response_id=response_id,
        step=step,
        extra=extra,
        collected=stop_residue_collected,
    )
    if peeled:
        print(
            f"  step {step}: ignored {len(peeled)} exact 0x81 cleanup frame(s) "
            "during active transaction",
            flush=True,
        )
    _raise_if_unexpected(motor)
    _flush_trace(csv_log, motor, **extra)


def _peel_stop_residue_from_trace(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    response_id: int,
    step: int,
    extra: dict[str, object],
    collected: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Remove exact stop cleanup echoes from trace; log them, do not abort."""

    kept: list[dict[str, object]] = []
    peeled: list[dict[str, object]] = []
    for item in motor.trace:
        if item["event"] != "rx" or item.get("accepted") is not False:
            kept.append(item)
            continue
        payload = bytes.fromhex(str(item["payload_hex"]).replace(" ", ""))
        can_id = int(item["can_id"])
        if not is_expected_stop_residue(
            can_id=can_id, payload=payload, response_id=response_id
        ):
            kept.append(item)
            continue
        row = {
            "step": step,
            "phase": "transaction",
            "can_id": f"0x{can_id:03X}",
            "payload_hex": payload_hex(payload),
            "command": payload[0] if payload else None,
            "dlc": len(payload),
            "expected": True,
        }
        peeled.append(row)
        _csv_row(
            csv_log,
            event="stop_residue",
            direction="rx",
            can_id=can_id,
            payload=payload,
            command=payload[0] if payload else None,
            note="expected 0x81 cleanup residue during transaction",
            **extra,
        )
    motor.trace = kept
    collected.extend(peeled)
    return peeled


def _raise_if_unexpected(motor: MotorCAN) -> None:
    for item in motor.trace:
        if item["event"] == "rx" and item.get("accepted") is False:
            raise CommunicationError(
                f"Unexpected CAN frame id=0x{int(item['can_id']):03X} "
                f"data={item['payload_hex']}"
            )


def _direction_matched(requested: float, settled: float) -> bool:
    if requested == 0:
        return abs(settled) < 1e-9
    return requested * settled > 0


def _prompt_confirm() -> str:
    return input(f"Type {OPERATOR_CONFIRM} to proceed: ").strip()


def _print_step(record: StepRecord) -> None:
    print(f"  step {record.step}: requested {record.requested_delta_deg:+.2f} deg")
    print(f"    packed 0xA8: {record.command_hex}")
    print(
        f"    preflight: {record.preflight_voltage_v:.2f} V  "
        f"error 0x{record.preflight_error_byte:02X}"
        if record.preflight_voltage_v is not None
        and record.preflight_error_byte is not None
        else "    preflight: unavailable"
    )
    if record.start_angle_deg is not None:
        print(f"    start angle: {record.start_angle_deg:.4f} deg")
    for sample in record.samples:
        print(
            f"    t+{float(sample['offset_s']):.3f} s: "
            f"{float(sample['angle_deg']):.4f} deg"
        )
    if record.settled_angle_deg is not None and record.settled_delta_deg is not None:
        print(
            f"    settled @ +2.0 s: {record.settled_angle_deg:.4f} deg  "
            f"delta {record.settled_delta_deg:+.4f} deg"
        )
    if record.command_error_deg is not None:
        print(f"    command error: {record.command_error_deg:+.4f} deg")
    print(f"    direction matched: {record.direction_matched}")
    print(f"    0xA8 reply: {record.motion_reply_hex}")
    if record.postflight_voltage_v is not None and record.postflight_error_byte is not None:
        print(
            f"    postflight: {record.postflight_voltage_v:.2f} V  "
            f"error 0x{record.postflight_error_byte:02X}"
        )
    print(f"    stop 0x81: {'sent' if record.stop_sent else 'not sent'}")
    if record.post_stop_angle_deg is not None:
        print(f"    post-stop angle: {record.post_stop_angle_deg:.4f} deg")


def _group_key(delta: float) -> str:
    return f"{delta:+.2f}"


def _stats(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"n": 0, "mean": None, "stdev": None, "min": None, "max": None}
    return {
        "n": len(values),
        "mean": statistics.mean(values),
        "stdev": statistics.stdev(values) if len(values) >= 2 else None,
        "min": min(values),
        "max": max(values),
    }


def _build_summary(
    *,
    mode: str,
    sequence: Sequence[float],
    records: list[StepRecord],
    dry_run: bool,
    abort_reason: str | None,
    initial_angle_deg: float | None,
    startup_drain: list[dict[str, object]],
    stop_residue_drain: list[dict[str, object]],
    run_dir: str,
    csv_path: str,
) -> dict[str, object]:
    completed = [item for item in records if item.completed]
    by_command: dict[str, list[float]] = {}
    errors: list[float] = []
    for item in completed:
        if item.settled_delta_deg is None:
            continue
        by_command.setdefault(_group_key(item.requested_delta_deg), []).append(
            item.settled_delta_deg
        )
        if item.command_error_deg is not None:
            errors.append(item.command_error_deg)

    plus = by_command.get("+0.25", [])
    minus = by_command.get("-0.25", [])
    asymmetry = None
    if plus and minus:
        asymmetry = statistics.mean(plus) + statistics.mean(minus)

    last_angle = None
    for item in reversed(records):
        if item.post_stop_angle_deg is not None:
            last_angle = item.post_stop_angle_deg
            break
        if item.settled_angle_deg is not None:
            last_angle = item.settled_angle_deg
            break
    drift = None
    if initial_angle_deg is not None and last_angle is not None:
        drift = last_angle - initial_angle_deg

    return {
        "test_name": "actuator_characterize",
        "measurement": (
            "internal motor-angle characterization; "
            "not external output-shaft accuracy"
        ),
        "mode": mode,
        "sequence_deg": list(sequence),
        "command_hex": [
            payload_hex(build_incremental_angle(angle_deg=delta, speed_dps=FIRST_INCREMENTAL_SPEED_DPS))
            for delta in sequence
        ],
        "dry_run": dry_run,
        "planned_steps": len(sequence),
        "completed_steps": len(completed),
        "aborted_steps": len(sequence) - len(completed),
        "abort_reason": abort_reason,
        "startup_drain_count": len(startup_drain),
        "startup_drain": startup_drain,
        "stop_residue_drain_count": len(stop_residue_drain),
        "stop_residue_expected_count": sum(
            1 for item in stop_residue_drain if item.get("expected")
        ),
        "stop_residue_drain": stop_residue_drain,
        "settled_delta_by_command": {
            key: _stats(values) for key, values in sorted(by_command.items())
        },
        "command_error_deg": {
            "mean_abs": statistics.mean(abs(v) for v in errors) if errors else None,
            "max_abs": max(abs(v) for v in errors) if errors else None,
            "values": errors,
        },
        "asymmetry_plus_minus_0_25": asymmetry,
        "net_final_angle_drift_deg": drift,
        "settling_change_deg": [
            item.settling_change_deg for item in completed if item.settling_change_deg is not None
        ],
        "steps": [
            {
                "step": item.step,
                "requested_delta_deg": item.requested_delta_deg,
                "command_hex": item.command_hex,
                "completed": item.completed,
                "preflight_voltage_v": item.preflight_voltage_v,
                "preflight_error_byte": item.preflight_error_byte,
                "postflight_voltage_v": item.postflight_voltage_v,
                "postflight_error_byte": item.postflight_error_byte,
                "start_angle_deg": item.start_angle_deg,
                "samples": item.samples,
                "settled_angle_deg": item.settled_angle_deg,
                "settled_delta_deg": item.settled_delta_deg,
                "post_stop_angle_deg": item.post_stop_angle_deg,
                "command_error_deg": item.command_error_deg,
                "direction_matched": item.direction_matched,
                "motion_reply_hex": item.motion_reply_hex,
                "stop_sent": item.stop_sent,
                "settling_change_deg": item.settling_change_deg,
            }
            for item in records
        ],
        "run_dir": run_dir,
        "csv": csv_path,
    }


def _print_summary(summary: dict[str, object]) -> None:
    print("CHARACTERIZATION SUMMARY (internal motor-angle, not output-shaft accuracy)")
    print(f"  mode: {summary['mode']}")
    print(
        f"  completed {summary['completed_steps']} / {summary['planned_steps']} steps"
    )
    if summary["abort_reason"]:
        print(f"  abort reason: {summary['abort_reason']}")
    errors = summary["command_error_deg"]
    if isinstance(errors, dict) and errors.get("mean_abs") is not None:
        print(
            f"  mean |command error|: {errors['mean_abs']:.4f} deg  "
            f"max |error|: {errors['max_abs']:.4f} deg"
        )
    if summary["asymmetry_plus_minus_0_25"] is not None:
        print(
            f"  +0.25/−0.25 asymmetry (mean+ + mean−): "
            f"{summary['asymmetry_plus_minus_0_25']:+.4f} deg"
        )
    if summary["net_final_angle_drift_deg"] is not None:
        print(f"  net final drift: {summary['net_final_angle_drift_deg']:+.4f} deg")


def _flush_trace(
    csv_log: CsvLogger,
    motor: MotorCAN,
    **extra: object,
) -> None:
    while motor.trace:
        item = motor.trace.pop(0)
        payload = bytes.fromhex(str(item["payload_hex"]).replace(" ", ""))
        accepted = item.get("accepted")
        _csv_row(
            csv_log,
            event=str(item["event"]),
            direction=str(item["direction"]),
            can_id=int(item["can_id"]),  # type: ignore[arg-type]
            payload=payload,
            command=item.get("command"),
            note="" if accepted else "ignored",
            **extra,
        )


def _csv_row(
    csv_log: CsvLogger,
    *,
    event: str,
    step: int | None = None,
    requested_delta_deg: float | None = None,
    speed_dps: float | None = None,
    direction: str = "",
    can_id: int | None = None,
    payload: bytes | None = None,
    command: object = None,
    voltage_v: float | None = None,
    error_byte: int | None = None,
    angle_deg: float | None = None,
    angle_lsb: int | None = None,
    sample_offset_s: float | None = None,
    settled_delta_deg: float | None = None,
    command_error_deg: float | None = None,
    direction_matched: bool | None = None,
    monotonic_s: float | None = None,
    note: str = "",
) -> None:
    csv_log.write(
        {
            "timestamp_utc": utc_now_iso(),
            "monotonic_s": f"{(time.monotonic() if monotonic_s is None else monotonic_s):.6f}",
            "event": event,
            "step": "" if step is None else step,
            "requested_delta_deg": "" if requested_delta_deg is None else requested_delta_deg,
            "speed_dps": "" if speed_dps is None else speed_dps,
            "direction": direction,
            "can_id": "" if can_id is None else f"0x{can_id:03X}",
            "dlc": "" if payload is None else len(payload),
            "payload_hex": "" if payload is None else payload_hex(payload),
            "command": "" if command is None else command,
            "voltage_v": "" if voltage_v is None else f"{voltage_v:.2f}",
            "error_byte": "" if error_byte is None else f"0x{error_byte:02X}",
            "angle_deg": "" if angle_deg is None else f"{angle_deg:.4f}",
            "angle_lsb": "" if angle_lsb is None else angle_lsb,
            "sample_offset_s": "" if sample_offset_s is None else f"{sample_offset_s:.3f}",
            "settled_delta_deg": "" if settled_delta_deg is None else f"{settled_delta_deg:.4f}",
            "command_error_deg": "" if command_error_deg is None else f"{command_error_deg:.4f}",
            "direction_matched": "" if direction_matched is None else direction_matched,
            "note": note,
        }
    )


if __name__ == "__main__":
    sys.exit(main())
