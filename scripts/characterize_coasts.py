"""Mean friction over whole link-2 coast-downs (link 1 clamped), powered and after an e-stop.

Each coast runs from the moment |omega| falls below 25 rad/s (after >0.8 s at top speed) to
|omega| < 1 rad/s. Mean friction = (E_start - E_end) / |delta theta| with
E = p2*omega^2/2 - p5*cos(theta). One number per coast: the per-band values of a 0.2-0.4 s
coast are too noisy to plot against speed.

Example (data saved in the characterization report):
  python scripts/characterize_coasts.py \
    --powered-run reports/hardware_characterization_2026-11-18/raw/ident_hold_120532 \
    --pi-log reports/hardware_characterization_2026-11-18/raw/pi_estop_samples.csv.gz \
    --window 1794992815 1794992845 "e-stop 12:07" --window 1794992950 1794992980 "e-stop 12:09"
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
from pathlib import Path

import numpy as np

P2, P5 = 0.00244, 0.118


def _open(path: Path):
    return gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz" else path.open(encoding="utf-8")


def smooth_derivs(t: np.ndarray, th: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """500 Hz grid, Gaussian smoothing (sigma 8 ms, about 20 Hz), central-difference speed."""
    g = np.arange(t[0], t[-1], 0.002)
    x = np.interp(g, t, th)
    ker = np.exp(-0.5 * (np.arange(-25, 26) * 0.002 / 0.008) ** 2)
    ker /= ker.sum()
    x = np.convolve(np.pad(x, 25, mode="edge"), ker, mode="valid")
    return g, x, np.gradient(x, g)


def coasts(g: np.ndarray, th: np.ndarray, w: np.ndarray, label: str, *, p2: float, p5: float) -> list[dict]:
    th = th - np.median(th[np.abs(w) < 0.05][:500])  # hanging angle before the spin-up
    fast = np.abs(w) > 25.0
    out = []
    for a in np.flatnonzero(np.diff(fast.astype(int)) == -1):
        if not fast[max(a - 400, 0):a].all():
            continue
        b = a + int(np.argmax(np.abs(w[a:]) < 1.0))
        energy = lambda i: 0.5 * p2 * w[i] ** 2 - p5 * np.cos(th[i])  # noqa: E731
        out.append({
            "run": label, "from_speed": round(float(abs(w[a])), 1), "to_speed": round(float(abs(w[b])), 1),
            "time_s": round(float(g[b] - g[a]), 3), "angle_rad": round(float(abs(th[b] - th[a])), 2),
            "mean_friction_nm": round(float((energy(a) - energy(b)) / abs(th[b] - th[a])), 3),
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--powered-run", type=Path, action="append", default=[], help="run dir with encoders.csv(.gz)")
    ap.add_argument("--pi-log", type=Path, help="Pi samples.csv(.gz) covering the e-stop runs")
    ap.add_argument("--window", nargs=3, action="append", default=[], metavar=("T0", "T1", "LABEL"),
                    help="unix-time window (s) of one e-stop run in the Pi log")
    ap.add_argument("--p2", type=float, default=P2)
    ap.add_argument("--p5", type=float, default=P5)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    res: list[dict] = []
    for run in args.powered_run:
        enc = next(p for p in (run / "encoders.csv", run / "encoders.csv.gz") if p.exists())
        with _open(enc) as fh:
            r = np.array([(float(x["t_real_ns"]), float(x["q1_rad"]), float(x["q2_rad"])) for x in csv.DictReader(fh)])
        res += coasts(*smooth_derivs(r[:, 0] / 1e9, r[:, 1] + r[:, 2]), f"powered ({run.name})", p2=args.p2, p5=args.p5)
    if args.pi_log and args.window:
        with _open(args.pi_log) as fh:
            rows = np.array([(float(x["t_real_ns"]), float(x["shoulder_deg"]), float(x["elbow_deg"]))
                             for x in csv.DictReader(fh) if x["elbow_ok"] == "1" and x["shoulder_ok"] == "1"])
        t = rows[:, 0] / 1e9
        for t0, t1, label in args.window:
            m = (t >= float(t0)) & (t <= float(t1))
            res += coasts(*smooth_derivs(t[m], np.radians(rows[m, 1] + rows[m, 2])), label, p2=args.p2, p5=args.p5)
    for row in res:
        print(row)
    if args.out:
        args.out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
