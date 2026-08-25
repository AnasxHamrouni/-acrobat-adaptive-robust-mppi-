"""Reversal-cycle test (internal motor-angle hysteresis proxy, not backlash)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.entry import campaign_entry, csv_floats
from acrobat.campaign.plans import plan_reversal_cycles
from acrobat.campaign.schema import TEST_REVERSAL_CYCLE


def main(argv: Sequence[str] | None = None) -> int:
    return campaign_entry(
        argv=argv,
        test_type=TEST_REVERSAL_CYCLE,
        description=(
            "Pre-mount reversal cycles (+A, -A). Internal motor-angle proxy only — "
            "not output-side backlash. Live requires --confirm-live, "
            "--max-travel-deg, --max-speed-dps."
        ),
        add_args=_add_args,
        build_plans=_plans,
        extra_from_args=lambda a: {
            "amplitudes_deg": csv_floats(a.amplitudes, [30, 60]),
            "speed_dps": a.speed_dps,
            "cycles": a.cycles,
            "start_positive": not a.start_negative,
        },
    )


def _add_args(parser) -> None:
    parser.add_argument("--amplitudes", default="30,60")
    parser.add_argument("--speed-dps", type=float, default=5.0)
    parser.add_argument("--cycles", type=int, default=20)
    parser.add_argument("--settle-between-s", type=float, default=0.5)
    parser.add_argument("--start-negative", action="store_true")


def _plans(args, config, max_travel, max_speed, _dry):
    return plan_reversal_cycles(
        amplitudes=csv_floats(args.amplitudes, [30, 60]),
        speed_dps=float(args.speed_dps),
        cycles=int(args.cycles),
        settle_between_s=float(args.settle_between_s),
        sample_hz=float(args.sample_hz if args.sample_hz is not None else 50.0),
        final_post_stop_s=float(args.post_stop_s if args.post_stop_s is not None else 10.0),
        start_positive=not bool(args.start_negative),
        max_travel_deg=max_travel,
        max_speed_dps=max_speed,
        yaml_max_speed_dps=config.safety.max_speed_dps,
        yaml_min_speed_dps=config.safety.min_speed_dps,
        allow_large_travel=bool(args.allow_large_travel),
        allow_moderate_speed=bool(args.allow_moderate_speed),
    )


if __name__ == "__main__":
    sys.exit(main())
