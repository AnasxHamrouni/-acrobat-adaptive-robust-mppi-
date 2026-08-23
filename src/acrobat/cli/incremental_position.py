"""First powered-motion CLI: exactly one bounded incremental 0xA8 command."""

from __future__ import annotations

import sys
import time
from typing import Callable, Sequence

from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError, CommunicationError, DryRunError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import (
    ANGLE_LSB_DEG,
    MultiTurnAngle,
    build_incremental_angle,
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
    FIRST_INCREMENTAL_ABS_DEG,
    FIRST_INCREMENTAL_SPEED_DPS,
    FIRST_OPERATION_TIMEOUT_S,
    operation_timeout_s,
    require_healthy_state1,
    validate_first_incremental_move,
    warn_and_countdown,
)

CSV_FIELDS = (
    "timestamp_utc",
    "monotonic_s",
    "event",
    "direction",
    "can_id",
    "dlc",
    "payload_hex",
    "command",
    "delta_deg",
    "speed_dps",
    "voltage_v",
    "error_byte",
    "angle_deg",
    "angle_lsb",
    "sample_offset_s",
    "note",
)

# Measurement-only offsets after the accepted 0xA8 reply. Not motion limits.
POST_COMMAND_SAMPLE_OFFSETS_S: tuple[float, ...] = (0.25, 0.50, 1.0, 2.0)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "Send exactly one LK V2.35 incremental-position command (0xA8). "
        "Requires --confirm-motion. First-version window: "
        f"±{FIRST_INCREMENTAL_ABS_DEG} deg at {FIRST_INCREMENTAL_SPEED_DPS} deg/s. "
        "Does not send 0x88, 0xA0, 0xA1, 0xA2, or 0xA4."
    )
    parser.add_argument(
        "--delta-deg",
        type=float,
        required=True,
        help=(
            "Signed increment in degrees "
            f"(first version: -{FIRST_INCREMENTAL_ABS_DEG} to +{FIRST_INCREMENTAL_ABS_DEG})"
        ),
    )
    parser.add_argument(
        "--speed-dps",
        type=float,
        required=True,
        help=f"Speed limit in deg/s (first version: {FIRST_INCREMENTAL_SPEED_DPS} only)",
    )
    parser.add_argument(
        "--confirm-motion",
        action="store_true",
        help="Required acknowledgement that this process will command motor motion.",
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)

    if not args.confirm_motion:
        print(
            "Refusing motion: pass --confirm-motion. No CAN bus was opened and "
            "no frames were sent.",
            file=sys.stderr,
        )
        return 2

    try:
        config = load_cli_config(args)
    except AcrobatError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    try:
        validate_first_incremental_move(
            angle_deg=args.delta_deg,
            speed_dps=args.speed_dps,
            safety=config.safety,
            armed=True,
        )
    except SafetyError as exc:
        print(f"Limit rejected: {exc}", file=sys.stderr)
        return 2

    return run_incremental_position_test(
        config,
        delta_deg=args.delta_deg,
        speed_dps=args.speed_dps,
        dry_run=args.dry_run,
    )


