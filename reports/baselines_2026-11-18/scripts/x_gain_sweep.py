import itertools, json, sys, warnings, numpy as np
warnings.filterwarnings("ignore")
from multiprocessing import Pool
from acrobat.cli.baselines_run import plant_variant
from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_xin import XinConfig, XinEnergySwingUp, absolute_from_upright
from acrobat.plant import load_plant
from acrobat.sim_env import PlanarAcrobatEnv
def run(job):
    tip, cfgd, seed = job
    p = plant_variant(load_plant(), tip_g=tip); d = AcrobatDynamics.from_plant(p)
    c = XinEnergySwingUp(d, XinConfig(**cfgd)); env = PlanarAcrobatEnv(p, delay=True, encoder_noise=False, seed=seed)
    rng = np.random.default_rng(seed); r = env.reset(rng.uniform(-1, 1, 2) * np.radians(5), np.zeros(2)); u = 0.0
    peak = 0.0; first = None; up = []
    for k in range(int(30 / 0.002)):
        x = np.concatenate((r.q, r.qd))
        if k % 2 == 0: u = c.command(x)
        r = env.step(u)
        th = absolute_from_upright(np.concatenate((r.q, r.qd))); peak = max(peak, 180 - abs(np.degrees(th[0])))
        at = abs(th[0]) < np.radians(10) and abs(th[1] - 0) < np.radians(30); up.append(at)
        if first is None and at: first = r.time
    up = np.array(up); best = cur = 0
    for v in up:
        cur = cur + 1 if v else 0; best = max(best, cur)
    return dict(tip=tip, cfg=cfgd, seed=seed, peak=round(peak), first=first, longest=round(best * 0.002, 2), end=bool(up[-1]))
if __name__ == "__main__":
    tip = int(sys.argv[1])
    grid = [dict(er_fraction=er, kp_margin=kp, kv_over_kp=kv, kd_margin=kd) for er, kp, kv, kd in
            itertools.product((0.4, 0.8, 1.5), (1.5, 2.9), (0.01, 0.03, 0.1), (1.02, 1.1, 1.21))]
    jobs = [(tip, g, s) for g in grid for s in (0, 1)]
    with Pool(10) as pool:
        res = pool.map(run, jobs)
    agg = {}
    for r in res: agg.setdefault(json.dumps(r["cfg"]), []).append(r)
    rows = sorted(agg.items(), key=lambda kv: (-sum(r["first"] is not None for r in kv[1]), -np.mean([r["longest"] for r in kv[1]]), -np.mean([r["peak"] for r in kv[1]])))
    for k, rs in rows[:10]:
        print(f"reached {sum(r['first'] is not None for r in rs)}/2 first {[r['first'] and round(r['first'],1) for r in rs]} longest {[r['longest'] for r in rs]} end {[r['end'] for r in rs]} peak {[r['peak'] for r in rs]}  {k}")
