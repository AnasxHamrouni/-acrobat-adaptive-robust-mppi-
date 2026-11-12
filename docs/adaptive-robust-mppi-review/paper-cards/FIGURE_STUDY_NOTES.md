# Study notes for literature figures

Personal Obsidian board notes — how to **read** each figure, what the paper **did**, what they **found**, and what it means for **you**.  
Not thesis prose. Purple in the compare figures = what that paper adds; teal left = nominal Williams MPPI.

**How to use every compare figure:**  
Left = “plain MPPI.” Right = “same loop with their change.” Ask: *Did they change the model inside rollouts, the cost, the apply step, or something outside?*

---

## 0. Map of the board

| File | Role on board |
|------|----------------|
| `literature_taxonomy_groups.jpg` | Big picture: G0–G5 |
| `study/study_williams_mppi_anatomy.jpg` | Center hub — nominal loop |
| `compare_*.jpg` | One method vs nominal |
| `study/study_trevisan_*.jpg` | Sampler-only adaptation |
| `study/study_swingup_*.jpg` | Energy vs NMPC vs MPPI |
| `compare_plant_xin_wiebe.jpg` | Mechanism / platform |

---

## Taxonomy — `literature_taxonomy_groups.jpg`

**What it shows:** All ~22 papers sorted by *role relative to nominal MPPI*, not by year.

| Group | Meaning in one sentence |
|-------|-------------------------|
| **G0** | Williams: one fixed model, sample controls, weight by cost, apply. |
| **G1** | Make MPPI safer/robust **without** learning physical parameters. |
| **G2** | Adapt **outside** planning (fix tracking; rollouts still \(f_{\mathrm{nom}}\)). |
| **G3** | Change or select the model **used for prediction** (or belief inside plan). |
| **G4** | Change **how you sample** controls; plant model fixed. |
| **G5** | Underactuated / belt / platform neighbors — context for *your* robot. |

**Open wedge (bottom):** Your story is belt-RDA channel uncertainty + a *small* idea from G2/G3 — **not** inventing another generic PRMPPI (Vahs already occupies that).

---

## Hub — `study_williams_mppi_anatomy.jpg`

**Paper(s):** Williams ICRA’17 / JGCD’17 / TRO’18 (foundations).

**Method (plain language):**  
At each time: measure state → keep a mean control sequence \(\bar U\) → add noise to make many trial sequences → simulate each with a **fixed** model \(f_{\mathrm{nom}}\) → score costs \(S_i\) → soft-weight them → update \(\bar U\) → send first action → shift sequence and repeat.

**Contribution:** The baseline sampler everyone else modifies.

**Findings (classic):** Works on aggressive driving / info-theoretic MPC with one model; needs a GPU for many rollouts in the original story.

**How to read the figure:** Every other compare figure’s left column is this spine. When you study a paper, point to which numbered step they touch (3 sample, 4 dynamics, 5 cost, 7 apply, …).

**For you:** This is what “nominal MPPI” means in your experiments.

---

## Compare figures (method vs nominal)

### 1. L1-MPPI — `compare_l1_vs_nominal.jpg`

**Paper:** Pravitra et al., IROS 2020.

**Problem:** MPPI plans on a wrong model → applied controls don’t match reality.

**Method:** Keep MPPI on \(f_{\mathrm{nom}}\). After planning, add **L1 adaptive** compensation \(u = u_{\mathrm{base}} + u_{L1}(\hat\zeta,\hat\xi)\) so the real plant tracks what MPPI “thought” would happen.

**Figure reading:** Purple block sits **after** weighting / before (or as) apply. Steps 1–6 look like Williams. Rollouts **do not** see the adaptation.

**Findings:** In multirotor **simulation**, closed-loop stays closer to the planned nominal behavior; framed as first L1 wrap around complex-cost nonlinear MPC/MPPI. **No flight hardware** in that paper.

**Conclusion for study:** “Adaptive” here = **outer loop**, not learning θ inside samples.

**For you:** Cheap baseline idea (compensate mismatch after plan). Does **not** identify belt delay/friction as structured parameters.

---

### 2. DA-MPPI — `compare_da_vs_nominal.jpg`

**Paper:** Zhang et al., IROS 2025.

**Problem:** Unknown / mismatched disturbances; feedforward-only DOB often assumes “matched” disturbance cancelable at the input.

**Method:** **ESMO** estimates disturbance \(\hat d\) (and states). Put \(\hat d\) **into** the rollout model: \(x^+=f(x,u,\hat d)\), treat \(\hat d\) as constant over the horizon.

**Figure reading:** Purple step 4 + side arrow ESMO→\(\hat d\). Sample/cost/weight/apply stay Williams-like.

**Findings:** AirSim quadrotor; ~8–18% RMSE improvement vs baseline MPPI (as reported); control ~50 Hz, ESMO faster (~200 Hz in text). **Sim only.**

**Conclusion:** Middle ground — uncertainty enters **prediction**, but as a **point estimate**, not a particle belief (≠ Vahs).

