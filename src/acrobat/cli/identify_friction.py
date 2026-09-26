"""Fit passive friction, and k_tau when the log contains iq_cmd.

Example:
  PYTHONPATH=src python3 -m acrobat.cli.identify_friction data/passive_swing.csv \\
      --holdout data/passive_swing_2.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from acrobat.identify.friction import (
    IdentifyError,
    default_output_dir,
    fit_friction,
    load_dual_csv,
    plot_unwrapped,
    write_fit,
    write_plant_friction,
)
from acrobat.plant import DEFAULT_PLANT_PATH, PlantError, load_plant


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Dual-Orbis CSV (shoulder and elbow)")
    parser.add_argument("--holdout", type=Path, default=None, help="Second swing, not used in the fit")
    parser.add_argument("--plant", type=Path, default=DEFAULT_PLANT_PATH)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Default: data/identification/<utc stamp>",
    )
    parser.add_argument(
        "--write-plant",
        action="store_true",
        help="Write b1, b2, fc1, fc2 into the plant YAML. k_tau stays in friction.json.",
    )
    parser.add_argument("--no-plot", action="store_true")
    parser.add_argument("--speed-floor", type=float, default=0.05)
    args = parser.parse_args(argv)

    try:
        plant = load_plant(args.plant)
        result = fit_friction(
            args.csv,
            plant,
            holdout_path=args.holdout,
            speed_floor_rad_s=args.speed_floor,
        )
    except (IdentifyError, PlantError, OSError) as exc:
        print(f"Fit failed: {exc}", file=sys.stderr)
        return 1

    out_dir = args.out_dir or default_output_dir()
    json_path = write_fit(result, out_dir)
    print(
        f"b1={result.b1:.6g}  b2={result.b2:.6g}  "
        f"fc1={result.fc1:.6g}  fc2={result.fc2:.6g}  "
        f"samples={result.sample_count}  residual_rms={result.residual_rms_nm:.6g} N·m"
    )
    if result.k_tau is not None:
        print(f"k_tau={result.k_tau:.6g} N·m per iq count")
    if result.holdout is not None:
        h = result.holdout
        print(
            "holdout passive replay  "
            f"shoulder_rms={h['passive_shoulder_rms_deg']:.3f}°  "
            f"elbow_rms={h['passive_elbow_rms_deg']:.3f}°"
        )
        if "driven_elbow_rms_deg" in h:
            print(
                "holdout driven replay  "
                f"shoulder_rms={h['driven_shoulder_rms_deg']:.3f}°  "
                f"elbow_rms={h['driven_elbow_rms_deg']:.3f}°"
            )
    print(f"wrote {json_path}")

    if not args.no_plot:
        series = load_dual_csv(args.csv)
        plot_path = plot_unwrapped(series, out_dir / "angles.png")
        if plot_path is None:
            print("matplotlib is not installed; skipped angles.png", file=sys.stderr)
        else:
            print(f"wrote {plot_path}")

    if args.write_plant:
        write_plant_friction(args.plant, result)
        print(f"updated friction in {args.plant}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
