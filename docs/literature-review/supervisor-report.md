# Literature Review and Suggested Thesis Direction

**Belt-driven Acrobot: which actuator effects a predictive controller must model**

Anas Khmais Hamrouni · Bachelor thesis, Innopolis University · 8 October 2026

Companion spreadsheet: *literature-references* (one row per paper: link, problem, method, finding, what it rules out, what it leaves open, citation snapshots).

## 1. Summary

- Most building blocks of the initial topic, adaptive robust MPPI, are already published: Acrobot swing-up [1, 2], belt-driven Acrobot hardware [3], open Acrobot benchmarks [4, 5], MPPI [9] and MPPI on the Acrobot [10], robust, risk-aware, and parameter-adaptive MPPI [11–13], and real-time MPC swing-up on physical pendulums [6–8]. The thesis contribution therefore has to come from a narrower question within that topic.
- Our rig is a *remotely driven* Acrobot: the motor sits on the chassis and drives link 2 through a 1:1 belt, the arrangement studied in [3]. The only work found on this mechanism uses classical energy control. All MPPI, nonlinear MPC, and identification work found [6–8, 10] uses directly driven Acrobots, with the motor at the elbow.
- What remains open is therefore narrower. The two newest hardware papers [7, 8] use capable nonlinear MPC yet still struggle with the Acrobot on friction, model parameters, and safety stops. In the papers I reviewed, nobody measures which actuator-channel effects (delay, torque loss, friction, belt backlash) a predictive controller needs on a belt drive, or tests that choice by closed-loop swing-up.
- Suggestion: identify the command-to-joint channel of our Acrobot, select the smallest model that predicts held-out motion, and test on hardware whether MPPI with that model swings up more reliably than MPPI with the rigid-body model and than the energy-based controller of [3].
- Suggested title: **Control-Oriented Model Selection of the Actuator Channel for Swing-Up of a Belt-Driven Acrobot.**
- Section 7 lists the points I would like to discuss.

## 2. What is already published

| Claim one might make | Status | Held by |
|---|---|---|
| Energy-based or partial-feedback-linearization swing-up | Published | [1, 2] |
| Belt-driven ("remotely driven") Acrobot hardware with energy-based swing-up | Published; same mechanism as our rig | [3] |
| Open, low-cost Acrobot/Pendubot platform and hardware benchmark | Published | [4, 5] |
| MPPI and GPU sampling MPC | Published | [9] |
| MPPI swing-up of the Acrobot/Pendubot; better integrators inside MPPI rollouts | Published (preprint) | [10] |
| Robust MPPI; risk-aware (CVaR) MPPI | Published | [11, 12] |
| Online parameter learning inside MPPI with a safe backup | Published (preprint, quadrotor) | [13] |
| Real-time nonlinear MPC swing-up on a physical pendulum | Published (preprints) | [6, 8] |
| Identifying a physical Acrobot before model-based swing-up | Partly: quasi-direct drive only | [7, 15, 16] |
| Estimating an unknown input delay | Published (theory) | [17] |
| Predictive (MPC or MPPI) swing-up of a remotely driven Acrobot | Not found | — |
| Which actuator-channel model a predictive controller needs on a belt-driven Acrobot, judged by swing-up | Not found | — |
| Which of delay, torque scale, and friction are identifiable from safe data on such a drive | Not found | — |

*Search scope.* An initial paper database, the arXiv API, OpenAlex, and citation lookups in Google Scholar, Semantic Scholar, and IEEE Xplore, 30 September – 8 October 2026. Targeted OpenAlex and arXiv queries for belt- or cable-driven and remotely driven Acrobots, actuator delay, backlash, and identification found [3] and nothing closer. Judged by title, none of the 61 works citing [3] in OpenAlex is a predictive controller for a remotely driven Acrobot. This was not a systematic Scopus or IEEE Xplore sweep, so "not found" means a plausible gap, not a confirmed one.

## 3. Core papers

**A. Acrobot control and hardware**

