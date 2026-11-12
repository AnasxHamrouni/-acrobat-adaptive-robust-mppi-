# Decision memo: adaptive robust MPPI on the belt Acrobot

12 October 2026. Full search record: `adaptive_robust_mppi_systematic_review.md`. Paper table: `adaptive_robust_mppi_paper_matrix.csv`.

> An earlier thesis decision, not the conclusion of the literature review. The review design and claim log of 1 Nov 2026 are in [`lr-synthesis/`](lr-synthesis/00_review_design.md).

## Recommendation

Narrow the thesis. Do not claim a new adaptive robust MPPI. Claim a channel result:

which of delay, one lumped torque scale, and friction are repeatable on this remotely driven belt Acrobot, and whether a scenario MPPI set sized by that cross-day spread changes swing-up relative to nominal MPPI and to the Xin and Yamasaki energy law.

Outcome B. Outcome A is blocked unless a later experiment shows that the published particle method fails when parameters trade off.

## Why this is or is not novel

"Adaptive robust MPPI" is not novel. Gandhi et al., RA-L, 2021, define robust MPPI with a nominal/actual split. Yin et al., ICRA, 2023, define CVaR-MPPI. Vahs et al., RA-L, 2026, DOI 10.1109/LRA.2026.3662531, learn physical parameters online inside MPPI, keep a Stein particle belief, draw parameter samples into the safety check, run a nominal trajectory and a robust backup, and fly a Crazyflie with an unknown payload length. The belief concentrates. That is uncertainty contraction, on a quadrotor, not on this arm.

What this search did not verify is one paper that also has multi-step actuator delay, underactuated swing-up, and repeated trials on a belt-driven robot. That gap is experimental. It is not a license to rename Vahs et al.

## Three closest papers

1. Vahs, Choi, Schmid, Tumova, and Fan, RA-L, 2026. Particle belief, conformal safety, Crazyflie at 30 Hz, 500 nominal and 500 robust sequences. Hardware trial count not stated. Preprint arXiv:2601.02948v1.
2. Jung et al., arXiv:2610.10465, 2026. LLA-MPPI selects a physical simulator from recent prediction error, then runs MPPI on that model. Unitree Go2 hardware with added mass and a disabled leg. After selection, one model is used.
3. Du et al., Journal of Medical Robotics Research, 2026. Dual-EKF parameter estimates for a microsurgical snake, then MPPI versus LQR. Whether the EKF covariance enters the rollouts is not reported in the abstract. Evidence quality is low because the full paper was not read.

Xin and Yamasaki, IEEE Transactions on Control Systems Technology, 2012, are the mechanism baseline, not an MPPI paper. Energy swing-up, belt, hardware.

## Contribution beyond them

A cross-day identifiability table for this belt, and a swing-up comparison that uses scenarios only for parameters that repeat. One torque scale, not gain and belt efficiency as two numbers. The unmounted 55 ms figure stays a logger bound until a mounted torque-mode test replaces it. No new sampler.

## Evidence required before any novelty sentence

- Mounted delay on one clock.
- Day-two repeat of the same safe excitation, tolerance fixed first.
- At least 20 physical trials each of energy swing-up, nominal MPPI, and scenario MPPI, every failure kept.
- Jetson timing of the scenario controller. The existing 4.84 ms median is for 768 nominal sequences, not for a particle belief.

## Six to nine month plan

| Months | Work | Stop rule |
|---|---|---|
| 1 | Mounted steps. Measure delay. | If delay is a few milliseconds and stable, drop delay adaptation. |
| 2–3 | Safe excitation. Fit the ladder. Repeat on day two. | If nothing repeats, do not adapt. |
| 4 | Nominal MPPI and the Xin energy law in simulation on the remote-drive model. | Confirms the baseline before hardware swing-up. |
| 5–7 | Hardware trials, randomized, 20 or more each. | If scenarios miss 20 ms, cut the scenario count or drop them. |
| 8–9 | Write the identifiability table and the trial statistics. | No algorithm chapter beyond the scenario rule. |

## First three experiments

1. Mounted current steps and reversals, encoders and command on one clock. Report delay. Do not reuse 55 ms.
2. Safe excitation inside the shoulder cable limits. Fit delay, one torque scale, and friction. Repeat the protocol on another day.
3. Only if a parameter repeats: twenty swing-up trials of energy control, nominal MPPI, and scenario MPPI.

If experiment 2 says the parameters move, experiment 3 is energy versus nominal MPPI only. That outcome is the paper.