**For you:** Pattern “observer → inject into \(f\)”. Ask later: does an observer of delay/friction help swing-up more than outer L1?

---

### 3. LLA-MPPI — `compare_lla_vs_nominal.jpg`

**Paper:** Jung et al., 2026 (arXiv).

**Problem:** Dynamics change (payload, friction, broken actuator); classical adaptive / RL awkward for contact-rich robots.

**Method:**  
1. **Look-back (GPU):** many simulators \(\{M(\theta^{(i)})\}\); score who predicted the last moves best → pick \(\hat\theta\).  
2. **Look-ahead (CPU):** run normal MPPI on **that one** model (certainty equivalence).

**Figure reading:** Purple bank select before planning; purple step 4 uses \(f(x,u;\hat\theta)\). Not a posterior inside every sample.

**Findings:** Sim ~97.5% success vs ~74% strong baseline (oracle ~98.5%). Hardware **Unitree Go2**: add mass, disable leg, push heavier box — LLA finishes / succeeds where nominal MPPI fails in their demos.

**Conclusion:** “Select-then-plan” adaptation. Future work they name: plan over **multiple** models (you might care).

**For you:** Same *family* as a small “channel model bank” on the belt — but their plant is legged contact, not RDA.

---

### 4. PRMPPI — `compare_prmippi_vs_nominal.jpg`

**Paper:** Vahs et al., RA-L / arXiv 2026. ★ Closest “adaptive + robust MPPI.”

**Problem:** Stay safe while physical parameters are unknown / changing; improve as you learn (not static domain randomization).

**Method:**  
- **SVGD** particle belief over θ.  
- Rollouts / safety use \(\theta^{(1:P)}\).  
- Optimize **two** plans: nominal \(N_U\) (performance) and robust backup \(R_U\) (safety / CP).  
- If nominal fails robustness check → apply robust action.

**Figure reading:** Almost the whole right column is purple: belief, dual warm-start, dual DYN, dual costs, switch on apply.

**Findings:** Cautious early, better as belief sharpens; sim + **Crazyflie** with unknown payload length; better success / tracking / param estimates vs their baselines (as claimed). Heavy compute (particles × dual plans; ~30 Hz hardware story in reviews).

**Conclusion:** Occupies generic “online param belief + robust MPPI.” Your novelty cannot be renaming this.

**For you:** Cite as closest prior. Differ on **plant** (belt RDA, delay/friction, swing-up) and possibly **minimal** scenarios vs full SVGD.

---

### 5. RMPPI — `compare_rmppi_vs_nominal.jpg`

**Paper:** Gandhi et al., RA-L 2021.

**Problem:** Disturbances break importance sampling; Tube-MPPI can be too conservative or let nominal state wander.

**Method:** Dual state \((x, x^*)\); rollouts with **tracker** \(k(x,x^*)\) (iLQG/CCM); mix costs; apply feedback-corrected \(u_{\mathrm{opt}}\); choose next \(x^*\) so free energy stays under threshold \(\alpha\).

**Figure reading:** Purple from measure through apply/nominal propagation. **No** θ learning.

**Findings:** Beats MPPI and Tube-MPPI on disturbance handling in their tests; free-energy growth bound checked in sim + **AutoRally** hardware; sits between brittle MPPI and over-conservative tubes.

**Conclusion:** Canonical **robust wrapper**. Adaptation ≠ parameter ID.

**For you:** Taxonomy / optional baseline. Not your channel-ID contribution.

---

### 6. Shield / CVaR — `compare_shield_cvar_vs_nominal.jpg`

**Papers:** Yin et al. Shield-MPPI (RA-L 2023) + Yin et al. RA/CVaR-MPPI (ICRA 2023). One figure, two plugs.

**Problems:**  
- CVaR: risk of bad tails (crashes) vs only average cost.  
- Shield: soft cost penalties don’t guarantee safety; MPPI wants many GPU samples.

**Methods:**  
- **CVaR:** replace cost with \(\mathrm{CVaR}_\alpha(S)\) (care about worst tail).  
- **Shield:** after MPPI proposes \(u\), **CBF filter** \(\Pi_{\mathrm{CBF}}\) keeps/repairs safe commands; fewer samples, CPU-friendly.

**Figure reading:** Dynamics often still \(f_{\mathrm{nom}}\). Purple on **cost (5)** and/or **apply (7)**.

**Findings:**  
- CVaR: similar lap time, **fewer collisions** (vehicle, sim+exp, ~80 Hz).  
- Shield: fewer constraint violations; racing sim+hw; much smaller sample count (~0.5% of MPPI in their report); speed gains vs some baselines.

**Conclusion:** Robustness via **risk measure** or **safety filter**, not learning belt params.

**For you:** Optional ideas (risk on swing-up failure; sample thrift on Jetson). Secondary to channel ID.

---

### 7. CCS-Tube — `compare_tube_vs_nominal.jpg`