def run_incremental_position_test(
    config: BenchConfig,
    *,
    delta_deg: float,
    speed_dps: float,
    dry_run: bool,
    countdown_fn: Callable[..., None] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> int:
    """Run the confirmed incremental test. CAN opens only when dry_run is False."""

    command = build_incremental_angle(angle_deg=delta_deg, speed_dps=speed_dps)
    timeout_s = operation_timeout_s(config.safety)
    countdown_s = max(5.0, float(config.safety.motion_countdown_s))
    do_countdown = countdown_fn or warn_and_countdown

    run = create_run_directory(config, "incremental_position")
    write_config_snapshot(run, config)
    metadata = collect_metadata(
        config,
        test_name="incremental_position",
        dry_run=dry_run,
        armed=True,
        extra={
            "delta_deg": delta_deg,
            "speed_dps": speed_dps,
            "command_hex": payload_hex(command),
            "layout": "LK V2.35 / pyLKMotor incremental_position_control",
            "operation_timeout_s": timeout_s,
            "first_version_abs_deg": FIRST_INCREMENTAL_ABS_DEG,
            "first_version_speed_dps": FIRST_INCREMENTAL_SPEED_DPS,
            "post_command_sample_offsets_s": list(POST_COMMAND_SAMPLE_OFFSETS_S),
        },
    )
    write_json(run.metadata_path, metadata)

    print("Acrobat incremental_position (ONE 0xA8 command)", flush=True)
    print(f"  config: {config.source_path}", flush=True)
    print(
        f"  command ID: 0x{config.motor.command_id:03X}  "
        f"response ID: 0x{config.motor.response_id:03X}"
    )
    print(f"  delta: {delta_deg} deg  speed: {speed_dps} deg/s")
    print(f"  packed 0xA8: {payload_hex(command)}")
    print(
        "  layout: DATA[1]=00, DATA[2:4]=uint16 LE deg/s, "
        "DATA[4:8]=int32 LE 0.01 deg/LSB (LK V2.35 / MS-series, not RMD-X)"
    )
    print(f"  dry-run: {dry_run}")
    print(f"  operation timeout: {timeout_s:.1f} s (cap {FIRST_OPERATION_TIMEOUT_S:.0f} s)")
    print(
        "  post-command 0x92 samples at "
        + ", ".join(f"+{offset:g} s" for offset in POST_COMMAND_SAMPLE_OFFSETS_S)
        + " (0x81 waits for this window)"
    )
    print(f"  run dir: {run.path}", flush=True)
    print("  this tool never sends 0x88, 0xA0, 0xA1, 0xA2, or 0xA4", flush=True)

    summary: dict[str, object] = {
        "test_name": "incremental_position",
        "ok": False,
        "dry_run": dry_run,
        "run_dir": str(run.path),
        "failures": [],
        "delta_deg": delta_deg,
        "speed_dps": speed_dps,
        "command_hex": payload_hex(command),
        "layout": "DATA[1]=0x00, speed uint16 LE, angle int32 LE 0.01 deg/LSB",
    }

    with CsvLogger(run.csv_path, CSV_FIELDS) as csv_log:
        _csv_row(
            csv_log,
            event="session",
            note="planned incremental 0xA8",
            delta_deg=delta_deg,
            speed_dps=speed_dps,
            payload=command,
            command=command[0],
            can_id=config.motor.command_id,
            direction="plan",
        )

        if dry_run:
            summary["ok"] = True
            summary["note"] = "dry-run: no CAN open, no transmit, no countdown"
            write_json(run.summary_path, summary)
            print("Dry-run: packed command only. CAN was not opened.", flush=True)
            return 0

        angle_before = None
        angle_samples: list[tuple[float, MultiTurnAngle]] = []
        state1 = None
        state1_after = None
        motion_reply = None
        motor: MotorCAN | None = None
        try:
            with MotorCAN(config, armed=True, dry_run=False) as motor:
                state1 = motor.read_state1()
                _flush_trace(csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps)
                _csv_row(
                    csv_log,
                    event="preflight_state1",
                    direction="rx",
                    payload=state1.payload,
                    command=state1.command,
                    can_id=config.motor.response_id,
                    voltage_v=state1.voltage_v,
                    error_byte=state1.error_byte,
                    delta_deg=delta_deg,
                    speed_dps=speed_dps,
                )
                require_healthy_state1(state1, config.safety)
                print(
                    f"  preflight voltage: {state1.voltage_v:.2f} V  "
                    f"error: 0x{state1.error_byte:02X}"
                )

                angle_before = motor.read_multi_turn()
                _flush_trace(csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps)
                _csv_row(
                    csv_log,
                    event="angle_before",
                    direction="rx",
                    payload=angle_before.payload,
                    command=angle_before.command,
                    can_id=config.motor.response_id,
                    angle_deg=angle_before.angle_deg,
                    angle_lsb=angle_before.angle_lsb,
                    delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    note=f"layout={angle_before.layout}",
                )
                print(
                    f"  angle before: {angle_before.angle_deg:.4f} deg  "
                    f"({angle_before.angle_lsb} * {ANGLE_LSB_DEG} deg, "
                    f"{angle_before.layout})"
                )

                do_countdown(
                    countdown_s,
                    message=(
                        f"About to send ONE incremental 0xA8 ({payload_hex(command)}) "
                        f"to command ID 0x{config.motor.command_id:03X} "
                        f"({config.motor.name})."
                    ),
                )

                deadline = monotonic_fn() + timeout_s
                motion_reply = motor.incremental_move(
                    angle_deg=delta_deg, speed_dps=speed_dps
                )
                t0 = monotonic_fn()
                _flush_trace(csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps)
                _csv_row(
                    csv_log,
                    event="a8_reply",
                    direction="rx",
                    payload=motion_reply,
                    command=motion_reply[0],
                    can_id=config.motor.response_id,
                    delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    monotonic_s=t0,
                    note="accepted",
                )
                print(f"  0xA8 reply: {payload_hex(motion_reply)}")
                if t0 >= deadline:
                    raise CommunicationError(
                        f"Operation exceeded the {timeout_s:.1f}s timeout after 0xA8"
                    )

                angle_samples.extend(
                    _collect_post_command_angles(
                        motor,
                        csv_log,
                        config=config,
                        delta_deg=delta_deg,
                        speed_dps=speed_dps,
                        t0=t0,
                        deadline=deadline,
                        timeout_s=timeout_s,
                        sleep_fn=sleep_fn,
                        monotonic_fn=monotonic_fn,
                    )
                )
                if monotonic_fn() >= deadline:
                    raise CommunicationError(
                        f"Operation exceeded the {timeout_s:.1f}s timeout after sampling"
                    )

                state1_after = motor.read_state1()
                _flush_trace(csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps)
                _csv_row(
                    csv_log,
                    event="postflight_state1",
                    direction="rx",
                    payload=state1_after.payload,
                    command=state1_after.command,
                    can_id=config.motor.response_id,
                    voltage_v=state1_after.voltage_v,
                    error_byte=state1_after.error_byte,
                    delta_deg=delta_deg,
                    speed_dps=speed_dps,
                    monotonic_s=monotonic_fn(),
                )
                require_healthy_state1(state1_after, config.safety)
                print(
                    f"  postflight voltage: {state1_after.voltage_v:.2f} V  "
                    f"error: 0x{state1_after.error_byte:02X}"
                )
        except KeyboardInterrupt:
            summary["failures"] = ["interrupted"]
            write_json(run.summary_path, summary)
            print("Interrupted. Stop 0x81 is sent on exit.", file=sys.stderr)
            return 130
        except DryRunError as exc:
            summary["failures"] = [str(exc)]
            write_json(run.summary_path, summary)
            print(f"Dry-run: {exc}", file=sys.stderr)
            return 0
        except SafetyError as exc:
            summary["failures"] = [str(exc)]
            write_json(run.summary_path, summary)
            print(f"State 1 rejected: {exc}", file=sys.stderr)
            return 1
        except AcrobatError as exc:
            summary["failures"] = [str(exc)]
            write_json(run.summary_path, summary)
            print(f"incremental_position failed: {exc}", file=sys.stderr)
            return 1
        finally:
            if motor is not None:
                _flush_trace(
                    csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps
                )

    observed = None
    settled = None
    if angle_before is not None and angle_samples:
        print("  angle time series after 0xA8:")
        for offset, reading in angle_samples:
            delta = reading.angle_deg - angle_before.angle_deg
            print(
                f"    t+{offset:.3f} s: {reading.angle_deg:.4f} deg  "
                f"(delta {delta:+.4f} deg, {reading.angle_lsb} LSB)"
            )
        settled = angle_samples[-1][1]
        observed = settled.angle_deg - angle_before.angle_deg
        print(
            f"  settled delta: {observed:+.4f} deg from t+{angle_samples[-1][0]:.3f} s "
            f"(requested {delta_deg:+.4f} deg)"
        )

    summary = {
        "test_name": "incremental_position",
        "ok": True,
        "dry_run": False,
        "run_dir": str(run.path),
        "failures": [],
        "delta_deg": delta_deg,
        "speed_dps": speed_dps,
        "command_hex": payload_hex(command),
        "layout": "DATA[1]=0x00, speed uint16 LE, angle int32 LE 0.01 deg/LSB",
        "preflight_voltage_v": None if state1 is None else state1.voltage_v,
        "preflight_error_byte": None if state1 is None else state1.error_byte,
        "postflight_voltage_v": None if state1_after is None else state1_after.voltage_v,
        "postflight_error_byte": None if state1_after is None else state1_after.error_byte,
        "angle_before_deg": None if angle_before is None else angle_before.angle_deg,
        "angle_samples": [
            {
                "offset_s": offset,
                "angle_deg": reading.angle_deg,
                "angle_lsb": reading.angle_lsb,
            }
            for offset, reading in angle_samples
        ],
        "settled_offset_s": None if not angle_samples else angle_samples[-1][0],
        "settled_angle_deg": None if settled is None else settled.angle_deg,
        "observed_delta_deg": observed,
        "motion_reply_hex": None if motion_reply is None else payload_hex(motion_reply),
        "csv": str(run.csv_path),
    }
    write_json(run.summary_path, summary)
    print("INCREMENTAL POSITION COMMAND SENT")
    print("  stop 0x81 is sent after the sample window")
    print(f"  csv: {run.csv_path}")
    return 0


def _collect_post_command_angles(
    motor: MotorCAN,
    csv_log: CsvLogger,
    *,
    config: BenchConfig,
    delta_deg: float,
    speed_dps: float,
    t0: float,
    deadline: float,
    timeout_s: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
) -> list[tuple[float, MultiTurnAngle]]:
    """Read 0x92 at fixed offsets after 0xA8. Does not send 0x81."""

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
        _flush_trace(csv_log, motor, delta_deg=delta_deg, speed_dps=speed_dps)
        _csv_row(
            csv_log,
            event="angle_sample",
            direction="rx",
            payload=reading.payload,
            command=reading.command,
            can_id=config.motor.response_id,
            angle_deg=reading.angle_deg,
            angle_lsb=reading.angle_lsb,
            delta_deg=delta_deg,
            speed_dps=speed_dps,
            sample_offset_s=offset,
            monotonic_s=now,
            note=f"t+{offset:.3f}s layout={reading.layout}",
        )
        samples.append((offset, reading))
    if not samples:
        raise CommunicationError(
            f"No post-command 0x92 samples fit inside the {timeout_s:.1f}s timeout"
        )
    return samples


def _flush_trace(
    csv_log: CsvLogger,
    motor: MotorCAN,
    *,
    delta_deg: float,
    speed_dps: float,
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
            delta_deg=delta_deg,
            speed_dps=speed_dps,
            note="" if accepted else "ignored",
        )


def _csv_row(
    csv_log: CsvLogger,
    *,
    event: str,
    direction: str = "",
    can_id: int | None = None,
    payload: bytes | None = None,
    command: object = None,
    delta_deg: float | None = None,
    speed_dps: float | None = None,
    voltage_v: float | None = None,
    error_byte: int | None = None,
    angle_deg: float | None = None,
    angle_lsb: int | None = None,
    sample_offset_s: float | None = None,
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
            "delta_deg": "" if delta_deg is None else delta_deg,
            "speed_dps": "" if speed_dps is None else speed_dps,
            "voltage_v": "" if voltage_v is None else f"{voltage_v:.2f}",
            "error_byte": "" if error_byte is None else f"0x{error_byte:02X}",
            "angle_deg": "" if angle_deg is None else f"{angle_deg:.4f}",
            "angle_lsb": "" if angle_lsb is None else angle_lsb,
            "sample_offset_s": "" if sample_offset_s is None else f"{sample_offset_s:.3f}",
            "note": note,
        }
    )


if __name__ == "__main__":
    sys.exit(main())
