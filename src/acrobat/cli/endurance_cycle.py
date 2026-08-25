"""Unloaded endurance cycles (reliability/drift; not thermal validation)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.entry import campaign_entry
from acrobat.campaign.plans import plan_endurance
from acrobat.campaign.schema import TEST_ENDURANCE_CYCLE
from acrobat.exceptions import SafetyError


def main(argv: Sequence[str] | None = None) -> int:
    return campaign_entry(
        argv=argv,
        test_type=TEST_ENDURANCE_CYCLE,
        description=(
            "Pre-mount endurance cycles. Not a thermal, current, or load test. "
            "Live requires --confirm-live, --max-travel-deg, --max-speed-dps, "
            "and --allow-endurance."
        ),
        add_args=_add_args,
        build_plans=_plans,
        extra_from_args=lambda a: {
            "amplitude_deg": a.amplitude_deg,
            "speed_dps": a.speed_dps,
            "cycles": a.cycles,
            "allow_endurance": bool(a.allow_endurance),
        },
    )


def _add_args(parser) -> None:
    parser.add_argument("--amplitude-deg", type=float, default=30.0)
    parser.add_argument("--speed-dps", type=float, default=5.0)
    parser.add_argument("--cycles", type=int, default=100)
    parser.add_argument("--health-every", type=int, default=10)
    parser.add_argument("--pause-every", type=int, default=10)
    parser.add_argument("--pause-s", type=float, default=1.0)
    parser.add_argument(
        "--allow-endurance",
        action="store_true",
        help="Required to plan/run endurance cycles.",
    )


def _plans(args, config, max_travel, max_speed, dry_run):
    if not args.allow_endurance:
        raise SafetyError("endurance planning requires --allow-endurance")
    if not dry_run and not args.confirm_live:
        raise SafetyError("Live endurance requires --confirm-live")
    return plan_endurance(
        amplitude_deg=float(args.amplitude_deg),
        speed_dps=float(args.speed_dps),
        cycles=int(args.cycles),
        sample_hz=float(args.sample_hz if args.sample_hz is not None else 20.0),
        health_every=int(args.health_every),
        pause_every=int(args.pause_every),
        pause_s=float(args.pause_s),
        final_post_stop_s=float(args.post_stop_s if args.post_stop_s is not None else 10.0),
        max_travel_deg=max_travel,
        max_speed_dps=max_speed,
        yaml_max_speed_dps=config.safety.max_speed_dps,
        yaml_min_speed_dps=config.safety.min_speed_dps,
        allow_large_travel=bool(args.allow_large_travel),
        allow_moderate_speed=bool(args.allow_moderate_speed),
    )


if __name__ == "__main__":
    sys.exit(main())
