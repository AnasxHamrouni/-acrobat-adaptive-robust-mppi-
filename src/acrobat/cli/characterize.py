"""acrobat-characterize: analyse drive and base characterization runs (no hardware access).

  acrobat-characterize drive RUN_DIR [--release RUN_DIR] --out DIR
  acrobat-characterize phone FILE.csv --idle-s 10 --out DIR
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

import numpy as np

from acrobat.identify.characterize import (
    read_pi_samples,
    DEFAULT_K,
    DEFAULT_P2,
    DEFAULT_P5,
    coast_curve,
    drive_curves,
    friction_model,
    phone_vibration,
)

# Identified elbow + motor friction acting on the link-2 speed (link 1 clamped).
CONSTANT = {"b": 0.0082 + 0.00117, "fc": 0.0411 + 0.0380}
VEL_STRENGTH = {"b": 0.0046 + 0.0004, "fc": 0.0735 + 0.0499, "fs": -0.052 - 0.028, "vs": 1.6}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="mode", required=True)
    d = sub.add_parser("drive", help="torque-speed limit and friction curves (link 1 clamped)")
    d.add_argument("run_dir", type=Path, help="hold run, drive powered")
    d.add_argument("--estop-run", type=Path, default=None, help="hold run ended by the e-stop at speed (unpowered coast)")
    d.add_argument("--pi-log", type=Path, default=None, help="Pi samples.csv (or a slice) covering the e-stop run")
    d.add_argument("--p2", type=float, default=DEFAULT_P2)
    d.add_argument("--p5", type=float, default=DEFAULT_P5)
    d.add_argument("--k", type=float, default=DEFAULT_K)
    d.add_argument("--out", type=Path, required=True)
    ph = sub.add_parser("phone", help="base vibration from a phone accelerometer CSV")
    ph.add_argument("csv", type=Path)
    ph.add_argument("--idle-s", type=float, default=10.0, help="seconds at the start with the arm still")
    ph.add_argument("--out", type=Path, required=True)
    return p


def _plot_drive(result: dict, releases: list[dict], out: Path) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    files = []
    ts = result["torque_speed"]
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    for name, mk in (("positive", "o"), ("negative", "s")):
        e = ts.get(name, {})
        if "slope_counts_per_rad_s" in e:
            w = np.linspace(0, e["top_speed_rad_s"], 50)
            ax.plot(w, e["current_at_zero_speed"] + e["slope_counts_per_rad_s"] * w, label=f"{name}: limit line")
        ax.axvline(e.get("top_speed_rad_s", np.nan), ls=":", c="grey")
    for s in result["steady"]:
        ax.plot(abs(s["speed_rad_s"]), abs(s["i_meas"]), "k.", ms=8)
    ax.set_xlabel("motor-shaft speed |ω| (rad/s)")
    ax.set_ylabel("deliverable current |i| (counts)")
    ax.set_title("Torque–speed limit (dots: steady speed at each level)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "torque_speed.png", dpi=150)
    files.append("torque_speed.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    def series(rows, **kw):
        if rows:
            r = sorted(rows, key=lambda x: x["speed_rad_s"])
            ax.plot([x["speed_rad_s"] for x in r], [x["friction_nm"] for x in r], **kw)
    series(result["coast_powered"], marker=".", ls="", label="coast-down, drive powered (incl. drive braking)")
    for rel in releases:
        series(rel["coast_unpowered"], marker="x", ls="", label="coast-down, drive unpowered")
    ax.plot([s["speed_rad_s"] for s in result["steady"]], [s["friction_nm"] for s in result["steady"]], "k*", ms=9, label="steady speed (k·i)")
    v = np.linspace(-28, 28, 400)
    ax.plot(v, friction_model(v, **CONSTANT), c="C3", lw=1, label="identified: constant")
    ax.plot(v, friction_model(v, **VEL_STRENGTH), c="C2", lw=1, label="identified: velocity-strengthening")
    ax.set_xlabel("link-2 speed ω (rad/s)")
    ax.set_ylabel("friction F (N·m)")
    ax.set_title("Elbow + motor friction vs speed (link 1 clamped)")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "friction_vs_speed.png", dpi=150)
    files.append("friction_vs_speed.png")
    plt.close(fig)
    return files


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.mode == "drive":
        result = drive_curves(args.run_dir, p2=args.p2, p5=args.p5, k=args.k)
        releases = []
        if args.estop_run is not None:
            if args.pi_log is None:
                raise SystemExit("--estop-run needs --pi-log")
            releases = [coast_curve(args.estop_run, pi_log=read_pi_samples(args.pi_log), p2=args.p2, p5=args.p5)]
        result["releases"] = releases
        result["plots"] = _plot_drive(result, releases, args.out)
        (args.out / "drive_characterization.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        ts = result["torque_speed"]
        print(f"shoulder moved {result['shoulder_motion_deg']:.1f} deg (should be ~0: link 1 clamped)")
        for name in ("positive", "negative"):
            e = ts[name]
            line = f"  {name}: top speed {e['top_speed_rad_s']:.1f} rad/s"
            if "slope_counts_per_rad_s" in e:
                line += f", limit i = {e['current_at_zero_speed']:.0f} {e['slope_counts_per_rad_s']:+.2f}*|w| counts"
            print(line)
        for key in ("fit_coast_powered", "fit_steady_and_coast"):
            f = result[key]
            if f:
                print(f"  {key}: viscous {f['viscous_nms_rad']:.4f} N*m*s/rad, Coulomb {f['coulomb_nm']:.3f} N*m (rms {f['rms_nm']:.3f}, n {f['n']})")
        for s in result["steady"]:
            print(f"  steady: i_cmd {s['i_cmd']:+.0f} -> {s['speed_rad_s']:+.1f} rad/s, friction {s['friction_nm']:.3f} N*m")
        for rel in releases:
            f = rel.get("fit_coast_unpowered") or {}
            if f:
                print(f"  fit_coast_unpowered: viscous {f['viscous_nms_rad']:.4f}, Coulomb {f['coulomb_nm']:.3f} N*m")
            print(f"  unpowered coast ({Path(rel['run']).name}): from {rel['top_speed_rad_s']:.1f} rad/s, {len(rel['coast_unpowered'])} speed bins")
        print(f"wrote {args.out}")
        return 0
    result = phone_vibration(args.csv, idle_s=args.idle_s)
    (args.out / "phone_vibration.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"{result['sample_rate_hz']} Hz, axes {result['axes']}, active {result['active_s']:.0f} s")
    for b in result["bands"]:
        print(f"  {b['band_hz'][0]:g}-{b['band_hz'][1]:g} Hz: horizontal {b['horizontal_rms_m_s2']:.3f} m/s^2 "
              f"(idle {np.hypot(*b['idle_rms_m_s2'][:2]):.3f}) -> shoulder torque {b['equivalent_shoulder_torque_nm']:.3f} N*m "
              f"= {100 * b['share_of_residual']:.0f}% of the residual")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