**Paper:** Balci et al., ACC 2022 (CCSMPPI).

**Problem:** MPPI = flexible costs, weak on chance constraints; CCS = tubes/chance constraints, weaker on rich costs. Combine.

**Method:** Run MPPI for a good reference, then **Constrained Covariance Steering** shapes mean/covariance and filters unsafe inputs → policy \(u=\bar v+K(x-\bar x)\). Mainly **linear stochastic** setting.

**Figure reading:** Purple around \((\bar x,\Sigma)\) and CCS after MPPI; chance-constraint story.

**Findings:** Sim obstacle / track tasks; safer than standard MPPI and (classic) tube-MPPI in their comparisons (lower failure probability, etc.).

**Conclusion:** Tube/covariance robust family. Not nonlinear Acrobot-native.

**For you:** Know the family; unlikely primary swing-up method vs Gandhi-style nonlinear RMPPI.

---

### 8. VIMPPI — `compare_vimppi_vs_nominal.jpg`

**Paper:** Alentev et al., 2025 (arXiv). Innopolis-linked; Acrobot/Pendubot.

**Problem:** Underactuated DP; Euler steps force tiny \(\Delta t\) → short horizon → weak swing-up/disturbance recovery.

**Method:** Same MPPI loop; replace integrator with **variational (symplectic) \(\Phi_{\mathrm{VI}}\)** → larger \(\Delta t\), longer horizon, same compute. Plus disturbance detect / warm-start tricks; ~500–700 Hz claims.

**Figure reading:** Only step 4 purple: \(\Phi_{\mathrm{Euler}}\mapsto\Phi_{\mathrm{VI}}\). Not adaptive-robust MPPI.

**Findings:** Large gains vs other integrators / baselines on pendubot & acrobot in their competition-style tests (uptime / performance tables in paper).

**Conclusion:** **Implementation** upgrade for underactuated MPPI. Plant-adjacent to you.

**For you:** Reuse integrator idea if useful; **do not** treat as your robust-adaptive novelty. Their actuation ≠ your belt RDA channel.

---

### 9. Plant baselines — `compare_plant_xin_wiebe.jpg`

**Not an MPPI rewire.** Three worlds:

| Column | Paper | Point |
|--------|-------|--------|
| MPPI class | (your planned control) | Sampling predictive control on Acrobot dynamics |
| Xin energy | Xin et al. 2005 (→2012 TCST) | **Energy** swing-up on **remotely driven / belt-like** Acrobot — **your mechanism cousin** |
| Wiebe platform | Wiebe et al. 2024 | Open **direct-drive QDD** Acrobot/Pendubot bench; LQR/iLQR/… — community plant, **not** belt channel |

**Findings:** Xin: theory + sim/hardware energy swing-up on RDA. Wiebe: reproducible DP platform, sim-to-real for classical controllers.

**For you:** Xin = **mandatory swing-up baseline**. Wiebe = what “standard underactuated bench” means — argue your belt RDA is a **different uncertainty story** (delay, transmission).

---

## Extra study figures

### Trevisan — `study/study_trevisan_biased_mppi.jpg`

**Idea:** Bias the **sampling distribution** \(p(u)\) using ancillary controllers; **\(f\) stays fixed**.

**Trap:** Sounds “adaptive” but it is **sampler** adaptation, not plant/parameter adaptation (≠ LLA/Vahs).

**For you:** Excluded from novelty claim about channel ID.

### Swing-up families — `study/study_swingup_controller_families.jpg`

**Idea:** Same underactuated task class, three controller **families**: energy (Xin) · NMPC trio · sampling MPPI (VIMPPI / yours).

**For you:** Clarifies experiment design: compare **families**, not only MPPI variants.

---

## Quick “so what?” cheat sheet

| If the figure is… | One-line memory |
|-------------------|-----------------|
| L1 | Fix mismatch **after** plan |
| DA | Put \(\hat d\) **inside** \(f\) |
| LLA | **Pick** a model, then plan |
| PRMPPI | **Particles + dual plan + safety switch** |
| RMPPI | **Dual state + tracker**, no θ learning |
| Shield/CVaR | Safer **cost** or **apply filter** |
| Tube | **Covariance tubes** after MPPI (often linear) |
| VIMPPI | Better **integrator**, same MPPI idea |
| Xin/Wiebe | **Plant/baseline**, not MPPI rewire |
| Taxonomy | Where everyone sits; your wedge at the bottom |

---

## Suggested Obsidian reading order

1. Williams hub → taxonomy  
2. L1 vs DA (outside vs inside \(f\))  
3. LLA vs PRMPPI (select-one vs belief+dual)  
4. RMPPI + Shield/CVaR + Tube (robust *without* learning θ)  
5. VIMPPI + Xin/Wiebe + swing-up families (your plant story)  
6. Trevisan (sampler-only trap)

When a figure’s equation is unclear, open the matching `0x_*.md` paper card for the longer table.
