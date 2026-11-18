"""MuJoCo swing-up for robot variants: MPPI alone, or MPPI + LQR catch near the top.

Usage: mj_runs.py OUTDIR < cases.jsonl   (case: name, tip_g, elbow_frac, controller, seed, duration)
"""
import json, os, sys, warnings
os.environ.setdefault("OMP_NUM_THREADS", "1")
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import yaml
from acrobat.dynamics import AcrobatDynamics
from acrobat.mppi import MPPI, MPPIConfig
from acrobat.mppi_cost import make_cost, wrap_pi
from acrobat.plant import load_plant, REPO_ROOT
from acrobat.sim_env import AcrobatEnv
warnings.filterwarnings("ignore")
OUT = Path(sys.argv[1])
CFG = yaml.safe_load((REPO_ROOT / "configs/sim/mppi_nominal.yaml").read_text())
TIP_R = 0.18

def variant(tip_kg, elbow_frac):
    p = load_plant()
    if tip_kg > 0:
        l2 = p.link2; m = l2.mass_scale_kg; lc = l2.com_m[0]; mn = m + tip_kg; lcn = (m * lc + tip_kg * TIP_R) / mn
        # point mass on the link's x axis: the parallel-axis shift adds to iyy and izz, not ixx
        add = m * (lc - lcn) ** 2 + tip_kg * (TIP_R - lcn) ** 2
        I = l2.inertia_used
        p = replace(p, link2=replace(l2, mass_scale_kg=mn, com_m=(lcn, l2.com_m[1], l2.com_m[2]), inertia_used=replace(I, izz=I.izz + add, iyy=I.iyy + add)))
    e = p.effects
    return replace(p, effects=replace(e, coulomb_elbow_nm=e.coulomb_elbow_nm * elbow_frac, stribeck_elbow_nm=e.stribeck_elbow_nm * elbow_frac))

def lqr_gain(dyn, R=30.0, dt=0.004):
    d0 = replace(dyn, b1=0, b2=0, fc1=0, fc2=0, motor_damping=0, motor_coulomb=0, fs2=0, fsm=0, stall_torque=0.0)
    xs = np.array([np.pi, 0, 0, 0.0]); f = lambda x, u: np.r_[x[2:], d0.accelerations(x[:2], x[2:], u)]
    A = np.zeros((4, 4))
    for j in range(4):
        d = np.zeros(4); d[j] = 1e-5; A[:, j] = (f(xs + d, 0) - f(xs - d, 0)) / 2e-5
    B = (f(xs, 1e-5) - f(xs, -1e-5)) / 2e-5
    Ad = np.eye(4) + dt * A; Bd = (dt * B).reshape(4, 1); Q = np.diag([10, 10, 1, 1.0]); P = Q.copy()
    for _ in range(20000):
        K = np.linalg.solve(R + Bd.T @ P @ Bd, Bd.T @ P @ Ad); P = Q + Ad.T @ P @ (Ad - Bd @ K)
    return K[0]

