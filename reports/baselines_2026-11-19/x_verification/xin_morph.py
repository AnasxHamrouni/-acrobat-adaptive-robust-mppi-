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
FRIC = dict(b1=OURS.b1, b2=OURS.b2, fc1=OURS.fc1, fc2=OURS.fc2, fs2=OURS.fs2, motor_damping=OURS.motor_damping,
            motor_coulomb=OURS.motor_coulomb, fsm=OURS.fsm, stribeck_vs=OURS.stribeck_vs, coulomb_eps=OURS.coulomb_eps)
LIMIT = dict(ts_speed=OURS.ts_speed, ts_torque=OURS.ts_torque, tau_max=OURS.tau_max)
LINK2 = dict(m2=OURS.m2, lc2=OURS.lc2, izz2=OURS.izz2, rotor_inertia=OURS.rotor_inertia)
LINK1 = dict(m1=OURS.m1, lc1=OURS.lc1, izz1=OURS.izz1, l1=OURS.l1)
CASES = [
    ("their robot (ideal, as in the paper)", PAPER, 0),
    ("+ our friction", replace(PAPER, **FRIC), 0),
    ("+ our torque limit (2.87 N*m, our speed curve)", replace(PAPER, **LIMIT), 0),
    ("+ our 4 ms delay", PAPER, 4),
    ("+ our link 2 (mass, CoM, inertia, rotor)", replace(PAPER, **LINK2), 0),
    ("+ our link 1", replace(PAPER, **LINK1), 0),
    ("our robot, ideal (no friction, no limit, no delay)", replace(OURS, b1=0, b2=0, fc1=0, fc2=0, fs2=0, motor_damping=0, motor_coulomb=0, fsm=0, ts_speed=(), ts_torque=(), tau_max=1e3), 0),
    ("our robot, full (friction + limit + delay)", OURS, 4),
]
def run(case):
    name, d, delay_ms = case
    ctl = XinEnergySwingUp(d, XinConfig(u_max=1e3))   # [X12] gain rules, Er = 3.3 % of the energy gap
    x = np.zeros(4); dt = 0.001; buf = deque([0.0] * delay_ms); reach = switch = None; peak = 0.0
    for k in range(int(60 / dt)):
        u = ctl.command(x)
        if ctl.balancing and switch is None: switch = k * dt
        buf.append(u); ua = buf.popleft()
        x = d.step_rk4(x, d.apply_input(ua, x[2:]), dt)
        th = absolute_from_upright(x)
        peak = max(peak, 180 - abs(np.degrees(th[0])))
        if reach is None and abs(th[0]) < np.radians(10) and abs(th[1]) < np.radians(30): reach = (k + 1) * dt
    th = absolute_from_upright(x)
    held = abs(th[0]) < np.radians(10)
    return name, reach, switch, held, peak, (ctl.k_d, ctl.k_p, ctl.e_r)
if __name__ == "__main__":
    with Pool(8) as pool:
        for name, reach, switch, held, peak, g in pool.map(run, CASES):
            print(f"{name:52s} reached {('%.1f s' % reach) if reach else 'never':>8s} | balance from {('%.1f s' % switch) if switch else '-':>7s} | upright at 60 s {str(held):5s} | highest shoulder {peak:5.0f} deg | kD {g[0]:.3f} kP {g[1]:.2f} Er {g[2]:.2f}")
