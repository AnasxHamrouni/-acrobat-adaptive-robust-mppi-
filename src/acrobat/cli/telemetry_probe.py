"""Telemetry-only 0x92 CAN diagnostic (no motion, no stop)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.cli_common import resolve_dry_run
from acrobat.campaign.telemetry_probe import (
    DEFAULT_SAMPLE_HZ,
    run_telemetry_probe,
    validate_probe_timing,
)
from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, SafetyError


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "Telemetry-only 0x92 diagnostic. Default dry-run. "
        "Live requires --confirm-live. Transmits 0x92 only; never motion or stop. "
        "INTERNAL MOTOR ANGLE ONLY."
    )
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="Required to open SocketCAN and transmit 0x92. Default is dry-run.",
    )
    parser.add_argument(
        "--duration-s",
        type=float,
        default=None,
        help="Required. Probe duration in [5, 120] seconds.",
    )
    parser.add_argument(
        "--sample-hz",
        type=float,
        default=DEFAULT_SAMPLE_HZ,
        help="0x92 query rate in [5, 20] Hz (default: 10).",
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    dry_run = resolve_dry_run(args)
    try:
        if args.config is None:
            raise SafetyError("--config PATH is required. No CAN bus was opened.")
        if args.duration_s is None:
            raise SafetyError(
                "--duration-s is required (5–120 s). No CAN bus was opened."
            )
        duration_s, sample_hz = validate_probe_timing(
            duration_s=args.duration_s,
            sample_hz=args.sample_hz,
        )
        config = load_cli_config(args)
    except (AcrobatError, SafetyError, ValueError) as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2
    return run_telemetry_probe(
        config,
        duration_s=duration_s,
        sample_hz=sample_hz,
        dry_run=dry_run,
    )


if __name__ == "__main__":
    sys.exit(main())