def run(case):
    plant = variant(case["tip_g"] / 1000.0, case["elbow_frac"])
    if case.get("frictionless"):
        e = plant.effects
        plant = replace(plant, effects=replace(e, damping_shoulder_nms_rad=0.0, damping_elbow_nms_rad=0.0, coulomb_elbow_nm=0.0, stribeck_elbow_nm=0.0,
                        damping_motor_nms_rad=0.0, coulomb_motor_nm=0.0, stribeck_motor_nm=0.0))
    dyn = AcrobatDynamics.from_plant(plant)
    m = dict(CFG["mppi"])
    mcfg = MPPIConfig.from_mapping(m, sim_dt=plant.effects.timestep_s, tau_max=plant.tau_max_nm)
    cost = make_cost("swingup", dyn, CFG["costs"], stage_scale=1.0 / mcfg.substeps)
    seed = case.get("seed", 0)
    ctl = MPPI(dyn, mcfg, cost, seed=seed)
    xml = OUT / f"{case['name']}.xml"
    env = AcrobatEnv(plant, delay=True, encoder_noise=False, seed=seed, xml_path=xml)
    res = env.reset(np.zeros(2), np.zeros(2))
    use_lqr = case["controller"] == "mppi+lqr"
    K = lqr_gain(dyn, R=case.get('R', 30.0)) if use_lqr else None
    entry = np.radians(case.get('entry_deg', 4.0)); qd1_max = case.get('entry_qd1', 1.0)
    c = dyn.motor_shaft_vector
    dur = case.get("duration", 15.0); steps = int(round(dur / plant.effects.timestep_s))
    Q, QD, U, MODE = [], [], [], []
    k = 0; mode = 0; u = 0.0
    while k < steps:
        x = np.concatenate((res.q, res.qd))
        e = np.r_[wrap_pi(x[0] - np.pi), wrap_pi(x[1]), x[2:]]
        if use_lqr:
            if mode == 0 and abs(e[0]) < entry and abs(e[1]) < np.radians(25) and abs(e[2]) < qd1_max and abs(e[3]) < 6.0:
                mode = 1
            elif mode == 1 and (abs(e[0]) > np.radians(15) or abs(e[1]) > np.radians(150)):
                mode = 0; ctl.reset()
        if mode == 1:
            for _ in range(2):  # LQR at 250 Hz
                x = np.concatenate((res.q, res.qd)); e = np.r_[wrap_pi(x[0] - np.pi), wrap_pi(x[1]), x[2:]]
                w = float(x[2:] @ c)
                u = float(-K @ e) + dyn.motor_damping * w + dyn.motor_coulomb * np.tanh(w / dyn.coulomb_eps) + float(dyn.stribeck(w, dyn.fsm))
                for _ in range(2):
                    res = env.step(u); k += 1
                    Q.append(res.q); QD.append(res.qd); U.append(res.u_applied); MODE.append(1)
        else:
            u = ctl.command(x, env.delay.committed())
            for _ in range(mcfg.substeps):
                if k >= steps: break
                res = env.step(u); k += 1
                Q.append(res.q); QD.append(res.qd); U.append(res.u_applied); MODE.append(0)
    q = np.array(Q); qd = np.array(QD); t = np.arange(1, len(q) + 1) * plant.effects.timestep_s
    e1 = np.abs(wrap_pi(q[:, 0] - np.pi)); e2 = np.abs(wrap_pi(q[:, 1]))
    up = (e1 < np.radians(10)) & (e2 < np.radians(30))
    first = float(t[np.argmax(up)]) if up.any() else None
    sh_up = e1 < np.radians(10)
    sh_last5 = float(sh_up[t > dur - 5].mean())
    # longest continuous upright stretch
    best = cur = 0
    for v in up:
        cur = cur + 1 if v else 0; best = max(best, cur)
    np.savez_compressed(OUT / f"{case['name']}.npz", t=t, q=q, qd=qd, u=np.array(U), mode=np.array(MODE))
    out = dict(case=case, t_first_up=first, longest_up_s=best * plant.effects.timestep_s,
               up_frac_last5=float(up[t > dur - 5].mean()), shoulder_up_last5=sh_last5, still_up_at_end=bool(up[-1]),
               wm_max=float(np.abs(qd @ c).max()), u_max=float(np.abs(U).max()))
    (OUT / f"{case['name']}.json").write_text(json.dumps(out, indent=1))
    return out

if __name__ == "__main__":
    cases = [json.loads(l) for l in sys.stdin if l.strip()]
    OUT.mkdir(parents=True, exist_ok=True)
    with Pool(int(os.environ.get("NPROC", "9"))) as pool:
        for r in pool.imap_unordered(run, cases):
            print(r["case"]["name"], f"first_up {r['t_first_up']}  longest_up {r['longest_up_s']:.2f}s  up_last5 {r['up_frac_last5']:.2f} shoulder_up_last5 {r['shoulder_up_last5']:.2f}  end_up {r['still_up_at_end']}  wm_max {r['wm_max']:.1f}", flush=True)
