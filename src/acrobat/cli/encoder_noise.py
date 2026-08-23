"""Stationary encoder noise logger. Never enables or moves the motor."""

from __future__ import annotations

import statistics
import sys
import time
from typing import Sequence

from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, DryRunError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import payload_hex
from acrobat.runlog import (
    CsvLogger,
    collect_metadata,
    create_run_directory,
    utc_now_iso,
    write_config_snapshot,
    write_json,
)
from acrobat.safety import require_healthy_state1


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "Log stationary encoder samples. No enable, no motion. Motor must stay still."
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=None,
        help="Override experiments.encoder_noise.samples",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=None,
        help="Override experiments.encoder_noise.interval_s",
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)

    try:
        config = load_cli_config(args)
    except AcrobatError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    samples = (
        args.samples
        if args.samples is not None
        else config.experiments.encoder_noise.samples
    )
    interval_s = (
        args.interval
        if args.interval is not None
        else config.experiments.encoder_noise.interval_s
    )
    if samples < 1 or interval_s <= 0:
        print("samples must be >= 1 and interval must be positive", file=sys.stderr)
        return 2

    run = create_run_directory(config, "encoder_noise")
    write_config_snapshot(run, config)
    metadata = collect_metadata(
        config,
        test_name="encoder_noise",
        dry_run=args.dry_run,
        armed=False,
        extra={"samples": samples, "interval_s": interval_s},
    )
    write_json(run.metadata_path, metadata)

    print("Acrobat encoder_noise (read-only, motor must be stationary)", flush=True)
    print(f"  samples: {samples}  interval: {interval_s} s")
    print(f"  command ID: 0x{config.motor.command_id:03X}")
    print(f"  dry-run: {args.dry_run}")
    print(f"  run dir: {run.path}", flush=True)

    summary: dict[str, object] = {
        "test_name": "encoder_noise",
        "ok": False,
        "dry_run": args.dry_run,
        "run_dir": str(run.path),
        "failures": [],
        "samples_requested": samples,
        "samples_recorded": 0,
    }

    fieldnames = [
        "timestamp_utc",
        "monotonic_s",
        "sample_index",
        "corrected",
        "raw",
        "offset",
        "payload_hex",
    ]

    try:
        with MotorCAN(config, armed=False, dry_run=args.dry_run) as motor:
            state1 = motor.read_state1()
            require_healthy_state1(state1, config.safety)
            print(
                f"  pre-check voltage: {state1.voltage_v:.2f} V  "
                f"error: 0x{state1.error_byte:02X}"
            )
            with CsvLogger(run.csv_path, fieldnames) as csv_log:
                corrected_values: list[int] = []
                raw_values: list[int] = []
                for index in range(samples):
                    t0 = time.monotonic()
                    reading = motor.read_encoder()
                    csv_log.write(
                        {
                            "timestamp_utc": utc_now_iso(),
                            "monotonic_s": f"{t0:.6f}",
                            "sample_index": index,
                            "corrected": reading.corrected,
                            "raw": reading.raw,
                            "offset": reading.offset,
                            "payload_hex": payload_hex(reading.payload),
                        }
                    )
                    corrected_values.append(reading.corrected)
                    raw_values.append(reading.raw)
                    remaining = interval_s - (time.monotonic() - t0)
                    if remaining > 0 and index + 1 < samples:
                        time.sleep(remaining)
    except DryRunError as exc:
        summary["failures"] = [str(exc)]
        write_json(run.summary_path, summary)
        print(f"Dry-run: {exc}", file=sys.stderr)
        return 0
    except SafetyError as exc:
        summary["failures"] = [str(exc)]
        write_json(run.summary_path, summary)
        print(f"Refusing encoder_noise: {exc}", file=sys.stderr)
        return 1
    except AcrobatError as exc:
        summary["failures"] = [str(exc)]
        write_json(run.summary_path, summary)
        print(f"encoder_noise failed: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        summary["failures"] = ["interrupted"]
        write_json(run.summary_path, summary)
        print("Interrupted. Stop 0x81 is sent on exit.", file=sys.stderr)
        return 130

    stats = _stats(corrected_values)
    summary = {
        "test_name": "encoder_noise",
        "ok": True,
        "dry_run": False,
        "run_dir": str(run.path),
        "failures": [],
        "samples_requested": samples,
        "samples_recorded": len(corrected_values),
        "interval_s": interval_s,
        "precheck_voltage_v": state1.voltage_v,
        "precheck_error_byte": state1.error_byte,
        "corrected": stats,
        "raw": _stats(raw_values),
        "csv": str(run.csv_path),
    }
    write_json(run.summary_path, summary)
    print()
    print(f"Recorded {len(corrected_values)} samples")
    print(f"  corrected mean={stats['mean']:.3f} stdev={stats['stdev']:.3f}")
    print(f"  min={stats['min']} max={stats['max']} unique={stats['unique']}")
    print(f"  csv: {run.csv_path}")
    return 0


def _stats(values: list[int]) -> dict[str, float | int]:
    return {
        "mean": float(statistics.fmean(values)),
        "stdev": float(statistics.stdev(values)) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
        "unique": len(set(values)),
        "first": values[0],
        "last": values[-1],
    }


if __name__ == "__main__":
    sys.exit(main())