| Ref | Paper | Contribution | What it means here |
|---|---|---|---|
| [1, 2] | Spong, ICRA 1994; IEEE Control Systems Magazine 1995 | Energy-based and partial-feedback-linearization swing-up, switching to a balancing controller near upright. [2] reports simulation. | Classical reference. These laws assume the motor acts at the elbow; for our chassis-mounted motor the matching baseline is [3]. |
| [3] | Xin & Yamasaki, IEEE TCST 2012 | Energy-based swing-up of a "remotely driven" Acrobot: link 2 is belt-driven by a motor on the fixed base. Gives gain conditions for success and hardware experiments. | Same mechanism as our rig, so belt-driven Acrobot hardware is not new, and this is our classical baseline. The paper does not study delay, torque loss, or predictive control. |
| [4] | Wiebe et al., IEEE Robotics & Automation Magazine 2024 | Open-source quasi-direct-drive double pendulum usable as Acrobot or Pendubot, with software, metrics, and a multi-controller hardware benchmark. | "First open Acrobot platform" is taken. Our rig complements it because its drive is not transparent. |
| [5] | Wiebe et al., arXiv 2025 | 2nd AI Olympics (IROS 2024): learned controllers compared on the physical pendulum, including disturbances. Teams received identified model parameters. | Hardware swing-up on an open benchmark is taken. |
| [6] | Burchard & Stark, arXiv 2025 | 3rd AI Olympics (ICRA 2025): real-time acados nonlinear MPC swings up Acrobot and Pendubot. The Acrobot was the less reliable case. | Real-time MPC swing-up is taken. |
| [7] | Li et al., arXiv Aug 2026 | Base-parameter and friction identification of one CloudPendulum cell, then NMPC at a 400 Hz target. The Acrobot scored zero on two of four cells and seven trials ended on safety limits. Scores are diagnostic because a passive-joint assist was used. | Closest identification work. Suggests the model, not the solver, is the hard part even on a quasi-direct drive. No belt, no delay study. |
| [8] | Karydakis & Chatzilygeroudis, arXiv Aug 2026 | 4th AI Olympics finalist: real-time SQP NMPC with unknown parameters. Friction compensation was still needed for the Acrobot. Online identification is left as future work. | States the gap this thesis addresses, without filling it. |

**B. MPPI and its robust variants**

| Ref | Paper | Contribution | What it means here |
|---|---|---|---|
| [9] | Williams et al., IEEE T-RO 2018 | Information-theoretic MPPI: sampled trajectories weighted by exponentiated cost, real-time on a GPU, shown on aggressive autonomous driving. | MPPI is the tool, not the contribution. |
| [10] | Alentev et al. (VIMPPI), arXiv 2025 | A variational integrator inside MPPI rollouts allows a 0.02 s step and a longer horizon. Beats other integrators and competition baselines on the Acrobot and Pendubot tasks. GPU results; no belt-drive hardware reported. | MPPI on the (directly driven) Acrobot is taken. Open: whether integrator error still matters once actuator error dominates. |
| [11] | Gandhi et al., IEEE RA-L 2021 | Robust MPPI: nominal and real state, an ancillary tracking controller, and performance bounds; AutoRally. | Generic robust MPPI is taken. |
| [12] | Yin, Zhang & Tsiotras, ICRA 2023 | Conditional value-at-risk inside the MPPI cost. | Risk-aware MPPI is taken. |
| [13] | Vahs et al., arXiv Jan 2026 | Particle belief over unknown parameters (Stein variational gradient descent), conformal safety, and a nominal plus robust backup trajectory; Crazyflie with an unknown payload. | Adaptive, parameter-robust MPPI is taken as a method. Copying it would enlarge the thesis without adding novelty. |
| [14] | Pinneri et al., CoRL 2020 | Temporally correlated noise and elite reuse cut the sampling cost of cross-entropy planning. | How a fixed rollout budget is spent matters. Relevant to a later compute study. |

*Note:* two VIMPPI [10] co-authors, I. Domrachev and S. Nedelchev, are at the Institute of Robotics and Computer Vision, Innopolis University.

**C. Identification and delay**

| Ref | Paper | Contribution | What it means here |
|---|---|---|---|
| [15] | Gautier & Khalil, IEEE T-RA 1990 | Only base (identifiable) combinations of inertial parameters can be estimated. | Estimate one lumped torque scale, not motor constant and belt efficiency separately. |
| [16] | Gautier & Khalil, IJRR 1992 | Exciting trajectories designed for well-conditioned identification. | Safe excitation versus information content is a design constraint here. |
| [17] | Léchappé et al., IJRNC 2018 | Joint observation of the state and an unknown input delay for nonlinear single-input systems. | Delay estimation is not new. The question is which delay model the controller needs. |

