#!/usr/bin/env python3
"""Fit the motor angle against both joint angles (gate E2).

    python3 scripts/align_motor_orbis.py \\
        --motor data/.../can_rtt_HHMMSS/raw.csv \\
        --orbis data/.../orbis_stream_HHMMSS/samples.csv --search-ms 20

Inputs are a log from ``acrobat-can-rtt`` on the Jetson and a log from
``orbis_stream.py`` on the Pi, taken together while the arm is moved by hand
with the motor coasting. Both carry CLOCK_REALTIME stamps, so they line up
once chrony has locked (gate C1).

The fit is ``motor_deg = c1 * shoulder_deg + c2 * elbow_deg + c0``.

* Remote drive (motor on the chassis, belt to link 2): |c1| and |c2| near 1.
* Direct drive (motor at the elbow): c1 near 0, |c2| near 1.

The signs depend on how each encoder is mounted. The residual is what the
belt adds: backlash shows up as a step between the two motion directions
(``hysteresis_deg``), compliance as spread within each direction.

The shoulder and the elbow have to move independently during the log, for
example link 1 swung while link 2 is held pointing one way, then link 2
turned while link 1 is held. Otherwise c1 and c2 cannot be separated and the
verdict is ``insufficient_excitation``.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import benchlib  # noqa: E402

DEFAULT_TOL = 0.02
DIRECT_C1_MAX = 0.1
COLLINEAR_MAX = 0.98
MOVING_DPS = 1.0


def load_motor(path: Path) -> tuple[list[float], list[float]]:
    times: list[float] = []
    angles: list[float] = []
    with Path(path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("valid") != "1" or not row.get("t_reply_real_ns") or not row.get("angle_deg"):
                continue
            t = (int(row["t_request_real_ns"]) + int(row["t_reply_real_ns"])) / 2.0 / 1e9
            times.append(t)
            angles.append(float(row["angle_deg"]))
    order = sorted(range(len(times)), key=times.__getitem__)
    return [times[i] for i in order], [angles[i] for i in order]


def load_orbis(path: Path) -> tuple[list[float], list[float], list[float]]:
    times: list[float] = []
    shoulder: list[float] = []
    elbow: list[float] = []
    with Path(path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("elbow_ok") != "1" or row.get("shoulder_ok") != "1":
                continue
            if row.get("elbow_err") == "1" or row.get("shoulder_err") == "1":
                continue
            times.append(int(row["t_real_ns"]) / 1e9)
            shoulder.append(float(row["shoulder_deg"]))
            elbow.append(float(row["elbow_deg"]))
    order = sorted(range(len(times)), key=times.__getitem__)
    return [times[i] for i in order], [shoulder[i] for i in order], [elbow[i] for i in order]


def interpolate(t_src: list[float], v_src: list[float], t: float, max_gap_s: float) -> float | None:
    i = bisect.bisect_left(t_src, t)
    if i <= 0 or i >= len(t_src):
        return None
    t0, t1 = t_src[i - 1], t_src[i]
    if t1 - t0 > max_gap_s:
        return None
    w = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
    return v_src[i - 1] + w * (v_src[i] - v_src[i - 1])


def paired(motor: tuple[list[float], list[float]], orbis: tuple[list[float], list[float], list[float]],
           *, shift_s: float, max_gap_s: float) -> tuple[list[float], list[float], list[float], list[float]]:
    t_m, m = motor
    t_o, s, e = orbis
    out_t: list[float] = []
    out_m: list[float] = []
    out_s: list[float] = []
    out_e: list[float] = []
    for t, angle in zip(t_m, m):
        ts = t + shift_s
        sv = interpolate(t_o, s, ts, max_gap_s)
        ev = interpolate(t_o, e, ts, max_gap_s)
        if sv is None or ev is None:
            continue
        out_t.append(t)
        out_m.append(angle)
        out_s.append(sv)
        out_e.append(ev)
    return out_t, out_m, out_s, out_e


def fit(m: list[float], s: list[float], e: list[float]) -> dict[str, Any] | None:
    n = len(m)
    if n < 10:
        return None
    ms, ss, es = (math.fsum(v) / n for v in (m, s, e))
    dm = [v - ms for v in m]
    ds = [v - ss for v in s]
    de = [v - es for v in e]
    sss = math.fsum(a * a for a in ds)
    see = math.fsum(b * b for b in de)
    sse = math.fsum(a * b for a, b in zip(ds, de))
    ssm = math.fsum(a * c for a, c in zip(ds, dm))
    sem = math.fsum(b * c for b, c in zip(de, dm))
    det = sss * see - sse * sse
    corr = sse / math.sqrt(sss * see) if sss > 0 and see > 0 else 1.0
    if det <= 1e-12 * max(sss * see, 1e-12):
        return {"n": n, "collinearity": corr, "c1": None, "c2": None, "c0": None, "residual": None}
    c1 = (ssm * see - sem * sse) / det
    c2 = (sem * sss - ssm * sse) / det
    c0 = ms - c1 * ss - c2 * es
    resid = [mv - (c1 * sv + c2 * ev + c0) for mv, sv, ev in zip(m, s, e)]
    return {
        "n": n,
        "c1": c1,
        "c2": c2,
        "c0": c0,
        "collinearity": corr,
        "range_deg": {"motor": max(m) - min(m), "shoulder": max(s) - min(s), "elbow": max(e) - min(e)},
        "residual": resid,
    }


def hysteresis(times: list[float], motor: list[float], resid: list[float]) -> dict[str, Any]:
    pos: list[float] = []
    neg: list[float] = []
    for i in range(1, len(times) - 1):
        dt = times[i + 1] - times[i - 1]
        if dt <= 0:
            continue
        v = (motor[i + 1] - motor[i - 1]) / dt
        if v > MOVING_DPS:
            pos.append(resid[i])
        elif v < -MOVING_DPS:
            neg.append(resid[i])
    mean_pos = math.fsum(pos) / len(pos) if pos else None
    mean_neg = math.fsum(neg) / len(neg) if neg else None
    return {
        "n_positive": len(pos),
        "n_negative": len(neg),
        "mean_residual_positive_deg": mean_pos,
        "mean_residual_negative_deg": mean_neg,
        "hysteresis_deg": (mean_pos - mean_neg) if mean_pos is not None and mean_neg is not None else None,
        "spread_positive_deg": benchlib.std(pos),
        "spread_negative_deg": benchlib.std(neg),
    }


def verdict(result: dict[str, Any], tol: float) -> str:
    if result.get("c1") is None or abs(result.get("collinearity", 1.0)) > COLLINEAR_MAX:
        return "insufficient_excitation"
    a1, a2 = abs(result["c1"]), abs(result["c2"])
    if abs(a1 - 1.0) <= tol and abs(a2 - 1.0) <= tol:
        return "remote_drive"
    if a1 <= DIRECT_C1_MAX and abs(a2 - 1.0) <= tol:
        return "direct_drive"
    return "unclear"


def analyze(motor_path: Path, orbis_path: Path, *, shift_ms: float = 0.0, search_ms: float = 0.0,
            search_step_ms: float = 0.5, max_gap_ms: float = 5.0, tol: float = DEFAULT_TOL) -> dict[str, Any]:
    motor = load_motor(motor_path)
    orbis = load_orbis(orbis_path)
    shifts = [shift_ms]
    if search_ms > 0:
        k = int(math.floor(search_ms / search_step_ms))
        shifts = [shift_ms + i * search_step_ms for i in range(-k, k + 1)]
    best: tuple[float, float, dict[str, Any], list[float], list[float]] | None = None
    for sh in shifts:
        t, m, s, e = paired(motor, orbis, shift_s=sh / 1000.0, max_gap_s=max_gap_ms / 1000.0)
        res = fit(m, s, e)
        if res is None or res.get("residual") is None:
            continue
        rms = math.sqrt(math.fsum(r * r for r in res["residual"]) / len(res["residual"]))
        if best is None or rms < best[0]:
            best = (rms, sh, res, t, m)
    report: dict[str, Any] = {
        "motor_csv": str(motor_path),
        "orbis_csv": str(orbis_path),
        "motor_samples": len(motor[0]),
        "orbis_samples": len(orbis[0]),
        "tolerance": tol,
        "model": "motor_deg = c1 * shoulder_deg + c2 * elbow_deg + c0",
    }
    if best is None:
        t, m, s, e = paired(motor, orbis, shift_s=shift_ms / 1000.0, max_gap_s=max_gap_ms / 1000.0)
        res = fit(m, s, e) or {"n": len(m)}
        report.update({"paired_samples": res.get("n", 0), "collinearity": res.get("collinearity"),
                       "verdict": "insufficient_excitation" if res.get("n", 0) >= 10 else "no_overlap"})
        return report
    rms, sh, res, times, motor_paired = best
    resid = res.pop("residual")
    report.update({
        "paired_samples": res["n"],
        "shift_ms": sh,
        "shift_note": "Added to the motor timestamps. A best shift far from 0 means the clocks or the CAN pipeline are offset.",
        "c1_shoulder": res["c1"],
        "c2_elbow": res["c2"],
        "c0_deg": res["c0"],
        "collinearity": res["collinearity"],
        "range_deg": res["range_deg"],
        "residual_rms_deg": rms,
        "residual_p2p_deg": max(resid) - min(resid),
        "hysteresis": hysteresis(times, motor_paired, resid),
    })
    report["verdict"] = verdict({"c1": res["c1"], "c2": res["c2"], "collinearity": res["collinearity"]}, tol)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--motor", type=Path, required=True, help="raw.csv from acrobat-can-rtt")
    parser.add_argument("--orbis", type=Path, required=True, help="samples.csv from orbis_stream.py")
    parser.add_argument("--shift-ms", type=float, default=0.0, help="Added to motor timestamps")
    parser.add_argument("--search-ms", type=float, default=0.0, help="Also try shifts within ±this, keep the best fit")
    parser.add_argument("--search-step-ms", type=float, default=0.5)
    parser.add_argument("--max-gap-ms", type=float, default=5.0, help="Largest Orbis gap to interpolate across")
    parser.add_argument("--tol", type=float, default=DEFAULT_TOL, help="Allowed distance of |c| from 1")
    parser.add_argument("--out", type=Path, default=None, help="Write the report as JSON here")
    args = parser.parse_args(argv)
    report = analyze(args.motor, args.orbis, shift_ms=args.shift_ms, search_ms=args.search_ms,
                     search_step_ms=args.search_step_ms, max_gap_ms=args.max_gap_ms, tol=args.tol)
    if args.out is not None:
        benchlib.write_json(args.out, report)
    print(f"paired samples {report.get('paired_samples', 0)}  verdict {report['verdict']}")
    if report.get("c1_shoulder") is not None:
        hyst = report["hysteresis"]["hysteresis_deg"]
        print(f"  c1 (shoulder) {report['c1_shoulder']:+.4f}  c2 (elbow) {report['c2_elbow']:+.4f}  "
              f"c0 {report['c0_deg']:+.2f} deg  shift {report['shift_ms']:+.1f} ms")
        print(f"  residual rms {report['residual_rms_deg']:.3f} deg  p2p {report['residual_p2p_deg']:.3f} deg  "
              f"hysteresis {hyst if hyst is not None else float('nan'):.3f} deg")
    return 0 if report["verdict"] in ("remote_drive", "direct_drive") else 1


if __name__ == "__main__":
    raise SystemExit(main())
