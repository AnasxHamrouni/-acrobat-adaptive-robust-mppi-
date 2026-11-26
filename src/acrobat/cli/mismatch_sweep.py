"""Swing-up with a deliberately wrong model: sweep one robot deviation, N and E side by side.

The controllers keep the nominal model (``plant`` in the config); the simulated robot deviates
from it by one parameter at a time (``acrobat.cli.baselines_run.apply_mismatch``). Primary result:
reach rate and time to reach per level. Writes ``runs.json`` and ``summary.md`` under
``<data_root>/<date>/mismatch_<param>_<time>/`` with one subfolder of run traces per level.

Example: ``python -m acrobat.cli.mismatch_sweep --param torque_scale --levels 0.5 0.7 1.0``
"""

from __future__ import annotations

import argparse
import json
import math
import os
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from acrobat.cli.baselines_run import _repo_path, run_one
from acrobat.plant import REPO_ROOT

PARAMS = ("torque_scale", "delay_s", "friction_scale", "tip_g")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95 % Wilson interval for k successes out of n."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1.0 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, mid - half), min(1.0, mid + half))


def summarize(rows: list[dict[str, Any]], param: str) -> str:
    lines = [f"| {param} | Controller | Reached | 95 % CI | Time to reach, median [min–max] (s) | Caught | Arrival shoulder speed, median (rad/s) | MPPI effective samples | Command change rms (N·m/20 ms) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for level in sorted({r["level"] for r in rows}):
        for ctl in sorted({r["controller"] for r in rows}):
            rs = [r for r in rows if r["level"] == level and r["controller"] == ctl]
            if not rs:
                continue
            tr = [r["t_reach_s"] for r in rs if r["reached"]]
            lo, hi = wilson(len(tr), len(rs))
            arr = [r["arrival_qd_rad_s"][0] for r in rs if r["arrival_qd_rad_s"] is not None]
            tcol = f"{np.median(tr):.1f} [{min(tr):.1f}–{max(tr):.1f}]" if tr else "–"
            acol = f"{np.median(arr):.2f}" if arr else "–"
            ess = [r["ess_median"] for r in rs if r.get("ess_median") is not None]
            du = [r["du_rms_nm"] for r in rs if r.get("du_rms_nm") is not None]
            lines.append(f"| {level:g} | {ctl} | {len(tr)}/{len(rs)} | {lo:.2f}–{hi:.2f} | {tcol} | "
                         f"{sum(r['caught'] for r in rs)}/{len(rs)} | {acol} | "
                         f"{f'{np.median(ess):.1f}' if ess else '–'} | {f'{np.median(du):.2f}' if du else '–'} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", type=Path, default=REPO_ROOT / "configs" / "sim" / "baselines.yaml")
    ap.add_argument("--param", choices=PARAMS, required=True)
    ap.add_argument("--levels", type=float, nargs="+", required=True)
    ap.add_argument("--controllers", nargs="+", choices=("N", "R", "E"), default=["N", "E"])
    ap.add_argument("--lam", type=float, default=None, help="MPPI temperature override (N and R)")
    ap.add_argument("--robust-scales", type=float, nargs="+", default=None,
                    help="torque scales of R's model ensemble (default: config robust.torque_scales)")
    ap.add_argument("--seeds", type=int, default=None)
    ap.add_argument("--duration-s", type=float, default=None)
    ap.add_argument("--backend", choices=("mujoco", "planar"), default=None)
    ap.add_argument("--tip-g", type=float, default=0.0, help="robot version known to the controllers")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    cfg = yaml.safe_load(args.config.read_text())
    for key, val in (("seeds", args.seeds), ("duration_s", args.duration_s), ("backend", args.backend)):
        if val is not None:
            cfg[key] = val
    if args.lam is not None:
        cfg["mppi_overrides"] = {**cfg.get("mppi_overrides", {}), "lam": args.lam}
    if args.robust_scales:
        cfg["robust"] = {**cfg.get("robust", {}), "torque_scales": args.robust_scales}
    stamp = datetime.now()
    tag = "" if args.lam is None else f"_lam{args.lam:g}"
    out = args.out or _repo_path(cfg.get("data_root", "data/sim")) / stamp.strftime("%Y-%m-%d") / f"mismatch_{args.param}{tag}_{stamp:%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    variant = {"tip_g": args.tip_g}
    jobs = []
    for level in args.levels:
        sub = out / f"{args.param}_{level:g}"
        sub.mkdir(exist_ok=True)
        for c in args.controllers:
            for s in range(int(cfg.get("seeds", 10))):
                jobs.append({"cfg": cfg, "controller": c, "seed": s, "out": str(sub), "variant": variant,
                             "mismatch": {args.param: level}, "level": level})
    # MPPI runs take ~100x longer than E: start them first so the pool stays full.
    jobs.sort(key=lambda j: j["controller"] == "E")
    rows = []
    with Pool(min(args.jobs, len(jobs))) as pool:
        for job, r in zip(jobs, pool.imap(run_one, jobs)):
            r["level"] = job["level"]
            rows.append(r)
            print(f"{args.param} {job['level']:g} {r['controller']} seed {r['seed']:2d}: reached {r['reached']!s:5s} "
                  f"t {r['t_reach_s']}", flush=True)
    rows.sort(key=lambda r: (r["level"], r["controller"], r["seed"]))
    (out / "runs.json").write_text(json.dumps({"config": cfg, "param": args.param, "levels": args.levels,
                                               "variant": variant, "runs": rows}, indent=1))
    table = summarize(rows, args.param)
    (out / "summary.md").write_text(table + "\n")
    print(table)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
