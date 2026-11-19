import json, sys, warnings
import numpy as np
from acrobat.identify.rig import load_run, free_swing_mask
from acrobat.identify.regressor import prepare_log, regressor_rows, ALL_PARAMS, DEFAULT_PARAMS
warnings.filterwarnings("ignore")
EPS = 0.05; VS = 1.6; P4 = 3.5863

def data(d, dt=1/500, trim=1.0, free=True):
    _, cmd, enc = load_run(d); ok = enc["valid"] > 0.5
    te = enc["t_real_ns"][ok]/1e9; A = enc["q1_rad"][ok]; B = enc["q2_rad"][ok]; o = np.argsort(te); te, A, B = te[o], A[o], B[o]
    tc = cmd["t_reply_ns"]/1e9; uc = cmd["current_raw"]; g = np.arange(max(te[0], tc[0]), min(te[-1], tc[-1]), dt)
    u = uc[np.clip(np.searchsorted(tc, g, side="right")-1, 0, len(tc)-1)].astype(float)
    qg = np.column_stack([np.interp(g, te, A), np.interp(g, te, B)])
    P = prepare_log(g, qg, u, cutoff_hz=6.0, trim_s=trim); k = int(round(trim/dt))
    if free and np.all(cmd["iq_cmd"] == 0):
        keep = free_swing_mask(g, qg[:, 0])[k:len(g)-k]; P = tuple(x[keep] for x in P)
    return P

TRAIN = ["data/2026-11-14/ident_profile_173733", "data/2026-11-14/ident_profile_174315",
         "data/2026-11-18/ident_profile_092947", "data/2026-11-18/ident_profile_093306"]
parts = [data(d) for d in TRAIN]
q, qd, qdd, u = (np.concatenate([p[i] for p in parts]) for i in range(4))
full = regressor_rows(q, qd, qdd, u, eps=EPS)
base = [n for n in list(DEFAULT_PARAMS) + ["bm", "fcm"] if n != "p4"]
vm = qd[:, 0] + qd[:, 1]
s_m = np.exp(-(vm/VS)**2) * np.tanh(vm/EPS); s_2 = np.exp(-(qd[:, 1]/VS)**2) * np.tanh(qd[:, 1]/EPS)
ci = [ALL_PARAMS.index(n) for n in base]
A1 = np.column_stack([full[:, 0, ci], s_m, np.zeros_like(s_2)]); A2 = np.column_stack([full[:, 1, ci], s_m, s_2])
names = base + ["fsm", "fs2"]
y1 = -full[:, 0, ALL_PARAMS.index("p4")] * P4; y2 = -full[:, 1, ALL_PARAMS.index("p4")] * P4

def fit(fixed=None):
    """fixed: dict name -> value moved to the right-hand side."""
    fixed = fixed or {}
    free = [i for i, n in enumerate(names) if n not in fixed]
    Y1 = y1 - sum(A1[:, names.index(n)] * v for n, v in fixed.items())
    Y2 = y2 - sum(A2[:, names.index(n)] * v for n, v in fixed.items())
    B1, B2 = A1[:, free], A2[:, free]; w = [1.0, 1.0]
    for _ in range(2):
        th, *_ = np.linalg.lstsq(np.vstack([w[0]*B1, w[1]*B2]), np.concatenate([w[0]*Y1, w[1]*Y2]), rcond=None)
        r1 = B1 @ th - Y1; r2 = B2 @ th - Y2; w = [1/np.sqrt((r1**2).mean()), 1/np.sqrt((r2**2).mean())]
    Aw = np.vstack([w[0]*B1, w[1]*B2]); r = np.concatenate([w[0]*r1, w[1]*r2])
    cov = (r @ r) / (len(r) - len(free)) * np.linalg.inv(Aw.T @ Aw)
    v = {names[i]: float(t) for i, t in zip(free, th)}; v.update(fixed); v["p4"] = P4
    return v, float(np.sqrt((r1**2).mean())), float(np.sqrt((r2**2).mean())), cov, [names[i] for i in free]

