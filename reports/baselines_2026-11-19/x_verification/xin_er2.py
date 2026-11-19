import numpy as np, warnings
warnings.filterwarnings("ignore")
from collections import deque
from dataclasses import replace
from multiprocessing import Pool
from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_xin import XinConfig, XinEnergySwingUp, absolute_from_upright
from acrobat.plant import load_plant
OURS = AcrobatDynamics.from_plant(load_plant())
PAPER = AcrobatDynamics(m1=0.7223, m2=1.2963, l1=0.30, lc1=0.1184, lc2=0.2357, izz1=0.0082, izz2=0.0358, g=9.80,
                        tau_max=1e3, drive="remote", belt_ratio=1.0, rotor_inertia=0.0)
LIMIT = dict(ts_speed=OURS.ts_speed, ts_torque=OURS.ts_torque, tau_max=OURS.tau_max)
LINK2 = dict(m2=OURS.m2, lc2=OURS.lc2, izz2=OURS.izz2, rotor_inertia=OURS.rotor_inertia)
FRIC = dict(b1=OURS.b1, b2=OURS.b2, fc2=OURS.fc2, fs2=OURS.fs2, motor_damping=OURS.motor_damping, motor_coulomb=OURS.motor_coulomb, fsm=OURS.fsm, stribeck_vs=OURS.stribeck_vs)
def run(case):
    name, d, delay_ms, er = case
    ctl = XinEnergySwingUp(d, XinConfig(e_r=er, u_max=1e3))
    x = np.zeros(4); dt = 0.001; buf = deque([0.0] * delay_ms); reach = None; peak = 0.0; held = None
    for k in range(int(40 / dt)):
        u = ctl.command(x); buf.append(u); x = d.step_rk4(x, d.apply_input(buf.popleft(), x[2:]), dt)
        th = absolute_from_upright(x); peak = max(peak, 180 - abs(np.degrees(th[0])))
        if reach is None and abs(th[0]) < np.radians(10) and abs(th[1]) < np.radians(30): reach = (k + 1) * dt
    th = absolute_from_upright(x)
    return name, er, reach, peak, abs(th[0]) < np.radians(10)
if __name__ == "__main__":
    cases = [(n, d, 0, er) for n, d in (("their robot + our torque limit", replace(PAPER, **LIMIT)), ("their robot + our link 2", replace(PAPER, **LINK2)))
             for er in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)]
    with Pool(8) as pool:
        for name, er, reach, peak, held in pool.map(run, cases):
            print(f"{name:28s} Er {er:3.1f} J: reached {('%.1f s' % reach) if reach else 'never':>8s}, highest shoulder {peak:.0f} deg, upright at 40 s {held}")
