import numpy as np, warnings
warnings.filterwarnings("ignore")
from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_xin import XinConfig, XinEnergySwingUp, absolute_from_upright, model_constants
# Xin & Yamasaki 2012, Table I
paper = AcrobatDynamics(m1=0.7223, m2=1.2963, l1=0.30, lc1=0.1184, lc2=0.2357, izz1=0.0082, izz2=0.0358, g=9.80,
                        tau_max=1e3, drive="remote", belt_ratio=1.0, rotor_inertia=0.0)
print("alpha/beta:", [round(v, 4) for v in model_constants(paper)], " paper eq. 31: 0.1350 0.1078 0.0917 4.6492 2.9943")
ctl = XinEnergySwingUp(paper, XinConfig(k_d=2.0, k_p=25.0, k_v=25.0, e_r=0.0, u_max=1e3))
print("their LQR gain F:", np.round(ctl.F, 3), " paper eq. 32: [-41.6217 -0.1626 -6.6040 -2.4783]")
x = np.zeros(4); dt = 0.001; switch = None; tmax_sw = 0.0; E = []; th1_min = 0.0
for k in range(int(20 / dt)):
    u = ctl.command(x)
    if ctl.balancing and switch is None:
        switch = k * dt
    if switch is None:
        tmax_sw = max(tmax_sw, abs(u))
    x = paper.step_rk4(x, u, dt)
    if k % 1000 == 999:
        th = absolute_from_upright(x)
        E.append(round(ctl.energy(x), 2))
th = absolute_from_upright(x)
print(f"switch to LQR at t = {switch} s   (paper Fig. 4: ~10.9 s)")
print(f"max |torque| during swing-up: {tmax_sw:.1f} N*m   (paper Fig. 4: within about +-10 N*m)")
print("energy every 1 s (J):", E, "  (paper: from -15.3 up to ~0 by ~10 s, then 0)")
print(f"final state: shoulder {np.degrees(th[0]):.2f} deg, link 2 {np.degrees(th[1]):.2f} deg from upright")
