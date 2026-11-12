# 15-minute reads (with compare figures)

Use **our compare figure** as the main visual. Each paper has: tags → idea → **algorithm of their contribution** → short “how it works” → results → keep.

**Numbers 1–8 on diagrams** = step order only. **Hat \(\hat{\cdot}\)** = estimate (online guess of an unknown).

---

## Diagram notation (read once)

| Symbol | Means |
|--------|--------|
| **1, 2, 3…** | Step order in the loop |
| \(x_k\) | Measured state now |
| \(\bar u\), \(\bar U\) | Mean control sequence (warm start) |
| \(u^{(i)}=\bar u+\varepsilon\) | Noisy trial sequence \(i\) |
| \(x^+=f_{\mathrm{nom}}(x,u)\) | Predicted next state (nominal model); fan = many rollouts |
| \(S_i\) | Cost of trial \(i\) |
| \(w_i\to\bar u\) | Weights → update mean sequence |
| \(u_k\) | First action applied to plant |
| \(\bar U\leftarrow\mathrm{shift}\) | Recede horizon |
| Plant / dashed loop | Real robot; next control period |

**Purple** = paper’s add-on. **Muted** = same as Williams MPPI.

---

## Parameter legend

### Shared / MPPI
| Symbol | Means |
|--------|--------|
| \(x,u\) | State, control |
| \(\varepsilon,\lambda\) | Sample noise; softmin temperature |
| \(f_{\mathrm{nom}}\) | Nominal dynamics |
| \(\theta,\hat\theta\) | Parameters / selected model |
| \(\hat d\) | Estimated disturbance |

### L1 (Pravitra)
| Symbol | Means |
|--------|--------|
| \(\zeta,\xi\) | True lumped unknown force / moment |
| \(\hat\sigma_m,\hat\sigma_{um}\) | Matched / unmatched uncertainty **estimates** |
| \(u_{\mathrm{base}},u_{L1}\) | Baseline command; L1 compensation |
| \(C(s),A_s,T_s\) | L1 filter; Hurwitz matrix; L1 sample time |

**How estimates are found (L1):** each \(T_s\), predictor error \(\tilde z=\hat z-z\) → \(\mu=e^{A_s T_s}\tilde z\) → \(\begin{bmatrix}\hat\sigma_m\\\hat\sigma_{um}\end{bmatrix}=-\cdots G^{-1}\Phi^{-1}\mu\) (piecewise-constant law). Then \(u_{L1}=-C(s)\hat\sigma_m\).

### Other papers
| Symbol | Paper | Means |
|--------|-------|--------|
| \(\hat d\), ESMO | DA | Disturbance from sliding-mode observer |
| \(\{M(\theta^{(i)})\},E_i\) | LLA | Model bank; windowed error score |
| \(\theta^{(1:P)},N_U,R_U\) | PRMPPI | Particles; nominal / robust plans |
| \(x,x^*,k(x,x^*)\) | RMPPI | Real / nominal state; tracker |
| \(\mathrm{CVaR}_\alpha,\Pi_{\mathrm{CBF}}\) | Yin | Tail risk; CBF filter |
| \(\bar x,\Sigma\), CCS | Tube | Mean, covariance; covariance steering |
| \(\Phi_{\mathrm{VI}}\) | VIMPPI | Variational integrator step |
| \(E=T+V\) | Xin | Mechanical energy |

---

## Tag index

| Paper | Tags |
|-------|------|
| L1 | `#L1` `#outer-loop` `#G2` |
| DA | `#ESMO` `#disturbance-in-f` `#G3` |
| LLA | `#model-bank` `#select-then-plan` `#G3` |
| PRMPPI | `#SVGD` `#dual-plan` `#G3` |
| RMPPI | `#tracker` `#nominal-actual` `#G1` |
| Shield/CVaR | `#CVaR` `#CBF` `#G1` |
| Tube | `#CCS` `#G1` |
| VIMPPI | `#variational-integrator` `#G5` |
| Xin/Wiebe | `#energy` `#QDD` `#G5` |

---

## 1. L1-MPPI — Pravitra et al., 2020

**Tags:** `#L1-adaptive` · `#outer-loop` · `G2`  
**Figure:** `compare_l1_vs_nominal.jpg`

**Built from:** Williams MPPI + L1 adaptive control + geometric/PD baseline. Stack, don’t reinvent MPPI.

**Idea:** MPPI plans on \(f_{\mathrm{nom}}\). L1 adds \(u_{L1}\) so the real vehicle tracks that nominal behavior.

