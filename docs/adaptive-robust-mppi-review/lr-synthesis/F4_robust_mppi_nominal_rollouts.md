# F4. Robust MPPI that keeps the nominal model in its rollouts: synthesis note

Working note for Chapter 2, Section 2.4. Not thesis prose. Numbers and conditions are in [`../paper-cards/evidence_rows.md`](../paper-cards/evidence_rows.md). Claim IDs refer to [`claim_log.md`](claim_log.md).

**Papers:**
- **cost and sampler:** `yin2023cvar`, `yoon2023risk`, `yoon2026rcmppi`, `yoon2026covmppi`, `trevisan2024biased`;
- **feedback and filters on the command:** `gandhi2021rmppi`, `balci2022tube`, `yin2023shield`, `pravitra2020l1`.

**PDFs:**
- read on 1 Nov 2026: Yoon (2023), both Yoon and Kim papers, and Trevisan;
- re-checked on 1 Nov 2026: Gandhi, Balci, Yin CVaR, Yin Shield, and Pravitra (results, tables, and limitation sections).

**Question this family answers:** what MPPI gains against model error when it keeps rolling out the nominal model and changes something else.

**Why L1-MPPI is here:** Pravitra et al. plan on the nominal model and correct the command afterwards. Its defining property is the same as RMPPI's and Shield-MPPI's, not that of the in-rollout methods of F5.

## What the family establishes

### 1. All nine keep the nominal model in the rollouts and differ only in where they act

- **In the cost:**
  - CVaR-MPPI penalizes the tail of the sampled costs.
  - Yoon et al. adapt the risk-sensitivity level.
  - RC-MPPI tightens constraints and raises the safety penalty as the prediction residual grows.
- **In the sampling distribution:**
  - Biased-MPPI mixes ancillary controllers into the proposal.
  - Yoon et al. adapt the noise strength.
  - RC-MPPI contracts exploration and raises the temperature.
  - The covariance-adaptive MPPI of Yoon and Kim estimates the disturbance covariance online and samples with it.
- **In feedback inside the sampler and on the command:**
  - RMPPI rolls out the closed loop with an ancillary tracker and selects a nominal state.
  - CCS Tube-MPPI steers the state covariance of a linear system.
- **After the plan:**
  - Shield-MPPI repairs an unsafe command with a control barrier function.
  - L1-MPPI adds an adaptive compensation to the command so that the vehicle behaves like the nominal model.

None of them represents a physical parameter inside the rollouts. RC-MPPI refines its model only between episodes.

- **So what:** their robustness is to disturbances, sampling failures, and tail costs. A persistent parameter error reaches them only through injected noise, a measured residual, or a correction applied after planning. (S8, S53, S54)

### 2. The reported gains are fewer collisions or failures, at similar or slightly lower speed, mostly on wheeled vehicles

| Paper | Platform and trials | Result |
|---|---|---|
| Yin CVaR | 1/28-scale car, 10 laps per controller | 20.3 → 9.0 collisions per lap; lap time 7.11 → 7.38 s |
| Trevisan | Simulation, 50 runs | Collisions 16 → 0 at 50 samples, 5 → 0 at 1000 samples; the braking bias makes motion slightly slower |
| Yin Shield | AutoRally simulation, 10^4 samples, poor cost | Crash rate 0.46 (MPPI), 0.15 (CVaR), 0.02 (Shield) |
| Yin Shield | AutoRally hardware, laps not stated | Max speed 6.31 → 6.99 m/s with 20 instead of 10^4 samples; no collisions observed |
| Gandhi | AutoRally hardware, about 15 laps per controller | Higher top speed, but no shorter lap: 31.07 s against 30.67 s for MPPI |
| Yoon 2023 | Simulation, ground vehicle, 20 episodes | −65.5±81.5 adaptive; the best of six fixed settings −58.3±85.6, the others worse (N27) |
| Yoon and Kim, RC-MPPI | Simulation, 50 paired seeds, fully actuated horizontal 2R arm | Success 0.56 → 0.96 under mass error, actuator lag, saturation, and noise |
| Yoon and Kim, covariance | Simulation, 20 episodes | Goals 6 against 4 (double integrator), 16 against 15 (bicycle); platform sensitive |
| Pravitra | Simulation, 15 runs per case | Failed without L1 and succeeded with it for +50% mass, a 0.1 Nm moment, and −40% thrust |

