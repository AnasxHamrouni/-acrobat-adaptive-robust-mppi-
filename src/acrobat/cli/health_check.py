"""Read-only motor health check: State 1 + encoder. Never enables or moves."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, DryRunError
from acrobat.motor import MotorCAN
from acrobat.protocol import payload_hex
from acrobat.runlog import (
    collect_metadata,
    create_run_directory,
    write_config_snapshot,
    write_json,
)
from acrobat.safety import evaluate_state1_health


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "Query LK MS12025 State 1 and encoder. No enable, no motion."
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)

    try:
        config = load_cli_config(args)
    except AcrobatError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    run = create_run_directory(config, "health_check")
    write_config_snapshot(run, config)
    metadata = collect_metadata(
        config,
        test_name="health_check",
        dry_run=args.dry_run,
        armed=False,
    )
    write_json(run.metadata_path, metadata)

    print("Acrobat health_check (read-only)", flush=True)
    print(f"  config: {config.source_path}", flush=True)
    print(f"  interface: {config.can.interface} {config.can.channel} @ {config.can.bitrate} bit/s")
    print(f"  motor: {config.motor.name} node {config.motor.node_id}")
    print(f"  command ID: 0x{config.motor.command_id:03X}  response ID: 0x{config.motor.response_id:03X}")
    print(f"  dry-run: {args.dry_run}")
    print(f"  run dir: {run.path}")
    print("  this tool never sends 0x88 or 0xA8", flush=True)

    summary: dict[str, object] = {
        "test_name": "health_check",
        "ok": False,
        "dry_run": args.dry_run,
        "run_dir": str(run.path),
        "failures": [],
    }

    try:
        with MotorCAN(config, armed=False, dry_run=args.dry_run) as motor:
            state1 = motor.read_state1()
            encoder = motor.read_encoder()
    except DryRunError as exc:
        summary["failures"] = [str(exc)]
        write_json(run.summary_path, summary)
        print(f"Dry-run: {exc}", file=sys.stderr)
        return 0
    except AcrobatError as exc:
        summary["failures"] = [str(exc)]
        write_json(run.summary_path, summary)
        print(f"Health check failed: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        summary["failures"] = ["interrupted"]
        write_json(run.summary_path, summary)
        print("Interrupted. Stop 0x81 is sent on exit.", file=sys.stderr)
        return 130

    health_failures = evaluate_state1_health(state1, config.safety)
    expected = encoder.expected_corrected(modulus=config.motor.encoder_resolution)
    wrap_ok = encoder.corrected == expected

    print()
    print("State 1 (0x9A)")
    print(f"  payload: {payload_hex(state1.payload)}")
    print(f"  voltage: {state1.voltage_v:.2f} V  (raw {state1.voltage_raw})")
    print(f"  error byte: 0x{state1.error_byte:02X}")
    print(f"  temperature raw: {state1.temperature_raw}  (UNVALIDATED, ignored)")
    print()
    print("Encoder (0x90)")
    print(f"  payload: {payload_hex(encoder.payload)}")
    print(f"  corrected: {encoder.corrected}")
    print(f"  raw: {encoder.raw}")
    print(f"  offset: {encoder.offset}")
    print(f"  (raw - offset) mod {config.motor.encoder_resolution} = {expected}")
    print(f"  wraparound match: {wrap_ok}")
    if (
        config.motor.encoder_offset_hint is not None
        and encoder.offset != config.motor.encoder_offset_hint
    ):
        print(
            f"  note: offset {encoder.offset} differs from config hint "
            f"{config.motor.encoder_offset_hint}"
        )

    if not wrap_ok:
        health_failures.append(
            f"encoder wraparound mismatch: motor corrected={encoder.corrected}, "
            f"expected={expected}"
        )

    ok = not health_failures
    summary = {
        "test_name": "health_check",
        "ok": ok,
        "dry_run": False,
        "run_dir": str(run.path),
        "failures": health_failures,
        "state1": {
            "voltage_v": state1.voltage_v,
            "voltage_raw": state1.voltage_raw,
            "error_byte": state1.error_byte,
            "temperature_raw": state1.temperature_raw,
            "payload_hex": payload_hex(state1.payload),
        },
        "encoder": {
            "corrected": encoder.corrected,
            "raw": encoder.raw,
            "offset": encoder.offset,
            "expected_corrected": expected,
            "wraparound_match": wrap_ok,
            "payload_hex": payload_hex(encoder.payload),
        },
    }
    write_json(run.summary_path, summary)

    if ok:
        print()
        print("HEALTH CHECK PASSED")
        return 0
    print()
    print("HEALTH CHECK FAILED")
    for item in health_failures:
        print(f"  - {item}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
