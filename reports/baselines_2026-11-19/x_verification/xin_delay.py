import numpy as np, warnings
warnings.filterwarnings("ignore")
from collections import deque
from multiprocessing import Pool
from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_xin import XinConfig, XinEnergySwingUp, absolute_from_upright
PAPER = AcrobatDynamics(m1=0.7223, m2=1.2963, l1=0.30, lc1=0.1184, lc2=0.2357, izz1=0.0082, izz2=0.0358, g=9.80,
                        tau_max=1e3, drive="remote", belt_ratio=1.0, rotor_inertia=0.0)
def run(case):
    delay_ms, T_filter, er = case
    ctl = XinEnergySwingUp(PAPER, XinConfig(k_d=2.0, k_p=25.0, k_v=25.0, e_r=er, u_max=1e3))
    x = np.zeros(4); dt = 0.001; buf = deque([0.0] * delay_ms); reach = None; peak = 0.0
    qprev = x[:2].copy(); vfilt = np.zeros(2)
    for k in range(int(40 / dt)):
        if T_filter > 0:   # their velocity estimate: F(s) = s / (T s + 1) on the measured angles
            raw = (x[:2] - qprev) / dt; qprev = x[:2].copy()
            vfilt += (dt / (T_filter + dt)) * (raw - vfilt)
            meas = np.concatenate((x[:2], vfilt))
        else:
            meas = x
        u = ctl.command(meas)
        buf.append(u); x = PAPER.step_rk4(x, buf.popleft(), dt)
        th = absolute_from_upright(x); peak = max(peak, 180 - abs(np.degrees(th[0])))
        if reach is None and abs(th[0]) < np.radians(10) and abs(th[1]) < np.radians(30): reach = (k + 1) * dt
    return case, reach, peak
if __name__ == "__main__":
    cases = [(d, 0.0, 0.0) for d in (0, 1, 2, 4)] + [(0, 0.03, 0.0), (0, 0.03, 0.5), (1, 0.03, 0.5), (4, 0.03, 0.5)]
    with Pool(8) as pool:
        for (d, T, er), reach, peak in pool.map(run, cases):
            print(f"delay {d} ms, velocity filter T {T*1000:.0f} ms, Er {er}: reached {('%.1f s' % reach) if reach else 'never':>8s}, highest shoulder {peak:.0f} deg")
