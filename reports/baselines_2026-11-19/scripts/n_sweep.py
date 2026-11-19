"""N (MPPI) tuning sweep: overrides of the mppi and swingup-cost blocks; today's robot and +300 g."""
import itertools, json, os, sys, warnings
os.environ.setdefault("OMP_NUM_THREADS", "1"); warnings.filterwarnings("ignore")
from multiprocessing import Pool
from pathlib import Path
import yaml
from acrobat.cli.baselines_run import run_one
from acrobat.plant import REPO_ROOT
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
BASE = yaml.safe_load((REPO_ROOT / "configs/sim/baselines.yaml").read_text())
MBASE = yaml.safe_load((REPO_ROOT / "configs/sim/mppi_nominal.yaml").read_text())
MPPI_KEYS = {"lam", "sigma", "sigma_hold", "hold_band"}
def job(args):
    i, combo, tip, seed = args
    m = json.loads(json.dumps(MBASE))
    for k, v in combo.items():
        (m["mppi"] if k in MPPI_KEYS else m["costs"]["swingup"])[k] = v
    mp = OUT / f"mppi_{i}.yaml"
    if not mp.exists():
        mp.write_text(yaml.safe_dump(m))
    cfg = dict(BASE); cfg["mppi_config"] = str(mp); cfg["backend"] = os.environ.get("BACKEND", "planar"); cfg["duration_s"] = float(os.environ.get("DUR", "15"))
    d = OUT / f"c{i}_t{tip}_s{seed}"; d.mkdir(exist_ok=True)
    r = run_one({"cfg": cfg, "controller": "N", "seed": seed, "out": str(d), "variant": {"tip_g": tip}})
    for f in d.glob("*.npz"): f.unlink()
    return i, tip, r
if __name__ == "__main__":
    grid = json.loads(sys.argv[2]); seeds = range(int(sys.argv[3]))
    keys = list(grid); combos = [dict(zip(keys, v)) for v in itertools.product(*grid.values())]
    jobs = [(i, c, tip, s) for i, c in enumerate(combos) for tip in (0, 300) for s in seeds]
    agg = {}
    with Pool(10) as pool:
        for i, tip, r in pool.imap_unordered(job, jobs):
            agg.setdefault(i, {}).setdefault(tip, []).append(r)
    rows = []
    for i, d in agg.items():
        t0, t3 = d.get(0, []), d.get(300, [])
        tr = sorted(r["t_reach_s"] for r in t0 if r["reached"])
        rows.append({"cfg": combos[i], "reach_today": sum(r["reached"] for r in t0), "t_reach_today": tr,
                     "hold_300g_end": sum(r["at_top_at_end"] for r in t3), "hold_300g": sorted(round(r["longest_at_top_s"], 1) for r in t3),
                     "t_reach_300g": sorted(round(r["t_reach_s"], 1) for r in t3 if r["reached"])})
    rows.sort(key=lambda r: (r["reach_today"], r["hold_300g_end"], -(r["t_reach_today"][len(r["t_reach_today"]) // 2] if r["t_reach_today"] else 99)), reverse=True)
    json.dump(rows, open(OUT / "results.json", "w"), indent=1)
    n = len(seeds)
    for r in rows[:10]:
        print(f"today reach {r['reach_today']}/{n} t {[round(x,1) for x in r['t_reach_today']]} | 300 g held-to-end {r['hold_300g_end']}/{n} longest {r['hold_300g']} | {r['cfg']}", flush=True)
