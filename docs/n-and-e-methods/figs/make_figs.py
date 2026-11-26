"""Figures for the N and E methods note. Run from the repo root:
python docs/n-and-e-methods/figs/make_figs.py data/sim/2026-11-26/mismatch_torque_scale_105426/torque_scale_1
(the nominal-model runs of the 26 Nov mismatch study: E_seed00.npz, N_seed00.npz)."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_control import EnergySwingUp
from acrobat.mppi import MPPI, MPPIConfig
from acrobat.mppi_cost import make_cost, wrap_pi
from acrobat.plant import load_plant

runs, out = Path(sys.argv[1]), Path(__file__).resolve().parent
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE, GRAY, INK = "#2a78d6", "#eb6834", "#9a9890", "#222222"
dyn = AcrobatDynamics.from_plant(load_plant())

# --- E: one run, the law's internal signals ---
d = np.load(runs / "E_seed00.npz"); t, q, qd, u, mode = d["t"], d["q"], d["qd"], d["u"], d["mode"]
x = np.column_stack((q, qd)); ctl = EnergySwingUp(dyn)
ref = np.array([ctl.reference(s) for s in x]); scale = np.array([ctl.scale(s) for s in x])
energy = dyn.energy(q, qd)
target = np.array([ctl.energy_deficit(s) for s in x]) + energy  # E_up + faded margin
sl = slice(0, int(np.searchsorted(t, 11.0)))
fig, ax = plt.subplots(5, 1, figsize=(7.2, 8.2), sharex=True)
ax[0].plot(t[sl], np.degrees(np.abs(wrap_pi(q[sl, 0]))), color=INK, lw=1.3)
ax[0].axhline(180, color=GRAY, lw=0.8, ls="--"); ax[0].set_ylabel("shoulder from\nhanging (deg)")
ax[1].plot(t[sl], energy[sl], color=INK, lw=1.3, label="energy $E$")
ax[1].plot(t[sl], target[sl], color=BLUE, lw=1.3, ls="--", label=r"target $E_{\mathrm{up}}+m$")
ax[1].set_ylabel("energy (J)"); ax[1].legend(frameon=False, loc="lower right", fontsize=8)
ax[2].plot(t[sl], scale[sl], color=ORANGE, lw=1.3); ax[2].set_ylabel("pumping\nstrength $s$"); ax[2].set_ylim(-1.1, 1.15)
ax[3].plot(t[sl], np.degrees(ref[sl]), color=ORANGE, lw=1.3, label=r"reference $q_{2,\mathrm{ref}}$")
ax[3].plot(t[sl], np.degrees(wrap_pi(q[sl, 1])), color=INK, lw=1.0, label="measured $q_2$")
ax[3].set_ylabel("link 2 relative\nto link 1 (deg)"); ax[3].set_ylim(-140, 175)
ax[3].legend(frameon=False, ncol=2, loc="upper right", fontsize=8)
ax[4].plot(t[sl], u[sl], color=INK, lw=0.8); ax[4].set_ylabel("drive torque\n(N m)"); ax[4].set_xlabel("time (s)")
for a in ax:
    a.grid(color="#e5e5e5", lw=0.6)
fig.tight_layout(); fig.savefig(out / "e_run.png", dpi=220); plt.close(fig)

# --- N: one MPPI step, the sampled predictions and their weights ---
d = np.load(runs / "N_seed00.npz"); qn, qdn = d["q"], d["qd"]
k = int(np.searchsorted(d["t"], 4.0)); x0 = np.concatenate((qn[k], qdn[k]))
raw = yaml.safe_load(Path("configs/sim/mppi_swingup_tuned.yaml").read_text())
plant = load_plant(); cfg = MPPIConfig.from_mapping(raw["mppi"], sim_dt=0.002, tau_max=plant.tau_max_nm)
cost = make_cost("swingup", dyn, raw["costs"], stage_scale=1.0 / cfg.substeps)
m = MPPI(dyn, cfg, cost, seed=0)
for _ in range(15):  # warm start the mean sequence from the same state
    m.command(x0, np.zeros(2))
U_before = m.U.copy(); m.command(x0, np.zeros(2))
traj = dyn.rollout(np.broadcast_to(x0, (cfg.n_samples, 4)).copy(), m.last_u_sim, 0.002, method="semi_implicit", command=True)
w = m.last_weights; tt = np.arange(traj.shape[1]) * 0.002
mean_traj = dyn.rollout(x0[None, :], np.concatenate((np.zeros((1, 2)), np.repeat(U_before[None, :], 10, axis=1)), axis=1), 0.002, method="semi_implicit", command=True)[0]
c = m.last_costs; best = int(np.argmin(c)); order = np.argsort(c)
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8), gridspec_kw={"width_ratios": [1.6, 1]})
for i in order[40:]:
    ax[0].plot(tt, np.degrees(traj[i, :, 0]), color=GRAY, lw=0.4, alpha=0.25)
for i in order[1:40]:
    ax[0].plot(tt, np.degrees(traj[i, :, 0]), color=BLUE, lw=0.6, alpha=0.6)
ax[0].plot(tt, np.degrees(traj[best, :, 0]), color=ORANGE, lw=1.8)
ax[0].axhline(180, color=INK, lw=0.8, ls="--"); ax[0].text(0.01, 183, "upright", fontsize=8)
ax[0].set_xlabel("prediction time (s)"); ax[0].set_ylabel("predicted shoulder angle (deg)")
ax[0].set_title("768 sampled futures: best (orange), next 39 (blue)", fontsize=9)
gap = np.sort(c[np.isfinite(c)] - c[best])[1:121]
ax[1].semilogy(np.arange(2, 2 + len(gap)), gap, color=BLUE, lw=1.4)
ax[1].axhline(cfg.lam, color=ORANGE, lw=1.2, ls="--"); ax[1].text(60, cfg.lam * 1.4, r"$\lambda$ = 0.1", color=ORANGE, fontsize=8)
ax[1].set_xlabel("sample rank"); ax[1].set_ylabel(r"cost above best, $S_i-S_{\min}$")
ax[1].set_title("gap to the best sample", fontsize=9)
for a in ax:
    a.grid(color="#e5e5e5", lw=0.6)
fig.tight_layout(); fig.savefig(out / "n_step.png", dpi=220); plt.close(fig)
print("effective samples", 1.0 / np.sum(w**2), "gap to 2nd best", gap[0])