## 4. Interpretation

1. **The bottleneck has moved from the controller to the model.** Nonlinear MPC [6–8] and MPPI [10] already swing up the benchmark Acrobot. The newest hardware reports still struggle: [7] needed a passive-joint assist and saw safety-limit stops, and [8] still needed friction compensation and leaves online identification as future work. That points to the model, not the optimizer, as the open problem.
2. **Belt drives are under-represented.** The open benchmarks [4, 5] are quasi-direct drive, and the predictive-control work [6–8, 10] targets directly driven Acrobots. The one belt-driven Acrobot found [3] has our mechanism, but uses classical energy control and does not characterize the actuator channel. Many low-cost arms use belts, gears, or cables, which put delay, torque loss, backlash, and compliance between motor and joint. Which of these a predictive controller has to model is a practical question this rig can answer.
3. **Reusable outputs get cited.** The benchmark papers [4, 5] are cited because other groups build on the platform, data, and metrics [18]. The AI Olympics series is explicitly motivated by the lack of standardized real-hardware benchmarks [19]. A released, timestamped dataset of a belt-driven channel, with the model ladder and scripts, stays useful even if the controller comparison is negative.

## 5. Suggested thesis direction

**Claim to test.** For a belt-driven Acrobot, a small identified model of the command-to-joint channel predicts held-out motion better than the rigid-body model, and using it inside MPPI changes hardware swing-up. Either answer is a result. If it does not change swing-up, the thesis shows that the rigid model is sufficient for this drive, and why.

**Research questions**

1. Which candidate model of the channel gives the best held-out multi-step prediction: fixed delay; delay plus one lumped torque scale; plus viscous and Coulomb friction; plus first-order lag; backlash only if residuals require it?
2. Which of these parameters are repeatably identifiable from safe excitation data across days?
3. On hardware, does MPPI with the selected model outperform MPPI with the rigid-body model and the energy-based controller of [3], under the same torque, timing, and cable-wrap limits?

**Title options**

| | Title | Commits to |
|---|---|---|
| Suggestion 1 | Control-Oriented Model Selection of the Actuator Channel for Swing-Up of a Belt-Driven Acrobot | Model comparison judged by swing-up. True whatever the outcome. |
| Suggestion 2 | Identification and Sampling-Based Predictive Control of a Belt-Driven Acrobot | Broader. Keeps MPPI visible. |
| Suggestion 3 | Which Actuator Effects Matter? Model Mismatch and Predictive Swing-Up of a Belt-Driven Acrobot | Closer to a later paper title. Needs a clear ranking result. |

"Remotely driven Acrobot" is the established name for this mechanism [3] and could replace "belt-driven" in any of these titles. I avoid "adaptive", "robust", and "GPU" in the title: the first two are published [11–13], and none of the three is built yet on this rig.

**Scope**

| In the thesis | Paper extension, if results allow | Out of scope |
|---|---|---|
| Synchronized measurement; candidate model ladder with held-out validation; identifiability across days; the energy-based controller of [3] with LQR balance, MPPI with the rigid model, and MPPI with the selected model, on hardware | Prediction-error budget: integrator vs. actuator channel vs. state estimate (relative to [10]); online adaptation of only the identifiable parameters vs. a static robust set (relative to [11, 13]); fixed-budget split between control sequences and plant scenarios on the Jetson (relative to [14]); open dataset as a belt-drive complement to [4] | Neural residual models, tube MPC, safety-filter theory, a GPU kernel as a contribution |

## 6. Current status and plan

**Status on 8 October 2026**

