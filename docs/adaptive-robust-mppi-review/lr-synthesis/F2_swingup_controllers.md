# F2. How swing-up controllers have handled model error: synthesis note

Working note for Chapter 2, Section 2.2.2. Not thesis prose. Numbers and conditions are in [`../paper-cards/evidence_rows.md`](../paper-cards/evidence_rows.md). Claim IDs refer to [`claim_log.md`](claim_log.md).

**Papers read:**
- energy laws: `xin2005ifac`, `xin2012rda`, `moranmacdonald2024vnhc`, `spong1995`;
- robust and adaptive compensation: `franco2021idapbc`, `eom2015pendubot`, `wei2022pendubot`, `horibe2019acrobot`, `xin2001robust`;
- benchmark arm and learned controllers: `wiebe2024ram`, `wiebe2025aiolympics`;
- predictive control: `burchard2025nmpc`, `karydakis2026nmpc`, `li2026nmpc`, `alentev2025vimppi`, `homburger2022furuta`, `nambu2026msdpinn`, `nakatani2019mcmpc`.

**Still needs PDF** (listed in [`search_2026-11-01.md`](search_2026-11-01.md); no claims from them): Araki et al. 2005, Moore and Tedrake 2014, Liu and Xin 2015, Xin and Liu 2013 and 2014.

**Question this family answers:** given the errors of F1, how have controllers for this class coped with them, and what is left for a predictive controller that carries the error.

## What the family establishes

The papers fall into five ways of handling the error, from least to most model-based.

### 1. A margin or assist set by hand on the hardware

| Paper | What was tuned or added |
|---|---|
| Xin 2012, remotely driven Acrobot | Energy excess E_r = 0.5, about 3.3% of the potential-energy magnitude at the downward position; E_r = 0 failed. |
| Xin 2005 | A nonzero energy reference. |
| Moran-MacDonald | Constraint parameter \|I\| = 10, chosen experimentally to overcome friction, although the theory asks for a small \|I\|. |
| Karydakis, Li | Up to 5 mNm at the passive joint. |
| Wiebe 2025 | Up to 0.5 N m allowed at the passive joint by the competition rules. |
| Wiebe 2024 | Friction compensation on both motors for the Acrobot, and gains found by CMA-ES search in simulation. |

Spong calls tuning the practical problem and suggests repetitive learning.

- **So what:** within these papers, the margin is a constant chosen for one robot. None of them updates it from data during a trial. (S37, S45, S52)

### 2. Robust and adaptive designs outside predictive control

| Paper | Arm and platform | How the error is handled | Evidence |
|---|---|---|---|
| Xin and Kaneda 2001 | Acrobot, simulation | Quadratic stabilization treats the second link's velocity at capture as an uncertainty | Captured where LQR failed, for a range of the design parameter |
| Eom and Chwa 2015 | Pendubot, hardware | Nonlinear disturbance observer; one estimate compensates both equations by a coupling lemma | Removed the limit cycle that friction caused; representative runs |
| Franco 2021 | Acrobot, simulation | Online estimates of Coulomb friction at both joints inside IDA-PBC | Settled at 0.018/−0.036 rad, against 0.176/−0.431 rad with actuated-joint compensation only |
| Wei et al. 2022 | Pendubot, hardware | Data-driven compensation signals for friction, backlash, and model error | Best of three friction-compensating controllers, one run each |
| Horibe and Sakamoto 2019 | Acrobot with a belt at the elbow, hardware | One optimal feedback law plus an observer of the actuated joint's Coulomb friction | Swing-up and balance in about 2 s; one experiment |

- **What they share:**
  - Each design is derived for one configuration and uses its structure (S65): a coupling lemma, passivity, matching conditions, or a stable manifold computed for one arm's parameters.
  - The estimate, where there is one, corrects the command through the motor. Franco's extra matching condition is what lets the passive joint's friction be handled.
  - Hardware evidence is representative runs, and the only head-to-head comparison has one run per method (Wei et al.).
- **So what:** online estimation and compensation of friction during swing-up is established outside predictive control, on hardware for the Pendubot and for an Acrobot with an actuated-joint belt. The gap cannot be "robust swing-up is open" (N21). What these designs do not offer is a controller that plans with the error model, or one that transfers to a new configuration without a new derivation. (S51, S61–S65)

### 3. Identify first, then control with the fixed model

- **Li:** base parameters identified on one cell, full-rollout RMSE 8.0°/10.9° on a held-out free swing. With the assist, the Acrobot scored about 150 s on two cells and zero on the other two. Without the assist, swing-up was not shown.
- **Wiebe 2024:** a 15-parameter base model from about 4 min of excitation, with friction still compensated on hardware.
- **Wiebe 2025:** HistorySAC fitted the simulator's parameters to hardware trajectories by differential evolution. It then swung up the hardware Acrobot 1 of 10 times.

- **So what:** identification is a prerequisite, not the solution. The remaining error has to be handled by the controller (N13, N17). (S42)

