"""Mid-motion 0x81 stop-response test (stop, not braking/hold/torque)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.entry import campaign_entry, csv_floats
from acrobat.campaign.plans import plan_stop_response
from acrobat.campaign.schema import TEST_STOP_RESPONSE
from acrobat.exceptions import SafetyError


def main(argv: Sequence[str] | None = None) -> int:
    return campaign_entry(
        argv=argv,
        test_type=TEST_STOP_RESPONSE,
        description=(
            "Pre-mount 0x81 stop-response during bounded 0xA8 motion. "
            "Does not measure braking, holding, or torque. Live requires "
            "--confirm-live, --max-travel-deg, --max-speed-dps, and "
            "--allow-mid-motion-stop."
        ),
        add_args=_add_args,
        build_plans=_plans,
        extra_from_args=lambda a: {
            "amplitudes_deg": csv_floats(a.amplitudes, [30, 60]),
            "speeds_dps": csv_floats(a.speeds, [2, 5]),
            "stop_fractions": csv_floats(a.stop_fractions, [0.25, 0.50, 0.75]),
            "allow_mid_motion_stop": bool(a.allow_mid_motion_stop),
        },
    )


def _add_args(parser) -> None:
    parser.add_argument("--amplitudes", default="30,60")
    parser.add_argument("--speeds", default="2,5")
    parser.add_argument("--stop-fractions", default="0.25,0.50,0.75")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument(
        "--allow-mid-motion-stop",
        action="store_true",
        help="Required for live (and to plan) mid-motion 0x81 trials.",
    )


def _plans(args, config, max_travel, max_speed, dry_run):
    if not dry_run and not args.allow_mid_motion_stop:
        raise SafetyError("Live stop-response requires --allow-mid-motion-stop")
    if not args.allow_mid_motion_stop:
        raise SafetyError("stop-response planning requires --allow-mid-motion-stop")
    return plan_stop_response(
        amplitudes=csv_floats(args.amplitudes, [30, 60]),
        speeds=csv_floats(args.speeds, [2, 5]),
        stop_fractions=csv_floats(args.stop_fractions, [0.25, 0.50, 0.75]),
        repetitions=int(args.repetitions),
        sample_hz=float(args.sample_hz if args.sample_hz is not None else 50.0),
        post_stop_s=float(args.post_stop_s if args.post_stop_s is not None else 10.0),
        max_travel_deg=max_travel,
        max_speed_dps=max_speed,
        yaml_max_speed_dps=config.safety.max_speed_dps,
        yaml_min_speed_dps=config.safety.min_speed_dps,
        allow_large_travel=bool(args.allow_large_travel),
        allow_moderate_speed=bool(args.allow_moderate_speed),
    )


if __name__ == "__main__":
    sys.exit(main())