- *Done.* Robot assembled and wired. The motor (LK-TECH MS12025 V3) is mounted on the chassis and drives link 2 through a 1:1 belt. It is on CAN from the Jetson Xavier NX and responds (checked 7 October). Both joint encoders (Orbis BR10) are on the Raspberry Pi SPI bus. The rigid-body model and nominal MPPI (768 sequences, 0.8 s horizon, 20 ms period) run in simulation with a MuJoCo evaluator. Passive friction was fitted from hand releases with the motor unpowered. Two held-out 20 s releases replay with RMS angle error 2.2–2.4° at the shoulder and 3.4–5.8° at the elbow.
- *Not done.* The mounted command-to-joint delay is not measured. The Pi and Jetson clocks are not synchronized. The planner and MuJoCo model still apply the motor torque at the elbow joint, as for a directly driven Acrobot; they must be changed so the torque acts on link 2's angle relative to the chassis. The energy-based baseline is not implemented. No closed-loop hardware run yet.
- *Caveat.* The ~55 ms delay in earlier notes comes from unmounted position-mode tests logged at 20 Hz. It is a bound set by the logger, not a measurement of the channel.

**Plan**

| Phase | Work | Gate to continue |
|---|---|---|
| 0. Measurement | Torque-mode probe; timestamped encoder logging at ≥500 Hz; Pi–Jetson time alignment; mounted steps and reversals | Torque mode returns current feedback; joint and command data on one clock |
| 1. Model ladder | Correct the rigid-body model for the remotely driven input; fit candidate models on training runs; validate on held-out runs and other days | One selected model with repeatable parameters, or a documented reason none is identifiable |
| 2. Simulation | Implement the energy-based controller of [3]; run each controller against each candidate plant | A prediction of which mismatch matters, before hardware |
| 3. Hardware | Energy-based [3] + LQR, MPPI-rigid, MPPI-selected; ≥20 trials each, randomized order, every failure kept | Success rate with confidence intervals, time to upright, torque and timing statistics |
| 4. Writing and release | Thesis; dataset, model ladder, and scripts archived with a DOI (Zenodo) | — |

**Fallback.** If the delay is small and stable, a fixed delay buffer is enough and the result centres on torque scale and friction.

## 7. Points to discuss

1. **Framing.** Narrowing the adaptive robust MPPI topic to actuator-channel model selection, with MPPI as the validation controller.
2. **Scope.** Three controllers on hardware in the thesis; adaptation, the error budget, and compute allocation as the paper extension.
3. **Publication.** Whether to plan a paper from the start, and at what venue level.
4. **Mechanism.** Naming the rig a remotely driven Acrobot, and using the controller of [3] as the classical baseline.

## References

