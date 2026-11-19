import json, warnings, numpy as np
warnings.filterwarnings("ignore")
from dataclasses import replace
from acrobat.identify.rig import load_run
from acrobat.dynamics import AcrobatDynamics
from acrobat.plant import load_plant
K = 0.0028
base = replace(AcrobatDynamics.from_plant(load_plant()), izz1=1e3)
V = np.array([12, 15, 18, 20, 22, 24, 25, 26, 27, 28, 29.0])
meas = {}
for run in ("ident_hold_103532", "ident_hold_103633"):
    meta, cmd, enc = load_run(f"data/rig_2026-11-19/{run}")
    tc = cmd["t_send_ns"] / 1e9; ok = enc["valid"] > 0.5
    te = enc["t_real_ns"][ok] / 1e9; th = enc["q1_rad"][ok] + enc["q2_rad"][ok]; o = np.argsort(te); te, th = te[o], th[o]
    iq = cmd["iq_cmd"]
    for s in np.flatnonzero((iq != 0) & (np.r_[0, iq[:-1]] == 0)):
        t0 = tc[s]; m = (te >= t0) & (te <= t0 + 0.95)
        tt = te[m] - t0; ww = np.abs(np.convolve(np.gradient(th[m], te[m]), np.ones(7) / 7, mode="same"))
        top = float(np.median(ww[(tt > 0.6) & (tt < 0.9)]))
        tv = np.array([tt[np.argmax(ww >= v)] if np.any(ww >= v) else np.nan for v in V])
        meas.setdefault(int(iq[s]), []).append((tv, top))
SPEEDS = [0.0, 6.5, 10.0, 14.0, 18.0, 21.0, 24.0, 27.0, 30.0, 33.0]
def table(p):
    c = [1024, 840, 790, float(p[0]), float(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5]), 0.0]
    return np.maximum(np.minimum.accumulate(np.maximum(c, 0.0)), 0.0)   # non-increasing
def sim(d, iq, T=0.95, dt=0.001):
    x = np.zeros(4); w = np.empty(int(T / dt))
    for i in range(len(w)):
        u = K * iq if i * dt >= 0.004 else 0.0
        x = d.step_rk4(x, d.apply_input(u, x[2:]), dt); w[i] = abs(x[2] + x[3])
    t = np.arange(1, len(w) + 1) * dt
    return np.array([t[np.argmax(w >= v)] if np.any(w >= v) else 1.5 for v in V]), float(np.median(w[(t > 0.6) & (t < 0.9)]))
def cost(p, verbose=False):
    d = replace(base, ts_speed=tuple(SPEEDS), ts_torque=tuple(K * table(p)))
    err = []
    rows = []
    for lv in (450, 600, 800, 1000):   # symmetric model: compare to both directions
        tv_s, top_s = sim(d, lv)
        for tv_m, top_m in meas[lv] + meas[-lv]:
            ok = ~np.isnan(tv_m)
            err += list((tv_s[ok] - tv_m[ok]) / 0.02)       # 20 ms scale
            err.append((top_s - top_m) / 0.5)                # 0.5 rad/s scale
        rows.append((lv, tv_s, top_s))
    if verbose:
        for lv, tv_s, top_s in rows:
            mm = np.nanmean([m[0] for m in meas[lv] + meas[-lv]], axis=0); tm = np.mean([m[1] for m in meas[lv] + meas[-lv]])
            print(f"  {lv:5d}: t to {V[0]:.0f}/{V[3]:.0f}/{V[5]:.0f}/{V[8]:.0f}/{V[10]:.0f} rad/s  meas {mm[0]:.3f}/{mm[3]:.3f}/{mm[5]:.3f}/{mm[8]:.3f}/{mm[10]:.3f}  model {tv_s[0]:.3f}/{tv_s[3]:.3f}/{tv_s[5]:.3f}/{tv_s[8]:.3f}/{tv_s[10]:.3f} | top meas {tm:.2f} model {top_s:.2f}")
    return float(np.mean(np.square(err)))
p0 = np.array([725, 580, 400, 250, 140, 100.0])
print("start cost", round(cost(p0), 3)); cost(p0, True)
best = (cost(p0), p0)
rng = np.random.default_rng(0)
# simple coordinate search (robust, no scipy)
p = p0.copy(); step = np.array([60, 60, 60, 40, 25, 15.0])
for it in range(6):
    for j in range(len(p)):
        for sgn in (1, -1):
            q = p.copy(); q[j] += sgn * step[j]
            c = cost(q)
            if c < best[0]:
                best = (c, q); p = q
    step *= 0.6
    print(f"iter {it}: cost {best[0]:.3f}  counts {np.round(table(best[1])).astype(int).tolist()}", flush=True)
print("final"); cost(best[1], True)
json.dump({"speed_rad_s": SPEEDS, "current_counts": [int(round(v)) for v in table(best[1])], "cost": best[0]}, open(__file__.replace("fit_table.py", "fit_table_out.json"), "w"))
