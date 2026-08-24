"""Measure internal motor-angle drift after one 0xA8 move and cleanup stop."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from typing import Callable, Sequence

from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.cli.actuator_characterize import (
    STARTUP_DRAIN_POLL_S,
    STARTUP_DRAIN_S,
    STOP_RESIDUE_DRAIN_S,
    is_expected_stop_residue,
)
from acrobat.cli.incremental_position import POST_COMMAND_SAMPLE_OFFSETS_S
from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError, CommunicationError, DryRunError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import MultiTurnAngle, build_incremental_angle, build_stop, payload_hex
from acrobat.runlog import (
    CsvLogger,
    RunDirectory,
    collect_metadata,
    create_run_directory,
    utc_now_iso,
    write_config_snapshot,
    write_json,
)
from acrobat.safety import (
    FIRST_INCREMENTAL_SPEED_DPS,
    FIRST_POST_STOP_DRIFT_SESSION_S,
    POST_STOP_DRIFT_ALLOWED_ABS_DEG,
    POST_STOP_DRIFT_BASELINE_MAX_ABS_DEG,
    POST_STOP_DRIFT_EXTENDED_MAX_ABS_DEG,
    require_healthy_state1,
    validate_post_stop_drift_move,
    warn_and_countdown,
)

OPERATOR_CONFIRM = "CONFIRM"
OPERATOR_EXTENDED_CONFIRM = "EXTENDED"
POST_STOP_SAMPLE_OFFSETS_S: tuple[float, ...] = (0.25, 0.50, 1.0, 2.0, 5.0, 10.0)

CSV_FIELDS = (
    "timestamp_utc",
    "monotonic_s",
    "event",
    "direction",
    "can_id",
    "dlc",
    "payload_hex",
    "command",
    "requested_delta_deg",
    "speed_dps",
    "range_level",
    "extended_range",
    "voltage_v",
    "error_byte",
    "angle_deg",
    "angle_lsb",
    "sample_offset_s",
    "drift_vs_pre_stop_deg",
    "drift_vs_post_stop_025_deg",
    "note",
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "Measure internal motor-angle drift after one incremental 0xA8 and stop 0x81. "
        "Default is dry-run. Requires --confirm-drift and --live for CAN. "
        f"Baseline |delta| <= {POST_STOP_DRIFT_BASELINE_MAX_ABS_DEG} deg "
        f"(magnitudes {', '.join(str(v) for v in POST_STOP_DRIFT_ALLOWED_ABS_DEG)}); "
        f"pass --extended-range for |delta| <= {POST_STOP_DRIFT_EXTENDED_MAX_ABS_DEG} deg. "
        "Does not send 0x88, 0xA0, 0xA1, 0xA2, or 0xA4. "
        "Internal motor-angle only, not output-shaft accuracy."
    )
    parser.add_argument(
        "--delta-deg",
        type=float,
        required=True,
        help=(
            "Signed increment in degrees. Baseline: "
            f"{', '.join(str(v) for v in POST_STOP_DRIFT_ALLOWED_ABS_DEG)} deg. "
            f"With --extended-range: |delta| <= {POST_STOP_DRIFT_EXTENDED_MAX_ABS_DEG}"
        ),
    )
    parser.add_argument(
        "--speed-dps",
        type=float,
        default=FIRST_INCREMENTAL_SPEED_DPS,
        help=f"Speed limit in deg/s (must be {FIRST_INCREMENTAL_SPEED_DPS})",
    )
    parser.add_argument(
        "--confirm-drift",
        action="store_true",
        help="Required acknowledgement that this process may command motion.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Open CAN and transmit. Without this flag the tool is dry-run.",
    )
    parser.add_argument(
        "--extended-range",
        action="store_true",
        help=(
            f"Permit |delta| up to {POST_STOP_DRIFT_EXTENDED_MAX_ABS_DEG} deg. "
            "Required when |delta| > "
            f"{POST_STOP_DRIFT_BASELINE_MAX_ABS_DEG}. Live runs need a second "
            f"typed {OPERATOR_EXTENDED_CONFIRM!r} after CONFIRM."
        ),
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)

    if not args.confirm_drift:
        print(
            "Refusing post-stop drift: pass --confirm-drift. "
            "No CAN bus was opened and no frames were sent.",
            file=sys.stderr,
        )
        return 2

    dry_run = (not args.live) or bool(args.dry_run)

    try:
        config = load_cli_config(args)
        validate_post_stop_drift_move(
            angle_deg=args.delta_deg,
            speed_dps=args.speed_dps,
            safety=config.safety,
            armed=True,
            extended_range=bool(args.extended_range),
        )
    except AcrobatError as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2

    return run_post_stop_drift(
        config,
        delta_deg=args.delta_deg,
        speed_dps=args.speed_dps,
        dry_run=dry_run,
        extended_range=bool(args.extended_range),
    )


def run_post_stop_drift(
    config: BenchConfig,
    *,
    delta_deg: float,
    speed_dps: float,
    dry_run: bool,
    extended_range: bool = False,
    countdown_fn: Callable[..., None] | None = None,
    confirm_fn: Callable[[], str] | None = None,
    extended_confirm_fn: Callable[[], str] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
    drain_window_s: float | None = None,
    drain_sleep_fn: Callable[[float], None] | None = None,
    drain_monotonic_fn: Callable[[], float] | None = None,
) -> int:
    """Run one 0xA8 then measure post-stop angle drift. CAN only when not dry_run."""

    validate_post_stop_drift_move(
        angle_deg=delta_deg,
        speed_dps=speed_dps,
        safety=config.safety,
        armed=True,
        extended_range=extended_range,
    )

    command = build_incremental_angle(angle_deg=delta_deg, speed_dps=speed_dps)
    countdown_s = max(5.0, float(config.safety.motion_countdown_s))
    do_countdown = countdown_fn or warn_and_countdown
    drain_window = STARTUP_DRAIN_S if drain_window_s is None else float(drain_window_s)
    do_drain_sleep = drain_sleep_fn or time.sleep
    do_drain_monotonic = drain_monotonic_fn or time.monotonic
    range_level = "extended" if extended_range else "baseline"
    operator_confirmed_extended = False

    run = create_run_directory(config, "post_stop_drift")
    write_config_snapshot(run, config)
    config_hash = _config_hash(config)
    metadata = collect_metadata(
        config,
        test_name="post_stop_drift",
        dry_run=dry_run,
        armed=True,
        extra={
            "delta_deg": delta_deg,
            "requested_delta_deg": delta_deg,
            "speed_dps": speed_dps,
            "command_hex": payload_hex(command),
            "range_level": range_level,
            "extended_range": extended_range,
            "operator_confirmed_extended": operator_confirmed_extended,
            "measurement": (
                "internal motor-angle post-stop drift; "
                "not external output-shaft accuracy"
            ),
            "session_cap_s": FIRST_POST_STOP_DRIFT_SESSION_S,
            "pre_stop_sample_offsets_s": list(POST_COMMAND_SAMPLE_OFFSETS_S),
            "post_stop_sample_offsets_s": list(POST_STOP_SAMPLE_OFFSETS_S),
            "startup_drain_s": drain_window,
            "stop_residue_drain_s": STOP_RESIDUE_DRAIN_S,
            "config_hash_sha256": config_hash,
        },
    )
    write_json(run.metadata_path, metadata)

    print("Acrobat post_stop_drift (one 0xA8, then stop, then drift samples)", flush=True)
    print("  INTERNAL MOTOR-ANGLE — not output-shaft accuracy")
    print(f"  config: {config.source_path}")
    print(
        f"  command ID: 0x{config.motor.command_id:03X}  "
        f"response ID: 0x{config.motor.response_id:03X}"
    )
    print(f"  delta: {delta_deg:+.2f} deg  speed: {speed_dps:.1f} deg/s")
    print(f"  range_level: {range_level}  extended_range: {extended_range}")
    print(f"  packed 0xA8: {payload_hex(command)}")
    print(f"  dry-run: {dry_run}  (default dry-run; --live required for CAN)")
    print(f"  session cap: {FIRST_POST_STOP_DRIFT_SESSION_S:.0f} s")
    print(
        "  pre-stop 0x92 at "
        + ", ".join(f"+{offset:g} s" for offset in POST_COMMAND_SAMPLE_OFFSETS_S)
    )
    print(
        "  post-stop 0x92 at "
        + ", ".join(f"+{offset:g} s" for offset in POST_STOP_SAMPLE_OFFSETS_S)
    )
    print(
        f"  startup RX drain: {drain_window * 1000:.0f} ms; "
        f"exact 0x81 residue drain: {STOP_RESIDUE_DRAIN_S * 1000:.0f} ms"
    )
    print("  this tool never sends 0x88, 0xA0, 0xA1, 0xA2, or 0xA4", flush=True)
    print(f"  run dir: {run.path}", flush=True)
    if extended_range:
        print(
            "EXTENDED-RANGE CHARACTERIZATION: requested delta exceeds the "
            "validated ±0.25° baseline.",
            flush=True,
        )

    summary: dict[str, object] = {
        "test_name": "post_stop_drift",
        "measurement": (
            "internal motor-angle post-stop drift; "
            "not external output-shaft accuracy"
        ),
        "ok": False,
        "dry_run": dry_run,
        "requested_delta_deg": delta_deg,
        "speed_dps": speed_dps,
        "range_level": range_level,
        "extended_range": extended_range,
        "operator_confirmed_extended": operator_confirmed_extended,
        "command_hex": payload_hex(command),
        "config_path": str(config.source_path) if config.source_path else None,
        "config_hash_sha256": config_hash,
        "git_commit": metadata.get("git_commit"),
        "hardware": metadata.get("motor"),
        "can": metadata.get("can"),
        "abort_reason": None,
        "run_dir": str(run.path),
        "csv": str(run.csv_path),
        "json": str(run.summary_path),
    }

    with CsvLogger(run.csv_path, CSV_FIELDS) as csv_log:
        _csv_row(
            csv_log,
            event="plan",
            direction="plan",
            can_id=config.motor.command_id,
            payload=command,
            command=command[0],
            requested_delta_deg=delta_deg,
            speed_dps=speed_dps,
            range_level=range_level,
            extended_range=extended_range,
            note="planned single 0xA8",
        )

        if dry_run:
            summary["ok"] = True
            summary["note"] = "dry-run: no CAN open, no transmit, no countdown"
            write_json(run.summary_path, summary)
            print("Dry-run: planned 0xA8 only. CAN was not opened.", flush=True)
            print(f"  csv: {run.csv_path}")
            print(f"  json: {run.summary_path}")
            return 0

        do_countdown(
            countdown_s,
            message=(
                f"About to send ONE incremental 0xA8 ({payload_hex(command)}) "
                f"then stop and sample post-stop drift on "
                f"0x{config.motor.command_id:03X} ({config.motor.name}). "
                f"Type {OPERATOR_CONFIRM} after countdown."
            ),
        )
        typed = (confirm_fn or _prompt_confirm)()
        if typed != OPERATOR_CONFIRM:
            print(
                f"Refusing live motion: expected exactly {OPERATOR_CONFIRM!r}. "
                "CAN was not opened.",
                file=sys.stderr,
            )
            summary["abort_reason"] = "operator_did_not_confirm"
            write_json(run.summary_path, summary)
            return 2

        if extended_range:
            print(
                "EXTENDED-RANGE CHARACTERIZATION: requested delta exceeds the "
                "validated ±0.25° baseline.",
                flush=True,
            )
            typed_ext = (extended_confirm_fn or _prompt_extended_confirm)()
            if typed_ext != OPERATOR_EXTENDED_CONFIRM:
                print(
                    f"Refusing extended-range live motion: expected exactly "
                    f"{OPERATOR_EXTENDED_CONFIRM!r}. CAN was not opened.",
                    file=sys.stderr,
                )
                summary["abort_reason"] = "operator_did_not_confirm_extended"
                summary["operator_confirmed_extended"] = False
                write_json(run.summary_path, summary)
                return 2
            operator_confirmed_extended = True
            summary["operator_confirmed_extended"] = True

        return _live(
            config=config,
            run=run,
            csv_log=csv_log,
            summary=summary,
            command=command,
            delta_deg=delta_deg,
            speed_dps=speed_dps,
            range_level=range_level,
            extended_range=extended_range,
            drain_window=drain_window,
            sleep_fn=sleep_fn,
            monotonic_fn=monotonic_fn,
            do_drain_sleep=do_drain_sleep,
            do_drain_monotonic=do_drain_monotonic,
        )


def _live(
    *,
    config: BenchConfig,
    run: RunDirectory,
    csv_log: CsvLogger,
    summary: dict[str, object],
    command: bytes,
    delta_deg: float,
    speed_dps: float,
    range_level: str,
    extended_range: bool,
    drain_window: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    do_drain_sleep: Callable[[float], None],
    do_drain_monotonic: Callable[[], float],
) -> int:
    exit_code = 0
    abort_reason: str | None = None
    startup_drain: list[dict[str, object]] = []
    stop_residue: list[dict[str, object]] = []
    pre_stop_samples: list[tuple[float, MultiTurnAngle]] = []
    post_stop_samples: list[tuple[float, MultiTurnAngle]] = []
    start_angle: MultiTurnAngle | None = None
    preflight = None
    postflight = None
    final_state = None
    motion_reply: bytes | None = None
    stop_sent = False
    range_kw = {"range_level": range_level, "extended_range": extended_range}

    try:
        with MotorCAN(config, armed=True, dry_run=False) as motor:
            motor._stop_on_exit = False
            needs_exit_stop = {"needed": True}
            session_deadline = monotonic_fn() + FIRST_POST_STOP_DRIFT_SESSION_S
            try:
                startup_drain = _drain_startup(
                    motor,
                    csv_log,
                    window_s=drain_window,
                    sleep_fn=do_drain_sleep,
                    monotonic_fn=do_drain_monotonic,
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    **range_kw,
                )
                _drain_exact_stop_residue(
                    motor,
                    csv_log,
                    response_id=config.motor.response_id,
                    window_s=STOP_RESIDUE_DRAIN_S,
                    sleep_fn=do_drain_sleep,
                    monotonic_fn=do_drain_monotonic,
                    collected=stop_residue,
                    phase="preflight",
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    **range_kw,
                )

                preflight = motor.read_state1()
                _finish_rx(
                    csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps, **range_kw
                )
                _csv_row(
                    csv_log,
                    event="preflight_state1",
                    direction="rx",
                    can_id=config.motor.response_id,
                    payload=preflight.payload,
                    command=preflight.command,
                    voltage_v=preflight.voltage_v,
                    error_byte=preflight.error_byte,
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    **range_kw,
                )
                require_healthy_state1(preflight, config.safety)
                print(
                    f"  preflight: {preflight.voltage_v:.2f} V  "
                    f"error 0x{preflight.error_byte:02X}"
                )

                start_angle = motor.read_multi_turn()
                _finish_rx(
                    csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps, **range_kw
                )
                _csv_row(
                    csv_log,
                    event="angle_before",
                    direction="rx",
                    can_id=config.motor.response_id,
                    payload=start_angle.payload,
                    command=start_angle.command,
                    angle_deg=start_angle.angle_deg,
                    angle_lsb=start_angle.angle_lsb,
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    note=f"layout={start_angle.layout}",
                    **range_kw,
                )
                print(f"  start angle: {start_angle.angle_deg:.4f} deg")

                if monotonic_fn() >= session_deadline:
                    raise CommunicationError(
                        f"Session exceeded the {FIRST_POST_STOP_DRIFT_SESSION_S:.0f}s cap"
                    )

                motion_reply = motor.incremental_move(
                    angle_deg=delta_deg, speed_dps=speed_dps
                )
                t0 = monotonic_fn()
                _finish_rx(
                    csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps, **range_kw
                )
                _csv_row(
                    csv_log,
                    event="a8_reply",
                    direction="rx",
                    can_id=config.motor.response_id,
                    payload=motion_reply,
                    command=motion_reply[0],
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    monotonic_s=t0,
                    note="accepted",
                    **range_kw,
                )
                print(f"  0xA8 reply: {payload_hex(motion_reply)}")

                pre_stop_samples = _sample_angles(
                    motor,
                    csv_log,
                    config=config,
                    offsets=POST_COMMAND_SAMPLE_OFFSETS_S,
                    t0=t0,
                    deadline=session_deadline,
                    event="pre_stop_sample",
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    sleep_fn=sleep_fn,
                    monotonic_fn=monotonic_fn,
                    **range_kw,
                )
                pre_stop_settled = pre_stop_samples[-1][1]
                move_error = pre_stop_settled.angle_deg - start_angle.angle_deg - delta_deg
                print(
                    f"  pre-stop settled @ +2.0 s: {pre_stop_settled.angle_deg:.4f} deg  "
                    f"move error {move_error:+.4f} deg"
                )

                postflight = motor.read_state1()
                _finish_rx(
                    csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps, **range_kw
                )
                _csv_row(
                    csv_log,
                    event="postflight_state1",
                    direction="rx",
                    can_id=config.motor.response_id,
                    payload=postflight.payload,
                    command=postflight.command,
                    voltage_v=postflight.voltage_v,
                    error_byte=postflight.error_byte,
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    **range_kw,
                )
                require_healthy_state1(postflight, config.safety)
                print(
                    f"  postflight: {postflight.voltage_v:.2f} V  "
                    f"error 0x{postflight.error_byte:02X}"
                )

                motor.stop()
                needs_exit_stop["needed"] = False
                stop_sent = True
                _flush_trace(
                    csv_log,
                    motor,
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    **range_kw,
                )
                _csv_row(
                    csv_log,
                    event="stop",
                    direction="tx",
                    can_id=config.motor.command_id,
                    payload=build_stop(),
                    command=0x81,
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    note="post-settled 0x81",
                    **range_kw,
                )
                print("  stop 0x81: sent")
                t_stop = monotonic_fn()

                _drain_exact_stop_residue(
                    motor,
                    csv_log,
                    response_id=config.motor.response_id,
                    window_s=STOP_RESIDUE_DRAIN_S,
                    sleep_fn=do_drain_sleep,
                    monotonic_fn=do_drain_monotonic,
                    collected=stop_residue,
                    phase="post_stop",
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    **range_kw,
                )

                post_stop_samples = _sample_angles(
                    motor,
                    csv_log,
                    config=config,
                    offsets=POST_STOP_SAMPLE_OFFSETS_S,
                    t0=t_stop,
                    deadline=session_deadline,
                    event="post_stop_sample",
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    sleep_fn=sleep_fn,
                    monotonic_fn=monotonic_fn,
                    pre_stop_angle_deg=pre_stop_settled.angle_deg,
                    **range_kw,
                )

                final_state = motor.read_state1()
                _finish_rx(
                    csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps, **range_kw
                )
                _csv_row(
                    csv_log,
                    event="final_state1",
                    direction="rx",
                    can_id=config.motor.response_id,
                    payload=final_state.payload,
                    command=final_state.command,
                    voltage_v=final_state.voltage_v,
                    error_byte=final_state.error_byte,
                    requested_delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    **range_kw,
                )
                require_healthy_state1(final_state, config.safety)
                print(
                    f"  final: {final_state.voltage_v:.2f} V  "
                    f"error 0x{final_state.error_byte:02X}"
                )
            except KeyboardInterrupt:
                abort_reason = "interrupted"
                exit_code = 130
                print("Interrupted. Stop 0x81 is sent if needed.", file=sys.stderr)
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
                print(f"post_stop_drift aborted: {exc}", file=sys.stderr)
            except Exception as exc:
                abort_reason = str(exc)
                exit_code = 1
                print(f"post_stop_drift aborted: {exc}", file=sys.stderr)
            finally:
                if needs_exit_stop["needed"]:
                    try:
                        motor.stop()
                        stop_sent = True
                        _flush_trace(
                            csv_log,
                            motor,
                            requested_delta_deg=delta_deg,
                            speed_dps=speed_dps,
                            **range_kw,
                        )
                        _csv_row(
                            csv_log,
                            event="stop",
                            direction="tx",
                            can_id=config.motor.command_id,
                            payload=build_stop(),
                            command=0x81,
                            requested_delta_deg=delta_deg,
                            speed_dps=speed_dps,
                            note="exit-path 0x81",
                            **range_kw,
                        )
                    except Exception:
                        print("Failed to send stop 0x81 during cleanup", file=sys.stderr)
                    needs_exit_stop["needed"] = False
    except KeyboardInterrupt:
        abort_reason = abort_reason or "interrupted"
        exit_code = 130
        print("Interrupted. Stop 0x81 is sent if CAN was opened.", file=sys.stderr)
    except AcrobatError as exc:
        abort_reason = abort_reason or str(exc)
        exit_code = 1
        print(f"post_stop_drift aborted: {exc}", file=sys.stderr)

    summary.update(
        _build_live_summary(
            delta_deg=delta_deg,
            start_angle=start_angle,
            pre_stop_samples=pre_stop_samples,
            post_stop_samples=post_stop_samples,
            preflight=preflight,
            postflight=postflight,
            final_state=final_state,
            motion_reply=motion_reply,
            stop_sent=stop_sent,
            startup_drain=startup_drain,
            stop_residue=stop_residue,
            abort_reason=abort_reason,
        )
    )
    summary["ok"] = abort_reason is None and bool(post_stop_samples)
    summary["abort_reason"] = abort_reason
    write_json(run.summary_path, summary)
    _print_summary(summary)
    print(f"  csv: {run.csv_path}")
    print(f"  json: {run.summary_path}")
    return exit_code


def _build_live_summary(
    *,
    delta_deg: float,
    start_angle: MultiTurnAngle | None,
    pre_stop_samples: list[tuple[float, MultiTurnAngle]],
    post_stop_samples: list[tuple[float, MultiTurnAngle]],
    preflight,
    postflight,
    final_state,
    motion_reply: bytes | None,
    stop_sent: bool,
    startup_drain: list[dict[str, object]],
    stop_residue: list[dict[str, object]],
    abort_reason: str | None,
) -> dict[str, object]:
    pre_stop_settled = pre_stop_samples[-1][1] if pre_stop_samples else None
    settled_delta = None
    move_error = None
    if start_angle is not None and pre_stop_settled is not None:
        settled_delta = pre_stop_settled.angle_deg - start_angle.angle_deg
        move_error = settled_delta - delta_deg

    post_stop_025 = None
    for offset, reading in post_stop_samples:
        if abs(offset - 0.25) < 1e-9:
            post_stop_025 = reading.angle_deg
            break

    drift_vs_pre: dict[str, float] = {}
    drift_vs_025: dict[str, float] = {}
    for offset, reading in post_stop_samples:
        key = f"{offset:g}"
        if pre_stop_settled is not None:
            drift_vs_pre[key] = reading.angle_deg - pre_stop_settled.angle_deg
        if post_stop_025 is not None:
            drift_vs_025[key] = reading.angle_deg - post_stop_025

    return {
        "start_angle_deg": None if start_angle is None else start_angle.angle_deg,
        "pre_stop_samples": [
            {
                "offset_s": offset,
                "angle_deg": reading.angle_deg,
                "angle_lsb": reading.angle_lsb,
            }
            for offset, reading in pre_stop_samples
        ],
        "pre_stop_settled_angle_deg": (
            None if pre_stop_settled is None else pre_stop_settled.angle_deg
        ),
        "pre_stop_settled_delta_deg": settled_delta,
        "move_error_deg": move_error,
        "post_stop_samples": [
            {
                "offset_s": offset,
                "angle_deg": reading.angle_deg,
                "angle_lsb": reading.angle_lsb,
                "drift_vs_pre_stop_deg": (
                    None
                    if pre_stop_settled is None
                    else reading.angle_deg - pre_stop_settled.angle_deg
                ),
                "drift_vs_post_stop_025_deg": (
                    None if post_stop_025 is None else reading.angle_deg - post_stop_025
                ),
            }
            for offset, reading in post_stop_samples
        ],
        "drift_vs_pre_stop_deg": drift_vs_pre,
        "drift_vs_post_stop_025_deg": drift_vs_025,
        "preflight_voltage_v": None if preflight is None else preflight.voltage_v,
        "preflight_error_byte": None if preflight is None else preflight.error_byte,
        "postflight_voltage_v": None if postflight is None else postflight.voltage_v,
        "postflight_error_byte": None if postflight is None else postflight.error_byte,
        "final_voltage_v": None if final_state is None else final_state.voltage_v,
        "final_error_byte": None if final_state is None else final_state.error_byte,
        "motion_reply_hex": None if motion_reply is None else payload_hex(motion_reply),
        "stop_sent": stop_sent,
        "startup_drain_count": len(startup_drain),
        "startup_drain": startup_drain,
        "stop_residue_count": len(stop_residue),
        "stop_residue_expected_count": sum(
            1 for item in stop_residue if item.get("expected")
        ),
        "stop_residue": stop_residue,
        "abort_reason": abort_reason,
    }


def _print_summary(summary: dict[str, object]) -> None:
    print("POST-STOP DRIFT SUMMARY (internal motor-angle, not output-shaft accuracy)")
    print(f"  requested delta: {summary['requested_delta_deg']:+.2f} deg")
    if summary.get("start_angle_deg") is not None:
        print(f"  start angle: {summary['start_angle_deg']:.4f} deg")
    if summary.get("pre_stop_settled_angle_deg") is not None:
        print(
            f"  pre-stop settled: {summary['pre_stop_settled_angle_deg']:.4f} deg  "
            f"delta {summary['pre_stop_settled_delta_deg']:+.4f} deg  "
            f"error {summary['move_error_deg']:+.4f} deg"
        )
    drifts = summary.get("drift_vs_pre_stop_deg")
    if isinstance(drifts, dict) and drifts:
        print("  drift vs pre-stop settled:")
        for key, value in drifts.items():
            print(f"    t+{key} s: {value:+.4f} deg")
    drifts025 = summary.get("drift_vs_post_stop_025_deg")
    if isinstance(drifts025, dict) and drifts025:
        print("  drift vs post-stop +0.25 s:")
        for key, value in drifts025.items():
            print(f"    t+{key} s: {value:+.4f} deg")
    if summary.get("abort_reason"):
        print(f"  abort reason: {summary['abort_reason']}")


def _prompt_confirm() -> str:
    return input(f"Type {OPERATOR_CONFIRM} to proceed: ").strip()


def _prompt_extended_confirm() -> str:
    return input(
        f"Type {OPERATOR_EXTENDED_CONFIRM} to acknowledge extended-range motion: "
    ).strip()


def _config_hash(config: BenchConfig) -> str:
    raw = json.dumps(config.raw, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _drain_startup(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    window_s: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    requested_delta_deg: float,
    speed_dps: float,
    range_level: str,
    extended_range: bool,
) -> list[dict[str, object]]:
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
            requested_delta_deg=requested_delta_deg,
            speed_dps=speed_dps,
            range_level=range_level,
            extended_range=extended_range,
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


def _drain_exact_stop_residue(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    response_id: int,
    window_s: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    collected: list[dict[str, object]],
    phase: str,
    requested_delta_deg: float,
    speed_dps: float,
    range_level: str,
    extended_range: bool,
) -> None:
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
            "phase": phase,
            "can_id": f"0x{can_id:03X}",
            "payload_hex": payload_hex(payload),
            "command": payload[0] if payload else None,
            "dlc": len(payload),
            "expected": expected,
        }
        logged.append(row)
        _csv_row(
            csv_log,
            event="stop_residue",
            direction="rx",
            can_id=can_id,
            payload=payload,
            command=payload[0] if payload else None,
            requested_delta_deg=requested_delta_deg,
            speed_dps=speed_dps,
            range_level=range_level,
            extended_range=extended_range,
            note=(
                f"expected 0x81 cleanup residue ({phase})"
                if expected
                else f"unexpected leftover ({phase})"
            ),
        )
        if not expected:
            unexpected.append(row)
    collected.extend(logged)
    expected_n = len(logged) - len(unexpected)
    print(
        f"RX drain ({phase}, {window_s * 1000:.0f} ms): "
        f"{expected_n} expected 0x81 residue, {len(unexpected)} unexpected",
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
            f"Unexpected leftover CAN frame during {phase} drain: {detail}"
        )


def _raise_if_unexpected(motor: MotorCAN) -> None:
    for item in motor.trace:
        if item["event"] == "rx" and item.get("accepted") is False:
            raise CommunicationError(
                f"Unexpected CAN frame id=0x{int(item['can_id']):03X} "
                f"data={item['payload_hex']}"
            )


def _finish_rx(
    csv_log: CsvLogger,
    motor: MotorCAN,
    *,
    delta_deg: float,
    speed_dps: float,
    range_level: str,
    extended_range: bool,
) -> None:
    """Strict: any non-accepted RX (including stop residue) aborts."""

    _raise_if_unexpected(motor)
    _flush_trace(
        csv_log,
        motor,
        requested_delta_deg=delta_deg,
        speed_dps=speed_dps,
        range_level=range_level,
        extended_range=extended_range,
    )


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


def _sample_angles(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    config: BenchConfig,
    offsets: Sequence[float],
    t0: float,
    deadline: float,
    event: str,
    requested_delta_deg: float,
    speed_dps: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    range_level: str,
    extended_range: bool,
    pre_stop_angle_deg: float | None = None,
) -> list[tuple[float, MultiTurnAngle]]:
    samples: list[tuple[float, MultiTurnAngle]] = []
    post_stop_025: float | None = None
    for offset in offsets:
        sample_at = t0 + offset
        if sample_at > deadline:
            break
        now = monotonic_fn()
        if now >= deadline:
            raise CommunicationError(
                f"Session exceeded the {FIRST_POST_STOP_DRIFT_SESSION_S:.0f}s "
                "cap during angle sampling"
            )
        wait_s = sample_at - now
        if wait_s > 0:
            sleep_fn(min(wait_s, deadline - now))
        now = monotonic_fn()
        if now >= deadline:
            raise CommunicationError(
                f"Session exceeded the {FIRST_POST_STOP_DRIFT_SESSION_S:.0f}s "
                "cap during angle sampling"
            )
        reading = motor.read_multi_turn()
        _finish_rx(
            csv_log,
            motor,
            delta_deg=requested_delta_deg,
            speed_dps=speed_dps,
            range_level=range_level,
            extended_range=extended_range,
        )
        if event == "post_stop_sample" and abs(offset - 0.25) < 1e-9:
            post_stop_025 = reading.angle_deg
        drift_pre = None
        drift_025 = None
        if pre_stop_angle_deg is not None:
            drift_pre = reading.angle_deg - pre_stop_angle_deg
        if post_stop_025 is not None:
            drift_025 = reading.angle_deg - post_stop_025
        _csv_row(
            csv_log,
            event=event,
            direction="rx",
            can_id=config.motor.response_id,
            payload=reading.payload,
            command=reading.command,
            angle_deg=reading.angle_deg,
            angle_lsb=reading.angle_lsb,
            sample_offset_s=offset,
            monotonic_s=now,
            requested_delta_deg=requested_delta_deg,
            speed_dps=speed_dps,
            range_level=range_level,
            extended_range=extended_range,
            drift_vs_pre_stop_deg=drift_pre,
            drift_vs_post_stop_025_deg=drift_025,
            note=f"t+{offset:.3f}s layout={reading.layout}",
        )
        samples.append((offset, reading))
        print(f"  {event} t+{offset:.3f} s: {reading.angle_deg:.4f} deg")
    if not samples:
        raise CommunicationError("No angle samples fit inside the session deadline")
    return samples


def _csv_row(
    csv_log: CsvLogger,
    *,
    event: str,
    direction: str = "",
    can_id: int | None = None,
    payload: bytes | None = None,
    command: object = None,
    requested_delta_deg: float | None = None,
    speed_dps: float | None = None,
    range_level: str | None = None,
    extended_range: bool | None = None,
    voltage_v: float | None = None,
    error_byte: int | None = None,
    angle_deg: float | None = None,
    angle_lsb: int | None = None,
    sample_offset_s: float | None = None,
    drift_vs_pre_stop_deg: float | None = None,
    drift_vs_post_stop_025_deg: float | None = None,
    monotonic_s: float | None = None,
    note: str = "",
) -> None:
    csv_log.write(
        {
            "timestamp_utc": utc_now_iso(),
            "monotonic_s": f"{(time.monotonic() if monotonic_s is None else monotonic_s):.6f}",
            "event": event,
            "direction": direction,
            "can_id": "" if can_id is None else f"0x{can_id:03X}",
            "dlc": "" if payload is None else len(payload),
            "payload_hex": "" if payload is None else payload_hex(payload),
            "command": "" if command is None else command,
            "requested_delta_deg": (
                "" if requested_delta_deg is None else requested_delta_deg
            ),
            "speed_dps": "" if speed_dps is None else speed_dps,
            "range_level": "" if range_level is None else range_level,
            "extended_range": "" if extended_range is None else extended_range,
            "voltage_v": "" if voltage_v is None else f"{voltage_v:.2f}",
            "error_byte": "" if error_byte is None else f"0x{error_byte:02X}",
            "angle_deg": "" if angle_deg is None else f"{angle_deg:.4f}",
            "angle_lsb": "" if angle_lsb is None else angle_lsb,
            "sample_offset_s": (
                "" if sample_offset_s is None else f"{sample_offset_s:.3f}"
            ),
            "drift_vs_pre_stop_deg": (
                "" if drift_vs_pre_stop_deg is None else f"{drift_vs_pre_stop_deg:.4f}"
            ),
            "drift_vs_post_stop_025_deg": (
                ""
                if drift_vs_post_stop_025_deg is None
                else f"{drift_vs_post_stop_025_deg:.4f}"
            ),
            "note": note,
        }
    )


if __name__ == "__main__":
    sys.exit(main())