### 4. Learn the model from hardware data

In Wiebe 2025, MC-PILCO alternates three steps over trials: learning a Gaussian-process model from recorded data, updating the policy, and running it. It won the hardware Acrobot track with 10/10 swing-ups, against 1/10 and 0/10 for two policies with higher simulated robustness. The authors attribute this to the data from the real system.

- **Strength:** one competition, 10 trials per controller. Preprint.
- **So what:** this suggests that fidelity to the real plant mattered more on hardware than robustness measured in simulation, in one competition with four controllers (D10, D16). The learning happens between learning iterations, not within a run of the final policy. This links to Section 2.3, where MPPI's rollout model is the object of the same question. (S48, S49, S55)

### 5. Predictive control with a fixed model

- **NMPC on hardware:**
  - Karydakis: 10 × 60 s episodes per scenario. The Acrobot succeeded 100% without disturbances and 70% with them, with the passive-joint torque.
  - Li: 16 × 300 s per configuration, with the assist; the result depended on the cell.
- **NMPC in simulation:** Burchard.
- **MPPI in simulation:** VIMPPI on the double pendulum, 20 runs per controller under randomized disturbances. It used the competition model and no identification.
- **Sampling-based MPC on hardware, single pendulums:**
  - Homburger et al.: nominal MPPI swung up a Furuta pendulum with 40 samples per 75 ms on a DSP board. An LQR had to take over balance, because of the sample budget and unmodeled effects. One representative run per setting.
  - Nambu and Hosoe: MPPI swung up and balanced a rotary pendulum at 60 Hz on a desktop GPU, 10 trials per rollout model. Rollout models that were too slow or too inaccurate failed.
  - Nakatani and Date: Monte Carlo MPC swung up a cart-pole, planning through wall collisions.

- **So what:** predictive controllers swing up these plants on hardware with a fixed nominal model. On the direct-drive Acrobot they also needed a hand-set torque at the passive joint. None found represents the model error inside its prediction; Homburger et al. only treat it as injected torque noise. Karydakis et al. and Homburger et al. name online identification or a better model as future work. (S38, S40, S41, S57–S60, N22)

### 6. The remotely driven Acrobot

- **Mechanism (Xin 2005, 2012):**
  - link 1 is passive, and link 2 is driven from a base-mounted motor through a timing belt;
  - the torque acts on the absolute angle of link 2, so B = [1 1]^T in relative joint angles;
  - the controller is designed on a frictionless model, with parameters from drawings;
  - on hardware the arm was swung up and balanced only with an energy excess;
  - no trial counts are given, and there is no model of belt friction, delay, or compliance.
- **Other RDA work:** seven RDA records of the 1 Nov search are by Xin and co-authors. Besides the two energy papers, they cover posture control by approximate linearization (2005), local stabilization of the upright in simulation (2013, 2015), and a 2014 book with a chapter on the mechanism.

- **So what:** the hardware baseline for this mechanism is Xin's energy law with a tuned E_r. By title and abstract, the search found no predictive swing-up controller for it, and none that estimates the model error online. (S44, S45, S56)

## Synthesis of the family

The error that matters (F1) has been handled in three ways, and the chapter text uses this grouping (revised 1 Nov 2026; the first draft had four, and its third and fourth overlapped):
- by a hand-set constant (1);
- by an online estimate inside a compensation law derived for one plant (2);
- by a model identified or learned before the run and kept fixed during it (3, 4), which includes the predictive controllers (5), usually together with the hand-set constant.

The two halves have not met. The compensation laws carry an online estimate of the error but do not plan, and most rely on structure of the plant they were applied to. The predictive controllers plan but keep their model fixed. What the papers read do not contain is a controller that plans with an explicit, updatable representation of the error on an arm with a passive joint. That combination is where the MPPI families of Sections 2.4–2.5 could enter. This is the review's inference, bounded by the search (S46).

## Conflicts and weak evidence

- Xin and Yamasaki's abstract calls the controller effective in practice. The theoretically sufficient setting failed on hardware (N11).
- Karydakis et al.'s "greater than 90% on average" hides the Acrobot's 70% under disturbances and the passive-joint torque (N20).
- Li et al. call their own scores diagnostic.
- The strongest robust-design results (Eom and Chwa; Wei et al.) are on the Pendubot, and every robust-design hardware result is one or a few representative runs.
- Horibe and Sakamoto's Acrobot has its friction at the actuated joint, which is the easier case for compensation (N26).

## What this family cannot tell

- Whether any of these methods works on a remotely driven arm, where the belt carries the torque from the base.
- Trial-level statistics on the remotely driven Acrobot.
- How a planner that carries the error compares with a compensation law on the same arm.

## Feeds

Section 2.2.2. It supplies the baselines that the literature makes necessary: Xin's energy law with a tuned E_r on the mechanism, and nominal predictive control on a fixed model.