[1] M. W. Spong, "Swing up control of the Acrobot," in *Proc. IEEE Int. Conf. Robotics and Automation (ICRA)*, 1994, pp. 2356–2361. [doi:10.1109/ROBOT.1994.350934](https://doi.org/10.1109/ROBOT.1994.350934)

[2] M. W. Spong, "The swing up control problem for the Acrobot," *IEEE Control Systems Magazine*, vol. 15, no. 1, pp. 49–55, 1995. [doi:10.1109/37.341864](https://doi.org/10.1109/37.341864)

[3] X. Xin and T. Yamasaki, "Energy-based swing-up control for a remotely driven Acrobot: Theoretical and experimental results," *IEEE Trans. Control Systems Technology*, vol. 20, no. 4, pp. 1048–1056, 2012. [doi:10.1109/TCST.2011.2159220](https://doi.org/10.1109/TCST.2011.2159220)

[4] F. Wiebe, S. Kumar, L. J. Shala, S. Vyas, M. Javadi, and F. Kirchner, "Open source dual-purpose Acrobot and Pendubot platform: Benchmarking control algorithms for underactuated robotics," *IEEE Robotics & Automation Magazine*, vol. 31, no. 2, pp. 113–124, 2024. [doi:10.1109/MRA.2023.3341257](https://doi.org/10.1109/MRA.2023.3341257)

[5] F. Wiebe *et al.*, "Reinforcement learning for robust athletic intelligence: Lessons from the 2nd 'AI Olympics with RealAIGym' competition," arXiv:2503.15290, 2025. [arxiv.org/abs/2503.15290](https://arxiv.org/abs/2503.15290)

[6] B. Burchard and F. Stark, "Real-time model predictive control for the swing-up problem of an underactuated double pendulum," arXiv:2504.05363, 2025. [arxiv.org/abs/2504.05363](https://arxiv.org/abs/2504.05363)

[7] S. Li, V. R. Konkala, X. Ning, and A. A. Udupa, "System identification and acados-based NMPC for swing-up control of an underactuated double pendulum," arXiv:2608.08952, 2026. [arxiv.org/abs/2608.08952](https://arxiv.org/abs/2608.08952)

[8] N. Karydakis and K. Chatzilygeroudis, "Real-time nonlinear MPC via sequential quadratic programming with structure-exploiting ADMM and interior-point methods for underactuated double-pendulum swing-up," arXiv:2608.09272, 2026. [arxiv.org/abs/2608.09272](https://arxiv.org/abs/2608.09272)

[9] G. Williams, P. Drews, B. Goldfain, J. M. Rehg, and E. A. Theodorou, "Information-theoretic model predictive control: Theory and applications to autonomous driving," *IEEE Trans. Robotics*, vol. 34, no. 6, pp. 1603–1622, 2018. [doi:10.1109/TRO.2018.2865891](https://doi.org/10.1109/TRO.2018.2865891)

[10] I. Alentev, L. Kozlov, I. Domrachev, S. Nedelchev, and J.-H. Ryu, "VIMPPI: Enhancing model predictive path integral control with variational integration for underactuated systems," arXiv:2505.05507, 2025. [arxiv.org/abs/2505.05507](https://arxiv.org/abs/2505.05507)

[11] M. S. Gandhi, B. Vlahov, J. Gibson, G. Williams, and E. A. Theodorou, "Robust model predictive path integral control: Analysis and performance guarantees," *IEEE Robotics and Automation Letters*, vol. 6, no. 2, pp. 1423–1430, 2021. [doi:10.1109/LRA.2021.3057563](https://doi.org/10.1109/LRA.2021.3057563)

[12] J. Yin, Z. Zhang, and P. Tsiotras, "Risk-aware model predictive path integral control using conditional value-at-risk," in *Proc. IEEE ICRA*, 2023, pp. 7937–7943. [doi:10.1109/ICRA48891.2023.10161100](https://doi.org/10.1109/ICRA48891.2023.10161100)

[13] M. Vahs, J. Choi, N. Schmid, J. Tumova, and C. Fan, "Parameter-robust MPPI for safe online learning of unknown parameters," arXiv:2601.02948, 2026. [arxiv.org/abs/2601.02948](https://arxiv.org/abs/2601.02948)

[14] C. Pinneri, S. Sawant, S. Blaes, J. Achterhold, J. Stueckler, M. Rolinek, and G. Martius, "Sample-efficient cross-entropy method for real-time planning," in *Proc. Conf. Robot Learning (CoRL 2020)*, PMLR vol. 155, 2021, pp. 1049–1065. [proceedings.mlr.press/v155/pinneri21a](https://proceedings.mlr.press/v155/pinneri21a.html)

[15] M. Gautier and W. Khalil, "Direct calculation of minimum set of inertial parameters of serial robots," *IEEE Trans. Robotics and Automation*, vol. 6, no. 3, pp. 368–373, 1990. [doi:10.1109/70.56655](https://doi.org/10.1109/70.56655)

[16] M. Gautier and W. Khalil, "Exciting trajectories for the identification of base inertial parameters of robots," *Int. J. Robotics Research*, vol. 11, no. 4, pp. 362–375, 1992. [doi:10.1177/027836499201100408](https://doi.org/10.1177/027836499201100408)

[17] V. Léchappé, J. De Léon, E. Moulay, F. Plestan, and A. Glumineau, "Delay and state observation for SISO nonlinear systems with input delay," *Int. J. Robust and Nonlinear Control*, vol. 28, no. 6, pp. 2356–2368, 2018. [doi:10.1002/rnc.4020](https://doi.org/10.1002/rnc.4020)

[18] M. Calì, A. Sinigaglia, N. Turcato, R. Carli, and G. A. Susto, "Finetuning deep reinforcement learning policies with evolutionary strategies for control of underactuated robots," arXiv:2507.10030, 2025. [arxiv.org/abs/2507.10030](https://arxiv.org/abs/2507.10030)

[19] "AI Olympics with RealAIGym: Towards global policies for swing up in the real world," IEEE ICRA 2025 Competitions, accessed 8 October 2026. [ICRA 2025 competitions page](https://ewh.ieee.org/soc/ras/conf/fullysponsored/icra/ICRA2025/2025.ieee-icra.org/competitions/index.html)
