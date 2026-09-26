"""Write a fit trajectory and a held-out trajectory.

Position files (default):
  PYTHONPATH=src python3 -m acrobat.cli.make_excitation --out-dir data/excitation

Current files, played only after the torque probe returns iq_feedback_present:
  PYTHONPATH=src python3 -m acrobat.cli.make_excitation --out-dir data/excitation --iq
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from acrobat.exceptions import SafetyError
from acrobat.identify.excitation import (
    DEFAULT_DURATION_S,
    DEFAULT_IQ_AMPLITUDE,
    DEFAULT_MAX_SPEED_DPS,
    DEFAULT_TRAVEL_CAP_DEG,
    write_iq_pair,
    write_reference_pair,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("data/excitation"))
    parser.add_argument("--duration-s", type=float, default=DEFAULT_DURATION_S)
    parser.add_argument(
        "--max-travel-deg",
        type=float,
        default=DEFAULT_TRAVEL_CAP_DEG,
        help=f"Peak |angle| cap (default {DEFAULT_TRAVEL_CAP_DEG:g}°)",
    )
    parser.add_argument(
        "--max-speed-dps",
        type=float,
        default=DEFAULT_MAX_SPEED_DPS,
        help=f"Peak rate and 0xA8 speed limit (default {DEFAULT_MAX_SPEED_DPS:g})",
    )
    parser.add_argument(
        "--iq",
        action="store_true",
        help="Also write fit_iq.csv and holdout_iq.csv (integer iqControl)",
    )
    parser.add_argument("--iq-amplitude", type=int, default=DEFAULT_IQ_AMPLITUDE)
    args = parser.parse_args(argv)
    try:
        fit_path, holdout_path = write_reference_pair(
            args.out_dir,
            duration_s=args.duration_s,
            travel_cap_deg=args.max_travel_deg,
            max_speed_dps=args.max_speed_dps,
        )
        print(f"wrote {fit_path}")
        print(f"wrote {holdout_path}")
        if args.iq:
            iq_fit, iq_hold = write_iq_pair(
                args.out_dir,
                duration_s=args.duration_s,
                iq_amplitude=args.iq_amplitude,
            )
            print(f"wrote {iq_fit}")
            print(f"wrote {iq_hold}")
    except SafetyError as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