### Algorithm (their contribution = L1 loop @ \(T_s\))

MPPI (~50 Hz) separately: sample → roll out \(f_{\mathrm{nom}}\) → cost → weight → \(\bar U\); baseline geometric/PD → \(u_{\mathrm{base}}\).

**Each L1 step \(k\):**
1. Measure \(z_k=[v^\top,\omega^\top]^\top\), orientation \(R\); get \(u_{\mathrm{base},k}\).
2. Build \(f_k,g_k,g_{\perp,k}\), \(G_k=[g_k\mid g_{\perp,k}]\).
3. Error \(\tilde z_k=\hat z_k-z_k\); \(\mu_k=e^{A_s T_s}\tilde z_k\); \(\Phi=A_s^{-1}(e^{A_s T_s}-I)\).
4. **Estimate:** \(\begin{bmatrix}\hat\sigma_{m,k}\\\hat\sigma_{um,k}\end{bmatrix}=-\begin{bmatrix}I&0\\0&I\end{bmatrix}G_k^{-1}\Phi^{-1}\mu_k\).
5. Filter: \(x_{f,k+1}=A_f x_{f,k}+B_f\hat\sigma_{m,k}\), \(u_{L1,k}=-C_f x_{f,k}\).
6. Apply \(u_k=u_{\mathrm{base},k}+u_{L1,k}\).
7. Propagate predictor \(\hat z_{k+1}\) with \(u_{L1},\hat\sigma_m,\hat\sigma_{um},A_s\tilde z\).

### How it works (simple)
Predictor pretends the world is nominal + current \(\hat\sigma\). Drift vs reality → algebraically invert “how controls enter dynamics” → read \(\hat\sigma\). Subtract filtered matched part from the command. **No second MPPI cost.** Unmatched \(\hat\sigma_{um}\) improves the predictor; baseline helps the rest.

**Results:** Sim racing — L1 often required under big model error. No flight in paper.  
**Keep:** Outer adaptive baseline; not belt-param ID.

---

## 2. DA-MPPI — Zhang et al., 2025

**Tags:** `#ESMO` · `#disturbance-in-f` · `G3`  
**Figure:** `compare_da_vs_nominal.jpg`

**Built from:** MPPI + extended sliding-mode observer (vs outer DOB/L1 that only feedforward-cancels).

**Idea:** Put estimated disturbance **inside** rollouts: \(f(x,u,\hat d)\).

### Algorithm (Alg. 1 style — each control step)

1. **ESMO:** from position measurements, update \(\hat p,\hat v,\hat d\) (finite-time sliding-mode observer, Eq. 8 in paper).
2. **Sample** \(N\) control sequences (as in MPPI; often via \(\Delta u\) noise).
3. **Roll out** each sequence with dynamics where \(d(t)\leftarrow\hat d\) (**constant** over the horizon).
4. Compute costs → importance weights → optimal \(u\).
5. Apply \(u\); map to rotors if quadrotor; repeat.

### How it works (simple)
ESMO watches motion and invents a disturbance \(\hat d\) that explains it. MPPI’s “crystal ball” uses that \(\hat d\), so costs are less optimistic than pure \(f_{\mathrm{nom}}\). Still **one** \(\hat d\), not a particle cloud.

**Results:** AirSim — better RMSE vs MPPI; sim only.  
**Keep:** Observer-in-prediction pattern; middle ground before PRMPPI.

---

## 3. LLA-MPPI — Jung et al., 2026

**Tags:** `#model-bank` · `#select-then-plan` · `G3`  
**Figure:** `compare_lla_vs_nominal.jpg`

**Built from:** Whole-body MPPI + multiple-model selection; GPU bank (MuJoCo Warp).

**Idea:** Score many simulators on recent data; MPPI uses **only the winner**.

### Algorithm (Alg. 1 style — each \(k\))

**Look-back (GPU, if \(k\ge 1\)):**
1. Broadcast last transition \((x_{k-1},u_{k-1})\) to all \(K\) worlds.
2. Each model predicts \(\tilde x^{(i)}_k\); residual \(r^{(i)}\); window average \(E^{(i)}\).
3. Challenger \(i^\star=\arg\min_i E^{(i)}\); accept if better than incumbent by margin \(\gamma\) → \(\hat\theta_k=\theta^{(i^\dagger)}\).

**Look-ahead (CPU):**
4. Sample \(N\) sequences around \(\mu\).
5. Roll out with \(f(\cdot;\hat\theta_k)\) only.
6. Costs → weights → update \(\mu\); apply \(u_k=\mu_0\); shift.

