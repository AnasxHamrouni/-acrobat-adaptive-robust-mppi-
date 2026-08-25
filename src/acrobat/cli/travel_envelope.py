"""Progressive unloaded travel-envelope test (internal motor angle only)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.entry import campaign_entry, csv_floats
from acrobat.campaign.plans import plan_travel_envelope
from acrobat.campaign.schema import TEST_TRAVEL_ENVELOPE


def main(argv: Sequence[str] | None = None) -> int:
    return campaign_entry(
        argv=argv,
        test_type=TEST_TRAVEL_ENVELOPE,
        description=(
            "Pre-mount travel-envelope test of the MS12025 V3 elbow motor. "
            "Default dry-run. Live requires --confirm-live, --max-travel-deg, "
            "and --max-speed-dps. Internal motor-angle only. 0x81 is stop, not hold."
        ),
        add_args=_add_args,
        build_plans=_plans,
        extra_from_args=lambda a: {
            "amplitudes_deg": csv_floats(a.amplitudes, [10, 30, 60, 90]),
            "speed_dps": a.speed_dps,
            "repetitions": a.repetitions,
        },
    )


def _add_args(parser) -> None:
    parser.add_argument("--amplitudes", default="10,30,60,90", help="Comma-separated |deg|")
    parser.add_argument("--speed-dps", type=float, default=2.0)
    parser.add_argument("--repetitions", type=int, default=3)


def _plans(args, config, max_travel, max_speed, _dry):
    amps = csv_floats(args.amplitudes, [10, 30, 60, 90])
    return plan_travel_envelope(
        amplitudes=amps,
        speed_dps=float(args.speed_dps),
        repetitions=int(args.repetitions),
        settle_s=float(args.settle_s if args.settle_s is not None else 2.0),
        post_stop_s=float(args.post_stop_s if args.post_stop_s is not None else 10.0),
        sample_hz=float(args.sample_hz if args.sample_hz is not None else 20.0),
        max_travel_deg=max_travel,
        max_speed_dps=max_speed,
        yaml_max_speed_dps=config.safety.max_speed_dps,
        yaml_min_speed_dps=config.safety.min_speed_dps,
        allow_large_travel=bool(args.allow_large_travel),
        allow_moderate_speed=bool(args.allow_moderate_speed),
    )


if __name__ == "__main__":
    sys.exit(main())
