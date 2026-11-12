# F5. MPPI that puts an estimate of the model error into its rollouts: synthesis note

Working note for Chapter 2, Section 2.5. Not thesis prose. Numbers and conditions are in [`../paper-cards/evidence_rows.md`](../paper-cards/evidence_rows.md). Claim IDs refer to [`claim_log.md`](claim_log.md).

**Papers:** `zhang2025da`, `hou2022olmppi`, `du2026ekf`, `jung2026lla`, `vahs2026prmippi`. Precursor: `williams2017icra` (F3).

**PDFs:** Hou and Du were read on 1 Nov 2026. Zhang, Jung, and Vahs were re-checked on 1 Nov 2026 (method, results, and limitation sections).

**Question this family answers:** what changes when the rollouts carry an estimate of the error instead of the nominal model.

## What the family establishes

### 1. The estimate takes one of four forms

- **A lumped disturbance**, held constant over the horizon (Zhang).
- **A learned process model.** Hou updates it online. Du identifies it before control and then fixes it, and Williams et al. (ICRA) retrain between runs.
- **One simulator selected from a bank** on recent prediction error (Jung).
- **A particle belief over physical parameters**, which also drives a safety check and a backup plan (Vahs).

The contrast with F4 is that the rollouts themselves change. L1-MPPI, which corrects the command after a nominal plan, is in F4.

### 2. Putting the estimate inside the rollouts is argued for, not yet tested against the alternative

- **Zhang et al.** argue that feedforward compensation, L1-MPPI included, assumes matched disturbances. They put the estimate into the rollouts to handle mismatched ones.
- **Their evidence:** AirSim, 20 runs in each of four scenarios, mean RMSE 6–18% lower than plain MPPI. They do not run L1-MPPI.
- **Link to F1 and F4:**
  - on the Acrobot, friction at the passive joint is unmatched;
  - Pravitra et al. state that L1 compensates only the matched part;
  - Franco's simulation shows that compensating only the actuated joint leaves an offset.

- **So what:** on an arm, an estimate inside the rollouts lets the planner use the coupling between the links, while a correction on the command acts only through the motor. This is the central design question for the thesis. It must be tested, not assumed (N6). (S18, S20)

### 3. The representation of the error has to fit what changed

Jung et al., simulated Go2, successes out of 50 per task:

| Task | Nominal MPPI | Disturbance observer | Continuous parameter estimate | Model bank (LLA) |
|---|---|---|---|---|
| Slope and friction | 2 | 0 | 50 | 50 |
| Leg lock | 0 | 0 | 31 | 46 |
| Asymmetric payload | 1 | 49 | 24 | 50 |
| Box push | 48 | 36 | 43 | 49 |

Aggregate success: 25.5%, 42.5%, 74.0%, 97.5%, against 98.5% for the oracle.

Vahs et al., simulated quadrotor, success out of 100:

| Particle belief (SVGD) | UKF belief | GP residual model | Fixed prior | Nominal |
|---|---|---|---|---|
| 100 | 97 | 78 | 74 | 10 |

The authors suggest that a unimodal Gaussian may not capture the parameter uncertainty.

- **Strength:** within-paper comparisons, simulation only.
- **So what:**
  - The choice among a disturbance, a parameter, a model set, and a belief is itself an experimental variable.
  - A lumped disturbance worked for an added payload and failed for friction.
  - Which form suits the belt Acrobot depends on its dominant error. F1 points to friction at the passive joint and to delay, and this must be measured on the rig (D7, D8). (S21, S22)

### 4. An updated belief beat a fixed wide prior, for constant parameters in simulation

Vahs et al., Table I:
- **Cart-pole:** the fixed-prior robust MPPI had RMSE 5.57 against 0.59, with equal success (100/100).
- **Quadrotor:** the fixed prior succeeded in 74 of 100 runs, the updated belief in 100.

The authors frame static randomization as conservative when broad and brittle when narrow.

- **Limits:**
  - The parameters were constant: a cable length and two damping terms.
  - The cart-pole task is stabilization, not swing-up.
  - Hardware flights are not counted.
  - The guarantee assumes the particle belief matches the posterior (Remark 1).
- **So what:** the proposal's third research question has a published answer for a constant payload length on a quadrotor, and none for a swing-up arm. (S23, S24)

### 5. Learning needs motion that excites the parameter, and the upright position does not

- **Vahs et al.** found lower parameter accuracy on the cart-pole, which "could be because the pendulum mass becomes unobservable in the upright pole position".
- **Jung et al.** state that candidate models become indistinguishable when the motion does not excite the uncertainty, and they keep the incumbent model behind a switching margin.
- **Li et al. (F2)** designed free swings and multisines to excite passive friction and coupling, and identified only base parameters.

- **So what:** during swing-up the swinging phase may inform an estimator and the balancing phase may not. An online update during balance may stall or drift. This is a hypothesis to check before claiming that an adaptive variant helps. (S25, S26, S42)

### 6. Hardware evidence exists but is thin

| Paper | Hardware | Result | Trials |
|---|---|---|---|
| Vahs | Crazyflie with payload | No collisions observed | Flights not counted |
| Jung | Go2 | Box delivered in 74 s against 166 s; only LLA reached the goal with a side payload or a disabled leg | Single runs shown |
| Hou | Physical peeling robot | 20th peel in 7.1 s against 10.4 s and 13.5 s for the baselines | Per task |
| Du | Snake robot | Mixed against LQR | Per trajectory |
| Zhang | None | Simulation only | — |

- **So what:** 20 or more hardware trials per controller would be a larger hardware sample than any paper in this family reports. (S27, S47)

### 7. Identifying a model before control did not uniformly help

Du et al. ran a dual EKF, then retuned its parameters by hand because of hysteresis. MPPI was not uniformly better than LQR:

| Trajectory and axis | MPPI RMSE | LQR RMSE |
|---|---|---|
| Rectangle, pitch | 2.65 deg | 2.54 deg |
| Oval, pitch | 2.17 deg | 2.78 deg |
| Infinity, yaw | 1.83 deg | 2.19 deg |

Williams et al. (ICRA) found that retraining did not noticeably improve laps.

- **So what:** a fitted model is necessary but not sufficient. The same holds for the swing-up arm (Li, F2). (S28, N13)

### 8. Compute is reported only on desktop or laptop GPUs

- Vahs et al.: 9.2–11.4 ms per step on an RTX 5090, and a 30 Hz hardware loop.
- Jung et al.: about 15–18 ms per solve on an RTX 2080 Ti.
- Zhang et al.: MPPI at 50 Hz on a laptop RTX 3060.

- **So what:** the proposal's first research question, whether the controller fits a 20 ms step on the Jetson, is not answered by this literature. (S29)

## Conflicts and weak evidence

- Vahs et al. show adaptation winning for constant parameters with an informative trajectory. Their cart-pole success rates are equal; only the RMSE separates the methods.
- Jung et al. is a preprint, and its hardware runs are not counted.
- Zhang et al. compare only against plain MPPI.
- Du et al.'s conclusion is stronger than their Table 2.
- Whether Du et al. sample the EKF covariance inside the rollouts is not stated (N16).

## What this family cannot tell

- Swing-up of an arm.
- Friction at a passive joint.
- Input delay.
- Belts.
- Timing on an embedded GPU.

## Feeds

Section 2.5, ordered by representation: disturbance, then learned or identified model, then selected model, then parameter belief. Vahs et al. remain the closest prior work (D2).