### How it works (simple)
Like asking \(K\) digital twins “who predicted my last move best?” then planning only with that twin. Faster/cheaper than simulating every sample under every θ (Vahs-style).

**Results:** High sim success; Go2 hardware under mid-run changes.  
**Keep:** Channel-bank cousin; plant ≠ belt RDA.

---

## 4. PRMPPI — Vahs et al., 2026 ★

**Tags:** `#SVGD` · `#dual-plan` · `#conformal` · `G3`  
**Figure:** `compare_prmippi_vs_nominal.jpg`

**Built from:** MPPI + particle/SVGD learning + conformal safety + robust backup trajectory.

**Idea:** Learn θ as particles; plan **nominal + robust**; switch if nominal unsafe.

### Algorithm (Alg. 1 sketch — each step)

1. Time-shift previous plans \(N_U,R_U\).
2. Sample \(\theta^{(1:P)}\) from current particle/KDE belief (SVGD updates belief from data in parallel).
3. For many noise samples: build noisy \(N_V,R_V\) from both plans.
4. \(\mathrm{DYN}(\cdot)\) rollouts under all \(\theta^{(p)}\) → costs + robustness scores for nominal and robust branches.
5. Importance-sample → update candidate nominal plans; pick best nominal \(N_U\); update robust \(R_U\) for safety cost.
6. If \(\mathrm{ROBUSTNESS}(N_U,\theta^{(1:P)})>0\) apply first of \(N_U\), else apply first of \(R_U\).

### How it works (simple)
Uncertainty = a **cloud** of possible robots. Score plans on that cloud. Keep a safe backup when the cloud says the aggressive plan is risky. As particles shrink, you can be less conservative.

**Results:** Sim + Crazyflie payload; improves as belief concentrates. Heavy.  
**Keep:** Occupies generic adaptive-robust MPPI; your wedge = plant/channel/protocol.

---

## 5. RMPPI — Gandhi et al., 2021

**Tags:** `#nominal-actual` · `#tracker` · `#free-energy` · `G1`  
**Figure:** `compare_rmppi_vs_nominal.jpg`

**Built from:** MPPI + Tube-MPPI ideas; fix nominal wander + IS bias with tracker-aware AIS + free-energy nominal placement.

**Idea:** Dual state \((x,x^*)\) + ancillary tracker; no θ learning.

### Algorithm (Alg. 3 sketch — with iLQG)

1. Estimate real \(x\); keep nominal \(x^*\).
2. Compute tracker gains \(K\) (iLQG or CCM) about current trajectories.
3. **AIS:** sample noise; roll **nominal** \(x^*\) open-loop-ish and **real** with \(u+k(x,x^*)+\varepsilon\); get costs \(S_{\mathrm{nom}},S_{\mathrm{real}}\).
4. Update \(\bar U\) from nominal weights; apply  
   \(u_{\mathrm{opt}}=\bar u_0+K_0(x-x^*)+\sum w\varepsilon\) (real-weighted).
5. **NominalStatePropagation:** search \(x^*\) near \(x\) s.t. free-energy estimate \(\le\alpha\); shift \(\bar U\).

### How it works (simple)
Vanilla MPPI’s sampler breaks when disturbances make predicted costs lie. By simulating “plan + tracking” and carefully placing \(x^*\), weights stay meaningful under disturbance — still **one** fixed model, just a robust wrapper.

**Results:** Better than MPPI/Tube-MPPI; AutoRally hardware.  
**Keep:** Robust-without-learning node / optional baseline.

---

## 6. Shield + CVaR — Yin et al., 2023

**Tags:** `#CVaR` · `#CBF` · `G1`  
**Figure:** `compare_shield_cvar_vs_nominal.jpg`

**Built from:** MPPI + risk measures (CVaR) / control barrier shields from safety literature.

### Algorithm A — CVaR / RA-MPPI (each step)
1. Sample controls; roll out (often \(f_{\mathrm{nom}}\) + noise).
2. For costs, use **\(\mathrm{CVaR}_\alpha(S)\)** (average of the worst tail) instead of plain mean \(S\).
3. Weight / update \(\bar U\); apply \(u_k\).

**How it works:** Plans that *sometimes* crash get heavy punishment → fewer collisions for similar lap time.

### Algorithm B — Shield-MPPI (each step)
1. Run MPPI (can use **few** samples).
2. Before apply: \(u\leftarrow\Pi_{\mathrm{CBF}}(\bar u_0)\) (repair/project to satisfy barrier \(h(x)\ge 0\)).
3. Apply filtered \(u\); shift.