- **Strength:** moderate. Hardware lap counts are 15 or fewer, or not stated. The newest variants are simulation-only preprints.
- **So what:** the benefit is a safety margin, and the price is speed or conservatism (Yin's strict CVaR constraint, Trevisan's braking). For swing-up, conservatism could mean the arm never pumps enough energy. That is untested. (S9–S13, S19, S53, S54)

### 3. The guarantees belong to the feedback, and the feedback acts through the actuators

- **RMPPI:** the bound on free-energy growth depends on the tracker's convergence rate. With iLQG the bound was far above the observed growth. With CCM it was tight, but the CCM tracker was CPU-only and not real time.
- **CCS Tube-MPPI:** derived for linear stochastic systems and shown only on a double integrator.
- **Shield-MPPI:** needs a barrier function for the task, and its repair changes the command.
- **L1-MPPI:** compensates only the matched part of the uncertainty. The unmatched part arises because a multirotor produces thrust only along its body z-axis, and it is left to the baseline controller.
- **Cross-family link:** friction at the Acrobot's passive joint is unmatched in the same sense. Wiebe et al. write that the Acrobot cannot directly compensate it. Franco's simulation shows that compensating only the actuated joint leaves the arm off the upright (F1).

**So what for an arm with a passive joint:**
- A tracker can still stabilize a swing-up trajectory locally, as TVLQR does in Wiebe et al., so RMPPI is not ruled out. Its bound is informative only if the tracker converges on that plant, and no paper here tested it on an arm.
- An L1-type correction acts only through the actuated joint.
- The proposal's sentence "with one motor and two joints, the tracker cannot correct every state error" is not supported by these papers (N5). (S14–S16, S18)

### 4. In normal operation these methods behave like nominal MPPI

- **Gandhi et al.:** on average the real state is chosen, so RMPPI and Tube-MPPI behave like MPPI unless a large disturbance occurs.
- **Shield-MPPI:** repairs the command only when it is unsafe.
- **RC-MPPI:** returns to nominal MPPI as the residual shrinks.

- **So what:** these designs react to a deviation, or to a residual, after it appears. The swing-up literature identifies a persistent error, passive-joint friction. Whether a guard of this kind is enough against a persistent unmatched error is an open question. This is interpretation, not a finding. (S15, S53)

### 5. Head-to-head comparisons between robust variants are rare

- Shield-MPPI's simulation table is the only comparison of two robust MPPI families (Shield against CVaR). Both papers share the first author.
- Gandhi et al. compare MPPI, Tube-MPPI, and RMPPI.
- Yoon and Kim compare only with vanilla MPPI or a fixed covariance.
- No paper in this family compares itself with an in-rollout method. The only comparison of a fixed-prior robust MPPI with an updated belief is in F5 (Vahs et al.).

- **So what:** comparing a nominal-rollout variant with an in-rollout variant on an arm would add evidence the searches did not find. (S17)

### 6. "Adaptive" in these titles means adapting the optimizer, not the model

- Yoon et al. (2023) adapt the risk level and noise strength by reinforcement learning.
- Yoon and Kim (2026) adapt conservatism and temperature from a residual, or the sampling covariance from a disturbance estimate.
- Trevisan and Alonso-Mora adapt the proposal.
- L1-MPPI's "adaptive" law adapts the command.

None of them updates the model used in the rollouts within a trial.

- **So what:** the thesis has to define "adaptive" as a change of the model used in the rollouts, or these papers will be miscounted as model adaptation (N25). (S12, S13, S53, S54)

## Conflicts and weak evidence

- Gandhi et al.'s conclusion ("better handle large, unknown disturbances") is stronger than their hardware table. RMPPI used a different cost from the baselines on hardware, and the baselines' failures were "observed during tuning" without a count (N4).
- Shield-MPPI's hardware lap count is not stated, and the headline 10.78% is a maximum-speed ratio (N19).
- Yoon's ground-vehicle score has a large spread (±81.5). Yoon and Kim's covariance table is sensitive to CPU versus GPU execution.
- CCS Tube-MPPI is numerical only. Pravitra and both Yoon and Kim papers are simulation only.
- The two Yin papers are not independent evidence of each other, nor are the three Yoon papers.

## What this family cannot tell

- Behavior under a persistent, unmatched parameter error.
- Any arm with a passive joint, any swing-up, and delay on hardware. RC-MPPI's lag is in simulation, on a fully actuated arm.

## Feeds

Section 2.4, with two subsections: cost and sampler (CVaR, Yoon 2023, Yoon and Kim 2026, Trevisan), then feedback and filters on the command (RMPPI, CCS Tube-MPPI, Shield, L1).
