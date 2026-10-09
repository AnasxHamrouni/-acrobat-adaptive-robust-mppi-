"""Read-only CAN round-trip ladder for the motor bus (gates E1, E2)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.can_rtt import (
    DEFAULT_REPLY_TIMEOUT_S,
    DEFAULT_STEP_S,
    E1_RTT_P99_US,
    run_can_rtt,
    validate_plan,
)
from acrobat.campaign.cli_common import parse_csv_floats, resolve_dry_run
from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, SafetyError


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "Query round trip of 0x92 at a ladder of rates, with 0x9A at each step boundary. "
        "Default dry-run. Live requires --confirm-live. Never sends stop, enable, motion, or current."
    )
    parser.add_argument("--confirm-live", action="store_true",
                        help="Required to open SocketCAN and transmit. Default is dry-run.")
    parser.add_argument("--rates-hz", default="50,100,250,500,1000",
                        help="Comma-separated query rates, each in [1, 1000] Hz")
    parser.add_argument("--step-s", type=float, default=DEFAULT_STEP_S,
                        help="Seconds per rate, in [2, 300] (default 60)")
    parser.add_argument("--reply-timeout-s", type=float, default=DEFAULT_REPLY_TIMEOUT_S,
                        help="Wait for each reply, in [0.001, 0.25] s (default 0.02)")
    parser.add_argument("--rtt-p99-us", type=float, default=E1_RTT_P99_US,
                        help="E1 pass line for the RTT p99 (default 1000 us)")
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    dry_run = resolve_dry_run(args)
    try:
        if args.config is None:
            raise SafetyError("--config PATH is required. No CAN bus was opened.")
        rates, step_s, timeout = validate_plan(
            rates_hz=parse_csv_floats(args.rates_hz),
            step_s=args.step_s,
            reply_timeout_s=args.reply_timeout_s,
        )
        config = load_cli_config(args)
    except (AcrobatError, SafetyError, ValueError) as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2
    return run_can_rtt(
        config,
        rates_hz=rates,
        step_s=step_s,
        reply_timeout_s=timeout,
        dry_run=dry_run,
        rtt_p99_us=args.rtt_p99_us,
    )


if __name__ == "__main__":
    sys.exit(main())
