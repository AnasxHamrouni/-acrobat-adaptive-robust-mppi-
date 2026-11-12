# F3. MPPI and its rollout model: synthesis note

Working note for Chapter 2, Section 2.3. Not thesis prose. Every number is in [`../paper-cards/evidence_rows.md`](../paper-cards/evidence_rows.md) with its conditions. Claim IDs refer to [`claim_log.md`](claim_log.md).

**Papers:** `williams2017jgcd`, `williams2017icra`, `williams2018tro`; `alentev2025vimppi`; `homburger2022furuta`, `nambu2026msdpinn`; `nakatani2019mcmpc` (peripheral). All PDFs read or re-checked on 1 Nov 2026.

**Cross-references:** the nominal-MPPI baselines of `vahs2026prmippi` and `jung2026lla` (F5).

**Question this family answers:** what MPPI needs from its model, and what happens when the model is wrong.

## What the family establishes

### 1. MPPI only needs forward rollouts of a model, so the model can be replaced without changing the optimizer

- **JGCD:** derives the sampler by generalized importance sampling and uses no derivatives of the dynamics or the cost.
- **ICRA:** extends the derivation to non-affine dynamics and rolls out a neural network trained on data from the system.
- **T-RO:** runs the same controller with two model classes, a neural network and a basis-function model.

- **Strength:** the method sections of all three papers.
- **So what:** this property lets the methods of Section 2.5 put an estimate of the error into the rollouts. A remote-drive model with delay, a torque scale, or friction terms can be rolled out by the same optimizer. (S1)

### 2. When MPPI failed, the model set the failure

- **T-RO:** every failure of IT-MPC with the neural model was a clockwise lap at the 11 m/s target, where the model made the car understeer. The trajectories failed the same way each time.
- **ICRA:** retraining the network on new data did not noticeably improve lap times.
- **Controlled parameter error, outside this family:**
  - With randomized parameters, nominal MPPI succeeded in 64 of 100 cart-pole runs and 10 of 100 quadrotor runs, against 100 of 100 for an MPPI that knows the parameters (Vahs, Table I).
  - Over four simulated legged tasks it succeeded in 25.5% of trials, against 98.5% for the oracle (Jung, Table I).
  - Changing only the rollout integrator raised simulated Acrobot uptime from 27.2 s to 38.6 s (VIMPPI, Table III).

- **Strength:** strong. Hardware and simulation, three independent groups.
- **So what:** model error is what a robust or adaptive variant has to address. The T-RO observation also suggests that a wrong model shows up as a repeated failure in one phase of the motion. For swing-up that is a hypothesis, not a finding. (S2–S5)

### 3. The exploration noise is a design choice, not a robustness mechanism

The JGCD derivation lets the exploration variance differ from the process noise, but only a constant multiple of the natural variance was tested. Changes to the sampling distribution belong to Section 2.4 (Trevisan; Yoon 2023; Yoon and Kim 2026).

- **So what:** noise, temperature, sample count, and horizon have to be fixed before any robustness comparison. Otherwise a variant's gain may be a tuning gain. This is a methods point for Chapter 3.

### 4. MPPI on arms with a passive joint: hardware for single pendulums, simulation for the double pendulum

- The foundation papers swing up only a simulated cart-pole. Their hardware is ground vehicles (S6).
- **Homburger et al.:**
  - Nominal MPPI swung up a hardware Furuta pendulum.
  - Simulation needed at least 30 samples, and the DSP board ran 40 per 75 ms step.
  - On hardware an LQR had to take over balance; the authors name the small sample count and unmodeled effects.
  - The time to reach the LQR region grew from 0.92 s in simulation to 1.18 s on hardware with the fast setting, and from 2.11 s to 2.76 s with the slow one. One representative run per setting.
  - Their model of the error is the injected torque noise. A learned model that includes the encoder cable's restoring force is their future work.
- **Nambu and Hosoe:**
  - MPPI swung up and balanced a hardware rotary pendulum at 60 Hz on a desktop GPU, 10 trials per rollout model.
  - Two neural rollout models were too slow for the 16.7 ms period, and their controllers did not work.
  - Euler rollouts were fast but inaccurate, and control was worse than with RK4.
- **Nakatani and Date:** a related GPU sampler swung up a hardware cart-pole and planned through wall collisions in its model.
- **VIMPPI:** swung up the double pendulum in simulation under randomized disturbances, 20 runs per controller, with the competition's model (S41).

- **Strength:** two groups on hardware, with representative runs (Homburger) and 10 trials per model (Nambu). Single pendulums only.
- **So what:**
  - On hardware, MPPI's swing-up depended on its rollout model in two ways: accuracy (Euler against RK4; unmodeled effects) and cost per step (models over the period failed; 40 samples forced an LQR).
  - "MPPI can swing up an Acrobot" still holds in simulation only (N9).
  - No hardware MPPI swing-up found carries an estimate of the model error (S57–S59, N22).

### 5. Real-time operation depends on the per-step budget

- **JGCD:** the nine-quadrotor case (144 states, 40 inputs) was not real time on the authors' hardware.
- **Homburger et al.:** 40 samples per 75 ms on a dSPACE DS1104, just above the 30 needed in simulation.
- **Nambu and Hosoe:** at 60 Hz, even on an RTX 5090, rollout models slower than the period made the controller fail.

- **So what:** every variant inherits a per-step budget. On the Jetson, the 20 ms period limits the product of sample count, horizon, and scenario count. This is the first research question of the proposal (S7, S29, S57, S59; D19).

## Conflicts and weak evidence

- The T-RO comparison with CEM-MPC reports a higher success rate for IT-MPC. The per-condition numbers were not transcribed (see `figures_to_reopen.md`, Figs. 10–12).
- The T-RO PDF is the author manuscript.
- The ICRA hardware evidence is 45 laps from 5 iterations of 3 trials, on one track.
- VIMPPI is a preprint (D11).
- Homburger et al. report one representative hardware run per setting. The values of Nambu and Hosoe's Table III were not extracted (see `figures_to_reopen.md`).

## What this family cannot tell

- How MPPI behaves when a physical parameter is wrong and the error persists. The foundation papers have process noise only, and the hardware pendulum papers use one nominal model.
- Anything about the Acrobot on hardware, a belt, or input delay.

## Feeds

Section 2.3. It establishes the rollout model as the place where Sections 2.4 and 2.5 differ.