def acc(v, q, qd, u):
    c2, s2 = np.cos(q[1]), np.sin(q[1]); s1, s12 = np.sin(q[0]), np.sin(q[0]+q[1])
    M = np.array([[v["p1"]+v["p2"]+2*v["p3"]*c2, v["p2"]+v["p3"]*c2], [v["p2"]+v["p3"]*c2, v["p2"]]])
    w_ = qd[0]+qd[1]
    tm = v["bm"]*w_ + (v["fcm"] + v["fsm"]*np.exp(-(w_/VS)**2))*np.tanh(w_/EPS)
    f2 = v["b2"]*qd[1] + (v["fc2"] + v["fs2"]*np.exp(-(qd[1]/VS)**2))*np.tanh(qd[1]/EPS)
    h1 = -v["p3"]*s2*(2*qd[0]*qd[1]+qd[1]**2)+P4*s1+v["p5"]*s12+v["b1"]*qd[0]+v["fc1"]*np.tanh(qd[0]/EPS)+tm
    h2 = v["p3"]*s2*qd[0]**2+v["p5"]*s12+f2+tm
    return np.linalg.solve(M, np.array([v["k"]*u-h1, v["k"]*u-h2]))

def sim(v, x0, us, dt, sub=20):
    x = x0.copy(); out = []
    for uu in us:
        for _ in range(sub):
            h = dt/sub; a = acc(v, x[:2], x[2:], uu); x[2:] += h*a; x[:2] += h*x[2:]
        out.append(x[:2].copy())
    return np.array(out)

HELD = {}
for d in ("data/2026-11-18/ident_profile_093121", "data/2026-11-14/ident_profile_180323"):
    (hq, hqd, _, _) = data(d, dt=0.01, free=False)[:4]
    _, cmd, _ = load_run(d)
    HELD[d.split("/")[-1]] = None
def held(v):
    out = {}
    for d in ("data/2026-11-18/ident_profile_093121", "data/2026-11-14/ident_profile_180323"):
        _, cmd, enc = load_run(d); ok = enc["valid"] > 0.5
        te = enc["t_real_ns"][ok]/1e9; A = enc["q1_rad"][ok]; B = enc["q2_rad"][ok]; o = np.argsort(te); te, A, B = te[o], A[o], B[o]
        tc = cmd["t_reply_ns"]/1e9; uc = cmd["current_raw"]; g = np.arange(max(te[0], tc[0]), min(te[-1], tc[-1]), 0.01)
        uu = uc[np.clip(np.searchsorted(tc, g, side="right")-1, 0, len(tc)-1)].astype(float)
        qg = np.column_stack([np.interp(g, te, A), np.interp(g, te, B)])
        hq, hqd, _, _ = prepare_log(g, qg, uu, cutoff_hz=6.0, trim_s=1.0); hu = uu[100:len(g)-100]
        res = []
        for H in (20, 80):
            e2 = []
            for st in range(300, len(hu)-H, 40):
                dd = sim(v, np.r_[hq[st], hqd[st]], hu[st:st+H], 0.01)[-1] - hq[st+H]
                e2.append(np.degrees(abs(np.arctan2(np.sin(dd[0]+dd[1]), np.cos(dd[0]+dd[1])))))
            res.append(round(float(np.median(e2)), 1))
        out[d.split("/")[-1]] = res
    return out


out = {}
for name, fixed in (("k_scale_fc1_0", {"k": 0.0028, "fc1": 0.0}),):
    v, s1, s2_, cov, fr = fit(fixed)
    h = held(v)
    sd = np.sqrt(np.diag(cov))
    rel = {n: float(sd[i] / abs(v[n])) for i, n in enumerate(fr) if abs(v[n]) > 0}
    print(f"{name}: rms eq1 {s1:.4f} eq2 {s2_:.4f} held-out {h}")
    print("   " + "  ".join(f"{n} {v[n]:.5g}" for n in ("k", "p1", "p2", "p3", "p5", "b1", "fc1", "b2", "fc2", "fs2", "bm", "fcm", "fsm")))
    out[name] = {"values": {n: float(x) for n, x in v.items() if x is not None}, "rms_eq1": s1, "rms_eq2": s2_, "held_out_link2_deg_0.2_0.8s": h, "rel_std_formula": rel}
import json; json.dump(out, open("/private/tmp/claude-501/-Users-anashamrouni-Documents-InnopolisUniversity-Bachelor-Thesis--acrobat-adaptive-robust-mppi-/e198ca0c-a184-498b-9022-11c440bf6ad2/scratchpad/kfit_out.json", "w"), indent=1)
