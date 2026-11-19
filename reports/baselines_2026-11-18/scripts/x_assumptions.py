import warnings, numpy as np
warnings.filterwarnings("ignore")
from dataclasses import replace
from multiprocessing import Pool
from acrobat.cli.baselines_run import plant_variant
from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_xin import XinConfig, XinEnergySwingUp, absolute_from_upright
from acrobat.plant import load_plant
from acrobat.sim_env import PlanarAcrobatEnv
def variant(name, tip):
    p = plant_variant(load_plant(), tip_g=tip); e = p.effects
    nofric = replace(e, damping_shoulder_nms_rad=0.0, damping_elbow_nms_rad=0.0, coulomb_elbow_nm=0.0, stribeck_elbow_nm=0.0,
                     damping_motor_nms_rad=0.0, coulomb_motor_nm=0.0, stribeck_motor_nm=0.0)
    if name == "ideal": return replace(p, effects=nofric, stall_torque_nm=0.0, tau_max_nm=100.0)
    if name == "torque limit only": return replace(p, effects=nofric)
    if name == "friction only": return replace(p, stall_torque_nm=0.0, tau_max_nm=100.0)
    return p
def run(job):
    name, tip = job
    p = variant(name, tip); d = AcrobatDynamics.from_plant(p)
    c = XinEnergySwingUp(d); env = PlanarAcrobatEnv(p, delay=(name != "ideal"), encoder_noise=False, seed=0)
    r = env.reset(np.array([0.05, 0.0]), np.zeros(2)); u = 0.0; peaks = []; peak = 0.0; first = None; umax = 0.0; bal = 0.0
    for k in range(int(60 / 0.002)):
        x = np.concatenate((r.q, r.qd))
        if k % 2 == 0: u = c.command(x)
        r = env.step(u); umax = max(umax, abs(u)); bal += 0.002 * c.balancing
        th = absolute_from_upright(np.concatenate((r.q, r.qd)))
        peak = max(peak, 180 - abs(np.degrees(th[0])))
        if first is None and abs(th[0]) < np.radians(10) and abs(th[1]) < np.radians(30): first = r.time
        if k % 5000 == 4999: peaks.append(round(peak)); peak = 0.0
    return name, tip, peaks, first, umax, bal, (c.e_r, c.k_d, c.k_p)
if __name__ == "__main__":
    jobs = [(n, t) for t in (0, 300) for n in ("ideal", "torque limit only", "friction only", "full model")]
    with Pool(8) as pool:
        for name, tip, peaks, first, umax, bal, g in pool.map(run, jobs):
            print(f"tip {tip:3d} g  {name:18s} shoulder peak (deg from hanging) per 10 s: {peaks}  first at top {first}  |u|max {umax:.2f}  balancing {bal:.1f} s")
