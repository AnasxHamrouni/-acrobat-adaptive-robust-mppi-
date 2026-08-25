"""Step-response characterization (internal motor angle only)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.entry import campaign_entry, csv_floats
from acrobat.campaign.plans import plan_step_response
from acrobat.campaign.schema import TEST_STEP_RESPONSE


def main(argv: Sequence[str] | None = None) -> int:
    return campaign_entry(
        argv=argv,
        test_type=TEST_STEP_RESPONSE,
        description=(
            "Pre-mount step-response test. Default dry-run. Live requires "
            "--confirm-live, --max-travel-deg, --max-speed-dps. "
            "Internal motor-angle only; unresolved metrics are marked, not guessed."
        ),
        add_args=_add_args,
        build_plans=_plans,
        extra_from_args=lambda a: {
            "amplitudes_deg": csv_floats(a.amplitudes, [5, 15, 30, 60]),
            "speeds_dps": csv_floats(a.speeds, [2, 5, 10]),
            "repetitions": a.repetitions,
        },
    )


def _add_args(parser) -> None:
    parser.add_argument("--amplitudes", default="5,15,30,60")
    parser.add_argument("--speeds", default="2,5,10")
    parser.add_argument("--repetitions", type=int, default=5)


def _plans(args, config, max_travel, max_speed, _dry):
    return plan_step_response(
        amplitudes=csv_floats(args.amplitudes, [5, 15, 30, 60]),
        speeds=csv_floats(args.speeds, [2, 5, 10]),
        repetitions=int(args.repetitions),
        settle_s=float(args.settle_s if args.settle_s is not None else 2.0),
        post_stop_s=float(args.post_stop_s if args.post_stop_s is not None else 10.0),
        sample_hz=float(args.sample_hz if args.sample_hz is not None else 50.0),
        max_travel_deg=max_travel,
        max_speed_dps=max_speed,
        yaml_max_speed_dps=config.safety.max_speed_dps,
        yaml_min_speed_dps=config.safety.min_speed_dps,
        allow_large_travel=bool(args.allow_large_travel),
        allow_moderate_speed=bool(args.allow_moderate_speed),
    )


if __name__ == "__main__":
    sys.exit(main())
