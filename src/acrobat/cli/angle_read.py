"""Read-only multi-turn angle query (0x92). Never enables or moves."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, DryRunError
from acrobat.motor import MotorCAN
from acrobat.protocol import ANGLE_LSB_DEG, payload_hex
from acrobat.runlog import (
    collect_metadata,
    create_run_directory,
    write_config_snapshot,
    write_json,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "Query LK MS12025 multi-turn angle (0x92). No enable, no motion."
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)

    try:
        config = load_cli_config(args)
    except AcrobatError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    run = create_run_directory(config, "angle_read")
    write_config_snapshot(run, config)
    metadata = collect_metadata(
        config,
        test_name="angle_read",
        dry_run=args.dry_run,
        armed=False,
    )
    write_json(run.metadata_path, metadata)

    print("Acrobat angle_read (read-only, command 0x92)", flush=True)
    print(f"  config: {config.source_path}", flush=True)
    print(f"  interface: {config.can.interface} {config.can.channel} @ {config.can.bitrate} bit/s")
    print(f"  motor: {config.motor.name} node {config.motor.node_id}")
    print(f"  command ID: 0x{config.motor.command_id:03X}  response ID: 0x{config.motor.response_id:03X}")
    print(f"  dry-run: {args.dry_run}")
    print(f"  run dir: {run.path}")
    print("  this tool never sends 0x88 or 0xA8", flush=True)

    summary: dict[str, object] = {
        "test_name": "angle_read",
        "ok": False,
        "dry_run": args.dry_run,
        "run_dir": str(run.path),
        "failures": [],
    }

    try:
        with MotorCAN(config, armed=False, dry_run=args.dry_run) as motor:
            reading = motor.read_multi_turn()
    except DryRunError as exc:
        summary["failures"] = [str(exc)]
        write_json(run.summary_path, summary)
        print(f"Dry-run: {exc}", file=sys.stderr)
        return 0
    except AcrobatError as exc:
        summary["failures"] = [str(exc)]
        write_json(run.summary_path, summary)
        print(f"angle_read failed: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        summary["failures"] = ["interrupted"]
        write_json(run.summary_path, summary)
        print("Interrupted. Stop 0x81 is sent on exit.", file=sys.stderr)
        return 130

    print()
    print("Multi-turn angle (0x92)")
    print(f"  payload: {payload_hex(reading.payload)}")
    print(f"  primary layout: {reading.layout}  (LK V2.35 / MS-series, not RMD-X V3/V4)")
    print(f"  angle_lsb: {reading.angle_lsb}")
    print(f"  angle_deg: {reading.angle_deg:.4f}  ({reading.angle_lsb} * {ANGLE_LSB_DEG} deg)")
    print()
    print("  Candidate decodes (only VERIFIED is used as primary):")
    for candidate in reading.candidates:
        tag = "VERIFIED" if candidate.verified else "UNVERIFIED"
        print(f"    [{tag}] {candidate.key}: lsb={candidate.raw_lsb}  deg={candidate.angle_deg:.4f}")
        print(f"             {candidate.label}")
        print(f"             {candidate.notes}")

    summary = {
        "test_name": "angle_read",
        "ok": True,
        "dry_run": False,
        "run_dir": str(run.path),
        "failures": [],
        "multi_turn": {
            "command": reading.command,
            "layout": reading.layout,
            "angle_lsb": reading.angle_lsb,
            "angle_deg": reading.angle_deg,
            "units": "DATA[1:7] signed 7-byte LE, 0.01 deg/LSB (LK V2.35 / MS-series)",
            "payload_hex": payload_hex(reading.payload),
            "candidates": [
                {
                    "key": item.key,
                    "raw_lsb": item.raw_lsb,
                    "angle_deg": item.angle_deg,
                    "verified": item.verified,
                    "notes": item.notes,
                }
                for item in reading.candidates
            ],
        },
    }
    write_json(run.summary_path, summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