**How it works:** Soft cost penalties can be gamed; CBF is a **hard-ish last filter** on \(u\). Safety at apply time; also enables tiny sample counts.

**Results:** Vehicles — fewer crashes / violations; Shield sample-thrifty.  
**Keep:** Secondary (risk/safety), not channel ID.

---

## 7. CCS-Tube — Balci et al., 2022

**Tags:** `#CCS` · `#chance-constraints` · `G1`  
**Figure:** `compare_tube_vs_nominal.jpg`

**Built from:** MPPI (rich costs) + Constrained Covariance Steering (chance constraints / tubes), mainly **linear** stochastic.

### Algorithm (each step, sketch)
1. Propagate / reset nominal mean \(\bar x\) and covariance \(\Sigma\) (reset if \(\Sigma\) too large).
2. Run **MPPI** from \(\bar x\) → reference \(X_{\mathrm{MPPI}},U_{\mathrm{MPPI}}\).
3. Build safe half-space / obstacle constraints.
4. **CCS:** solve for feedforward + feedback \((\bar v,K)\) tracking that reference while satisfying chance constraints on state/input.
5. Apply \(u=\bar v+K(x-\bar x)\); update \(\bar x,\Sigma\).

### How it works (simple)
MPPI proposes a good path. CCS shapes the **uncertainty sausage** around it so P(leave safe set) stays small. Linear/Gaussian assumptions matter.

**Results:** Safer than MPPI/tube-MPPI in their sims.  
**Keep:** Family label; weak fit for nonlinear swing-up Acrobot.

---

## 8. VIMPPI — Alentev et al., 2025

**Tags:** `#variational-integrator` · `G5`  
**Figure:** `compare_vimppi_vs_nominal.jpg`

**Built from:** MPPI + symplectic/variational integration from geometric mechanics.

### Algorithm (each step)
1–3. Same as MPPI: measure, warm-start, sample \(u^{(i)}\).  
4. Roll out with **\(\Phi_{\mathrm{VI}}\)** (variational step), not Euler — allows larger \(\Delta t\).  
5–8. Cost → weight → apply → shift.  
Optional: disturbance detect → warm-start \(\bar U\).

### How it works (simple)
Same brain as MPPI; better discrete physics → longer stable horizon → better foresight for swing-up. Not learning the plant.

**Results:** Strong Acrobot/Pendubot competition-style gains.  
**Keep:** Implementation tip + plant neighbor; not robust-adaptive novelty.

---

## 9. Xin + Wiebe — plant baselines

**Tags:** `#energy` `#RDA` / `#QDD` · `G5` · `#not-MPPI`  
**Figure:** `compare_plant_xin_wiebe.jpg`

### Xin — energy swing-up (RDA)
**Built from:** Energy/Lyapunov swing-up for Acrobots, specialized to **remotely driven** joint.

**Algorithm (conceptual):**
1. Compute energy \(E=T+V\) from measured \(q,\dot q\).
2. Apply energy-pumping law to drive \(E\to E^*\) (upright).
3. When near upright, switch to balancing (e.g. LQR-like).  
Conditions on parameters for success (paper theory).

**How it works:** Don’t plan trajectories with samples — **inject/remove energy** until the upright is reachable, then catch.

### Wiebe — platform
**Not a controller algorithm.** Open QDD Acrobot/Pendubot; run LQR/TVLQR/PFL/iLQR for benchmarks.

**Keep:** Xin = mandatory RDA baseline; Wiebe = standard direct-drive bench ≠ belt channel story.

---

## Board stickies

| Paper | Sticky |
|-------|--------|
| L1 | Invert predictor error → \(\hat\sigma\) → filter → add to \(u\) |
| DA | ESMO \(\hat d\) → freeze in \(f\) for rollouts |
| LLA | Score bank → one \(\hat\theta\) → MPPI |
| PRMPPI | Particles + dual plan + safety switch |
| RMPPI | Dual state + tracker AIS; free-energy \(x^*\) |
| CVaR | Replace mean cost by tail cost |
| Shield | \(\Pi_{\mathrm{CBF}}\) on apply |
| Tube | MPPI path → CCS tube policy |
| VIMPPI | \(\Phi_{\mathrm{VI}}\) in step 4 only |
| Xin | Pump \(E\to E^*\), then catch |

---

## Sequence
L1 → DA → LLA → PRMPPI → RMPPI → Shield/CVaR → Tube → VIMPPI → Xin/Wiebe.
