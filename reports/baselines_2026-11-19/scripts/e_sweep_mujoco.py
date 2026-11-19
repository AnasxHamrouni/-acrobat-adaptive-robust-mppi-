import itertools, json, os, sys, warnings
os.environ.setdefault("OMP_NUM_THREADS", "1"); warnings.filterwarnings("ignore")
from multiprocessing import Pool
from pathlib import Path
import yaml
from acrobat.cli.baselines_run import run_one
from acrobat.plant import REPO_ROOT
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
BASE = yaml.safe_load((REPO_ROOT / "configs/sim/baselines.yaml").read_text())
def job(args):
    i, energy, tip, seed = args
    cfg = dict(BASE); cfg["energy"] = energy; cfg["backend"] = os.environ.get("BACKEND", "planar"); cfg["duration_s"] = 20.0
    d = OUT / f"c{i}_t{tip}_s{seed}"; d.mkdir(exist_ok=True)
    r = run_one({"cfg": cfg, "controller": "E", "seed": seed, "out": str(d), "variant": {"tip_g": tip}})
    for f in d.glob("*.npz"): f.unlink()
    return i, tip, r
if __name__ == "__main__":
    grid = json.loads(sys.argv[2])
    keys = list(grid); combos = [dict(zip(keys, v)) for v in itertools.product(*grid.values())]
    seeds = range(int(sys.argv[3]) if len(sys.argv) > 3 else 3)
    jobs = [(i, c, tip, s) for i, c in enumerate(combos) for tip in (0, 300) for s in seeds]
    agg = {}
    with Pool(10) as pool:
        for i, tip, r in pool.imap_unordered(job, jobs):
            agg.setdefault(i, {}).setdefault(tip, []).append(r)
    rows = []
    for i, d in agg.items():
        t0 = d.get(0, []); t3 = d.get(300, [])
        reach0 = sum(r["reached"] for r in t0); reach3 = sum(r["reached"] for r in t3)
        treach0 = sorted(r["t_reach_s"] for r in t0 if r["reached"])
        hold3 = sorted(r["longest_at_top_s"] for r in t3)
        rows.append((reach0, sum(h > 10 for h in hold3), reach3, -(treach0[len(treach0)//2] if treach0 else 99), combos[i], treach0, hold3))
    rows.sort(key=lambda r: (r[0], r[1], r[2], r[3]), reverse=True)
    json.dump([{"cfg": r[4], "reach_today": r[0], "holds_300g_gt10s": r[1], "reach_300g": r[2], "t_reach_today": r[5], "hold_300g": r[6]} for r in rows], open(OUT / "results.json", "w"), indent=1)
    n = len(seeds)
    for r in rows[:12]:
        print(f"today reach {r[0]}/{n} t {[round(x,1) for x in r[5]]} | 300 g reach {r[2]}/{n} held>10s {r[1]}/{n} longest {[round(x,1) for x in r[6]]} | {r[4]}")
