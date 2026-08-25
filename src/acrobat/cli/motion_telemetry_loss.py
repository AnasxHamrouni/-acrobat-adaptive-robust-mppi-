"""Bench-only motion telemetry-loss benchmark (internal motor angle / 0x92)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.cli_common import require_live_envelope, resolve_dry_run
from acrobat.campaign.plans import plan_travel_envelope
from acrobat.campaign.schema import TEST_MOTION_TELEMETRY_LOSS
from acrobat.campaign.session import run_campaign
from acrobat.campaign.telemetry_loss import (
    TELEMETRY_LOSS_AMPLITUDE_DEG,
    TELEMETRY_LOSS_POST_STOP_S,
    TELEMETRY_LOSS_REPETITIONS,
    TELEMETRY_LOSS_SAMPLE_HZ,
    TELEMETRY_LOSS_SETTLE_S,
    TELEMETRY_LOSS_SPEED_DPS,
    TELEMETRY_LOSS_WARNING,
)
from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, SafetyError


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "BENCH-ONLY 0x92 telemetry-loss characterization. Default dry-run. "
        "Live requires --confirm-live and --confirm-telemetry-loss-benchmark. "
        "Fixed profile: 10 deg, 2 deg/s, 3 repetitions, 20 Hz, settle 2 s, post-stop 10 s. "
        "Internal motor angle only. Continues through isolated missing 0x92 replies; "
        "aborts after 5 consecutive misses. 0x81 is stop, not hold."
    )
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="Required to open CAN and transmit. Default is dry-run.",
    )
    parser.add_argument(
        "--confirm-telemetry-loss-benchmark",
        action="store_true",
        help="Second live gate: acknowledge this is not a production control policy.",
    )
    parser.add_argument(
        "--max-travel-deg",
        type=float,
        default=None,
        help="Required for live: conservative cumulative |0xA8| travel ceiling (deg).",
    )
    parser.add_argument(
        "--max-speed-dps",
        type=float,
        default=None,
        help="Required for live: commanded-speed ceiling (deg/s).",
    )
    parser.add_argument(
        "--allow-large-travel",
        action="store_true",
        help="Permit |command| amplitudes above 30 deg (not required for this 10 deg profile).",
    )
    parser.add_argument(
        "--allow-moderate-speed",
        action="store_true",
        help="Permit commanded speeds above 2 deg/s (not required for this 2 deg/s profile).",
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    dry_run = resolve_dry_run(args)
    print(TELEMETRY_LOSS_WARNING, flush=True)
    try:
        if (not dry_run) and not bool(args.confirm_telemetry_loss_benchmark):
            raise SafetyError(
                "Live telemetry-loss benchmark requires --confirm-live and "
                "--confirm-telemetry-loss-benchmark. No CAN bus was opened."
            )
        config = load_cli_config(args)
        max_travel, max_speed = require_live_envelope(args, dry_run=dry_run)
        plans = plan_travel_envelope(
            amplitudes=[TELEMETRY_LOSS_AMPLITUDE_DEG],
            speed_dps=TELEMETRY_LOSS_SPEED_DPS,
            repetitions=TELEMETRY_LOSS_REPETITIONS,
            settle_s=TELEMETRY_LOSS_SETTLE_S,
            post_stop_s=TELEMETRY_LOSS_POST_STOP_S,
            sample_hz=TELEMETRY_LOSS_SAMPLE_HZ,
            max_travel_deg=max_travel,
            max_speed_dps=max_speed,
            yaml_max_speed_dps=config.safety.max_speed_dps,
            yaml_min_speed_dps=config.safety.min_speed_dps,
            allow_large_travel=bool(args.allow_large_travel),
            allow_moderate_speed=bool(args.allow_moderate_speed),
        )
        extra = {
            "max_travel_deg": max_travel,
            "max_speed_dps": max_speed,
            "allow_large_travel": bool(args.allow_large_travel),
            "allow_moderate_speed": bool(args.allow_moderate_speed),
            "confirm_live": bool(args.confirm_live),
            "confirm_telemetry_loss_benchmark": bool(args.confirm_telemetry_loss_benchmark),
            "amplitude_deg": TELEMETRY_LOSS_AMPLITUDE_DEG,
            "speed_dps": TELEMETRY_LOSS_SPEED_DPS,
            "repetitions": TELEMETRY_LOSS_REPETITIONS,
            "sample_hz": TELEMETRY_LOSS_SAMPLE_HZ,
            "settle_s": TELEMETRY_LOSS_SETTLE_S,
            "post_stop_s": TELEMETRY_LOSS_POST_STOP_S,
            "signed_command_order_deg": [p.requested_delta_deg for p in plans],
        }
    except (AcrobatError, SafetyError, ValueError) as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2
    return run_campaign(
        config,
        test_type=TEST_MOTION_TELEMETRY_LOSS,
        plans=plans,
        dry_run=dry_run,
        extra_metadata=extra,
        telemetry_loss_mode=True,
    )


if __name__ == "__main__":
    sys.exit(main())
