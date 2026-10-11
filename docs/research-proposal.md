# Research proposal

Bachelor thesis, Innopolis University. 11 October 2026.

| Field | Entry |
|---|---|
| Name | Anas Khmais Hamrouni |
| Degree | Bachelor of Science |
| University number | [to be filled before submission] |
| Supervisor | [to be filled before submission] |
| Research area | Robotics: underactuated control and actuator identification |
| Tentative title | Control-oriented model selection of the actuator channel for swing-up of a remotely driven Acrobot |

The same text is research-proposal.pdf. Fill the two blank fields on the cover before submitting. The schedule at the end is a proposal, not a plan already agreed with the supervisor.

## Problem statement

### Background

An Acrobot is a two-link pendulum in a vertical plane, with actuation at one joint only. Swing-up, followed by balance near the upright, is a standard test of underactuated control. Energy shaping and partial feedback linearization do this in the classical papers, which treat the motor as acting at the elbow [1, 2]. The same task is now done with real-time nonlinear model predictive control and with sampling-based predictive control, including model predictive path integral control (MPPI), on the open Acrobot benchmark [6, 9, 10].

That benchmark hardware is quasi-direct drive. The motor sits at the joint it turns, so commanded torque and joint torque are close [4, 5]. The rig in this thesis is built the other way. The motor is fixed to the chassis and turns link 2 through a 1:1 belt. Xin and Yamasaki name this a remotely driven Acrobot. They give an energy-based swing-up law for it and show the law on hardware [3]. With a 1:1 belt, holding the motor shaft and swinging the shoulder leaves link 2 pointing the same way in the room. The motor angle is then q1 + q2, the room direction of link 2, and the input vector in the two joint coordinates is [1, 1], not the direct-drive vector [0, 1]. A belt also sits between the current command and the joint. It can add delay, a loss of torque, friction, and a small dead zone.

The initial topic suggested for this thesis was adaptive robust MPPI. The pieces of that topic are already published. MPPI itself, robust MPPI, risk-aware MPPI, and MPPI that learns unknown parameters online are published methods [9, 11, 12, 13]. MPPI swing-up of the directly driven Acrobot is also published [10]. A thesis that only repeats those methods would not be adding a result. The open question is narrower, and it is the question this rig can actually answer.

### Anchoring

The proposal is anchored on two facts from the literature review of 30 September to 8 October 2026, and on the bench checks of 9–10 October 2026.

First, the only predictive-control and identification papers found for the Acrobot use a motor at the elbow [6, 7, 8, 10]. The one paper found on the remotely driven mechanism uses classical energy control and does not measure delay, torque loss, or backlash [3]. A search of titles among the works that cite that paper did not find a predictive controller for this mechanism. That search was not a full Scopus sweep, so the gap is a plausible one, not a proof that no such paper exists.

Second, the bench is now able to support the measurement that gap requires. The hand check and a later fit both say the drive is remote. The Pi clock follows the Jetson. A small current command produces a current reading from the drive. The planner, run on the Jetson GPU, finishes inside the 20 ms control period. What is not yet measured is the mounted command-to-joint channel itself.

### General problem

On the benchmark Acrobot, strong predictive controllers still miss swings for reasons that look like the model. One 2026 identification-plus-NMPC study needed a passive-joint assist, scored the Acrobot at zero on two of four cells, and ended seven trials on safety limits [7]. Another 2026 real-time nonlinear MPC still needed friction compensation on the Acrobot and left online identification as future work [8]. Both use a direct drive. They do not say which of delay, torque scale, friction, lag, and backlash a controller must carry when the motor is on the chassis and the transmission is a belt.

The general problem is therefore not a new swing-up algorithm. It is model selection for the actuator channel. A rigid-body model that applies torque at the elbow describes a different robot from the one on the bench. A rigid-body model that applies torque along q1 + q2 may still be too thin, or it may already be enough. The thesis has to tell those cases apart with held-out motion and with hardware swing-up, not with a new solver.

### Specific problem

On this remotely driven Acrobot, which small model of the command-to-joint channel predicts held-out motion, and does model predictive path integral control with that model swing the arm up more reliably than the same controller with the rigid-body model and than the energy controller of Xin and Yamasaki [3]?

The candidate models, in order, are: a fixed delay; that delay plus one lumped torque scale; viscous and Coulomb friction; a first-order lag; and backlash only if the residuals require it. Parameters have to be repeatable across days, not only a good fit on the day they were estimated. Torque scale is estimated as one gain. Motor constant and belt efficiency are not separated, because only the product is identifiable from joint motion [15].

Two numbers that must not be treated as answers are already in the plant file. The rotor inertia 5.5e-4 kg m^2 is the MS12025 datasheet value, 5500 g cm^2, for the rotor only. It was not identified on this bench. The 55 ms delay in the same file is a bound from an unmounted position-mode test logged at 20 Hz. It is not a measurement of the mounted channel.

The specific problem is feasible on the present rig, and it is not yet answered. Mounted current steps, a second day of the same excitation, and the swing-up trials are the remaining work.

## Research question

What is the smallest model of the command-to-joint channel that predicts held-out motion of this remotely driven Acrobot, and how does MPPI that uses that model compare, on the hardware, with MPPI that uses the rigid remote-drive model and with the energy-based controller of Xin and Yamasaki [3]?

Three questions sit under that one.

- Which candidate, from fixed delay up through friction and lag, gives the best held-out multi-step prediction? Backlash is added only if the residuals require it.
- Which of those parameters stay the same, within a stated tolerance, when the same safe excitation is repeated on another day?
- Under the same torque, timing, and cable-wrap limits, does the selected model change hardware swing-up relative to the rigid model and to the energy law [3]?

A negative answer on the third question is a result. It would say that, for this drive, the rigid remote-drive model is enough for swing-up, and the channel measurements would say why.

## Motivation

To put a predictive swing-up controller on a belt-driven Acrobot on a model of the transmission it actually has, and to measure which terms in that model earn their place. Belt, gear, and cable drives are common on low-cost arms. Direct-drive benchmarks do not tell a designer which of their imperfections a predictive controller must carry. This rig can, because the mechanism matches the remotely driven Acrobot of [3] and the sensing and the planner now meet the timing the comparison needs.

## Aim

To select, from a short list fixed in advance, the command-to-joint model that best predicts held-out motion of this remotely driven Acrobot, and to test on the hardware whether that choice changes swing-up.

## Objectives

- To identify the remote-drive input and the command-to-joint channel from synchronized joint angles and current commands.
- To analyze which of delay, one lumped torque scale, viscous and Coulomb friction, and first-order lag are repeatable across days, adding backlash only if residuals require it.
- To develop the model ladder, the energy swing-up law of [3] with a local balance law near upright, and two MPPI controllers, one with the rigid remote-drive model and one with the selected channel model, each inside the 20 ms control period.
- To evaluate held-out multi-step prediction and hardware swing-up, with at least 20 trials of each controller, in randomized order, keeping every failure.

## Draft literature review

### About the domain

Swing-up of the Acrobot is settled as a control problem and open as a modelling problem for belt drives. Energy methods and partial feedback linearization swing the elbow-actuated Acrobot up and then balance it [1, 2]. Those laws assume the torque acts on the elbow angle q2. They are the wrong classical baseline for a motor on the chassis. The matching baseline is the energy law derived for the remotely driven case, where the motor torque does work on q1 + q2 [3, 26]. Later papers give conditions for stabilizing controllers on that same mechanism [27]. A hardware Acrobot swung up by a stable-manifold method is also published; the paper does not say how that robot is driven [25].

The recent hardware line treats the Acrobot as a benchmark. An open dual-purpose Acrobot and Pendubot, quasi-direct drive, publishes the platform, the metrics, and a multi-controller comparison [4]. Competitions on that platform compare learned and model-based controllers, including under disturbances, and the teams receive an identified model [5, 18, 19]. Real-time nonlinear MPC swings both the Acrobot and the Pendubot; the Acrobot is the less reliable of the two [6]. Identification before NMPC, on one cell of that hardware, still leaves safety-limit failures [7]. A later real-time SQP controller still compensates friction by hand [8].

MPPI is the predictive method this thesis will use, not the claim. It weights sampled trajectories by an exponentiated cost and is built to run in real time, originally on a GPU for driving [9, 20]. A variational integrator inside the rollout lets the Acrobot task take a longer horizon at a 20 ms step [10]. Robust and risk-aware variants add an ancillary tracker or a tail-risk cost [11, 12]. A 2026 method keeps a belief over unknown parameters, with a robust backup, on a quadrotor [13]. How a fixed sample budget is spent across time is itself a published question [14, 21]. None of these papers is a remotely driven Acrobot.

Identification theory supplies the limits on what the channel fit may claim. Only some combinations of inertial parameters are observable [15]. Exciting trajectories improve the conditioning of that fit, but they have to stay inside the cable-wrap limits of this arm [16]. Joint state and an unknown input delay can be observed for a class of nonlinear systems with one input [17]. Delay estimation as a technique is therefore not new. What is open is which delay model, if any, this controller needs.

### Existing systems

Five lines of existing work bound the thesis. Each is a system in the sense of a controller plus the plant it was shown on.

- Energy swing-up for the elbow-driven Acrobot [1, 2], and the energy swing-up for the remotely driven Acrobot [3, 26]. The second is the same mechanism as this rig and the classical baseline. It does not model delay, torque loss, or backlash, and it is not predictive.
- The open quasi-direct-drive double pendulum and the AI Olympics run on it [4, 5, 19]. Controllers are compared on hardware with a published metric. The drive is transparent relative to a belt. Teams are given an identified model rather than asked which channel effects matter.
- Real-time nonlinear MPC on that direct-drive hardware [6, 7, 8]. These are the strongest evidence that the solver can be fast enough and that the Acrobot still fails on friction, parameters, and stops. No belt, and no study that turns individual actuator effects on and off.
- MPPI and its robust forms [9, 10, 11, 12, 13, 20, 21]. Sampling MPC on the Acrobot exists, including a better integrator inside the rollout [10]. Robustness to a wrong model is published in general [11, 12, 13]. None of it is demonstrated on a chassis-mounted belt drive.
- Identification and delay tools [15, 16, 17], plus safety filters and safe model-based learning [22, 23, 24]. These are methods the thesis may use. A new safety theory, or a new identifier, is out of scope. Cable-wrap, stale samples, and the 20 ms deadline still need an engineering limit on the trials.

### Technological and algorithmic analysis

The algorithms fall into three groups, and the thesis uses one from each group for a different job.

Energy shaping [1, 2, 3] pumps energy with a state feedback and switches to a linear balance law near upright. It needs no rollout and no identified delay. On this rig it is the baseline, in the remotely driven form [3], not a contribution.

Nonlinear MPC [6, 7, 8] solves a finite-horizon problem at each tick, with friction and inertial parameters identified offline or left partly unknown. Reported Acrobot failures are safety stops and a need for friction compensation. That pattern is why this thesis treats the model, not the optimizer, as the object under test. The thesis does not reimplement those SQP or acados controllers.

MPPI [9, 10] draws many control sequences, rolls the model forward, and averages the sequences with weights from the cost. The nominal setting carried over from the existing simulator is 768 sequences, a horizon of 40 steps, and a control period of 20 ms. On this Jetson that rollout fits in the period only on the GPU: the measured step after one discarded warm-up call has median 4.84 ms, 99th percentile 11.7 ms, and maximum 15.2 ms, with no step over 20 ms. The CPU version of the same task took a median of 580 ms. The GPU path is an implementation detail required by the 20 ms period. It is not a research claim. A fixed split of that sample budget between control sequences and plant scenarios is left as a possible paper extension [14], not as a thesis objective.

The model ladder is the part that is not in those algorithms. Each rung adds one channel effect to the rigid remote-drive body: delay, then one torque scale, then viscous and Coulomb friction, then a first-order lag. Backlash is last and conditional. Gautier and Khalil's result is the reason the torque scale is a single parameter [15]. A term that does not improve held-out prediction is dropped, even if it is physically present.

### Reflection

The review rules out a list of claims that the thesis will not make: first Acrobot swing-up, first remotely driven Acrobot, first MPPI, first robust or adaptive MPPI, first GPU sampling MPC, and first use of a better integrator inside an Acrobot rollout. What the review does not close is a measured ranking, on a belt-driven remotely driven Acrobot, of which channel effects a predictive controller must include, judged by held-out prediction and by swing-up against the energy law of [3].

The citation window needs one comment. The form asks for recent sources. The controller and hardware papers that define the present benchmark are from 2024 to 2026 [4, 5, 6, 7, 8, 10, 13]. Older sources are kept where they are the founding result: swing-up [1, 2], this mechanism [3], MPPI [9], and the identification conditions [15, 16]. Replacing those with a paper from the last five years would mis-state who solved the problem.

Two limits of the review are part of the proposal, not footnotes to hide. The search was not a systematic database sweep, so "not found" means a gap worth testing. And the passive friction fit already in the notes, from unpowered hand releases, used separate damping on each joint. That fit cannot represent drag on q1 + q2. It is prior evidence that a channel model may matter. It is not the identification this thesis will defend. Held-out replay errors on those releases were about 2.2 to 2.4 degrees at the shoulder and 3.4 to 5.8 degrees at the elbow.

## Research philosophy

The work is design science, checked by measurement. The artifact is a selected channel model and three controllers on one robot: the energy law [3] with a local balance law, MPPI with the rigid remote-drive model, and MPPI with the selected model. Success is not a new theory of MPPI. Success is a documented choice of model, with the prediction scores and the swing-up statistics that justify it. The evaluation is positivist in the narrow sense that every comparison is a logged number: prediction error, success rate, time to upright, torque, and timing. Interview or questionnaire methods do not apply. Interpretivism does not apply.

## Research strategy

The strategy is deductive. The candidate models are written down before the excitation runs, from the physics of a 1:1 belt and from the identification constraints in [15, 16, 17]. Data then accept or reject each rung. An inductive search over arbitrary black-box models is out of scope, including neural residual dynamics.

The decision rule is fixed in advance. On held-out logs, keep the smallest model whose multi-step prediction is not meaningfully worse than the next richer model. Repeat the fit on a second day. A parameter that moves beyond the stated tolerance is not used for online adaptation; the thesis then reports the identifiability boundary instead of building an adaptive controller. Adaptive MPPI [13] stays a possible extension for parameters that pass that test. It is not required for the thesis result.

## Tentative flow

Requirements do not come from interviews. They come from the literature constraints and from the cable, timing, and torque limits of this arm. The flow is the following sequence.

- Step 1, done. Fix the question against the literature. Name the rig a remotely driven Acrobot. Take [3] as the classical baseline.
- Step 2, done, with the limits below. Confirm the drive, the shared clock, the encoder stream, the current command, and a planner step inside 20 ms.
- Step 3, not started. Mounted current steps and reversals. Measure delay, torque scale, and friction on one clock.
- Step 4, not started. Fit the model ladder on training logs. Score it on held-out logs and on a second day.
- Step 5, not started. Implement the energy law [3] and both MPPI variants. Compare them in simulation against each candidate plant.
- Step 6, not started. Hardware trials, at least 20 per controller, randomized, every failure kept.
- Step 7, not started. Thesis, and a timestamped dataset with the model ladder and the scripts.

Step 2 is what the platform validation measured. It is recorded here so the proposal does not claim those results as the thesis outcome.

- Remote drive. With the motor shaft held, the shoulder moved and link 2 kept the same facing in the room. A fit on 6690 paired samples gave motor angle = 1.0247 times shoulder + 1.0059 times elbow, plus an encoder-zero offset, after a -1.0 ms alignment. Residual root-mean-square was 0.636 degrees. Residual peak-to-peak was 3.769 degrees. The direction-dependent leftover (hysteresis) was 0.142 degrees. The pass band written in advance was each slope between 0.98 and 1.02. The elbow slope is inside it. The shoulder slope is 2.5 percent above 1, just outside. Direct drive is ruled out. The plant file now uses input [1, 1].
- Clocks. Chrony on the Pi is locked to the Jetson on the direct Ethernet cable. The root-mean-square clock offset chrony reports is 35 microseconds, under a 100 microsecond limit. Before that lock the Pi clock was about 43 hours behind, and sample ages from that period are void.
- Encoders. Two 14-bit Orbis units. A 30 minute run at 999.5 Hz had a 99th percentile interval of 1.00 ms and no checksum failures, and one gap of 138 ms. A 60 second still test moved 0 counts on both joints. Five reboots reproduced the same count.
- Link. The idle Ethernet round trip is usually about 0.5 ms. Over 10 minutes none of 599259 packets were lost; the slowest was 22 ms, past a 5 ms limit. Under the slow CPU planner the slowest was 298 ms. That load test has not been repeated with the GPU planner.
- Age and stale alarm. On a cable pull, 99 percent of samples were 2.6 ms old or newer, against a 2 ms limit. The alarm that packets had stopped fired at a 99th percentile of 11.3 ms, against a 5 ms limit. The unplug was seen. The alarm was late.
- Motor. E-stop cuts the drive. A current command of integer 8, with the belt off, moved the drive's reported current. Integer 8 is a small command in the drive's own units, not a torque in newton-metres. With the current command held at 0, the arm could be moved 272 degrees by hand, and the same motion was easier with power cut. A zero current command still adds drag.
- Planner. GPU, 20 W profile, 768 samples, horizon 40: median 4.84 ms, 99th percentile 11.7 ms, maximum 15.2 ms, no step over 20 ms.
- Cable limits, not metal stops. The elbow wire never went tight. The shoulder wire went tight at +1.37 turns and -1.21 turns from rest. The controller does not use these limits yet.
- Explicitly not results. Rotor inertia is the datasheet figure. Friction, belt efficiency, backlash, and torque scale are unidentified. Mounted delay is unmeasured.

Evaluation at step 4 is held-out multi-step angle error, by joint, with the training logs excluded. Evaluation at step 6 is the fraction of trials that reach and hold the upright region, time to get there, peak and mean torque command, and the fraction of control steps that miss 20 ms. Confidence intervals use the trial as the unit. Trials that hit a cable limit, a stale-sample stop, or a torque stop are failures, and they stay in the denominator.

## Resource requirements

### Hardware, already on the bench

- LK-TECH MS12025 V3 motor, CAN identifier 0x141, 1 Mbit/s, on the Jetson. A 1:1 belt to link 2. The shoulder is passive.
- Two RLS Orbis BR10 encoders, 16384 counts per turn, on the Raspberry Pi 4 SPI bus.
- NVIDIA Jetson Xavier NX, 8 GB, JetPack 5.1.4, for CAN and for the GPU planner.
- Direct Ethernet between Jetson 192.168.77.1 and Pi 192.168.77.2. This is the cable the timing tests used.
- 24 V supply and an e-stop that removes drive power. Measured at 24.30 V with the e-stop released.

No further mechanism has to be built for the study. The open risks are practical: the shoulder cable limit is about one and a third turns, the stale-sample alarm is slower than its 5 ms line, and the loaded Ethernet test has not been repeated since the planner moved to the GPU.

### Software, already in the repository

- Encoder logger, Jetson receiver, CAN timing probe, current-command probe, and the motor-versus-joint fit.
- Rigid-body model and MPPI, with the remote-drive input and a CUDA rollout for the Jetson. The compiler used on the board is the JetPack package cuda-nvcc-11-4.
- MuJoCo evaluator used in simulation. The energy controller of [3] is not implemented yet. That is step 5, not a missing tool chain.

## Rich picture

The picture is the information path of one control period, not a mechanical drawing.

- Shoulder and elbow encoders, on the Pi, at 1 kHz: joint angles q1 and q2.
- Pi clock, steered by chrony: the same time base as the Jetson. RMS offset 35 microseconds when locked.
- Ethernet cable, Jetson to Pi: carries the encoder samples. Idle round trip is usually 0.5 ms. The slow tail is the open timing risk.
- Jetson: receives the samples, runs MPPI, sends one current command on CAN.
- Motor on the chassis, 1:1 belt: torque along q1 + q2. The motor angle reads the room direction of link 2.
- Link 1: unactuated. Its encoder cable sets the travel, about +1.37 and -1.21 turns from rest.
- Model inside the rollout: the rigid remote-drive body, plus the channel terms the ladder has kept.

A sample that is too old, a missed 20 ms deadline, or a shoulder angle at the cable limit stops the trial. Those stops are part of the result, not discarded runs.

## Research contribution

The contribution claimed, if the study is carried through, is an empirical ranking of actuator-channel models for swing-up of a remotely driven Acrobot. The ranking is against held-out prediction and against two alternatives on the same hardware: MPPI with the rigid remote-drive model, and the energy controller of [3]. The dataset, the model ladder, and the scripts are the reusable part, in the same spirit as the open benchmark [4], for a drive that benchmark does not cover.

The contribution is not a new MPPI algorithm, not a new robust or adaptive variant, and not a GPU kernel. If the selected model does not change swing-up, that negative comparison is the contribution, together with the channel measurements that explain it.

Online adaptation of only those parameters that prove repeatable, a split of the sample budget between sequences and plant models, and a separation of integrator error from actuator error are left as extensions [10, 13, 14]. They are not required to answer the research question.

## Work breakdown and schedule

Dates are a proposal for discussion. They are not an agreed plan. The gate is the condition for starting the next row.

| Phase | Work | Window | Gate to continue |
|---|---|---|---|
| 0 | Literature review. Platform validation of drive, clock, encoders, current command, and planner timing. | October 2026, done | Remote drive confirmed. Shared clock. Planner inside 20 ms. |
| 1 | Mounted current steps and reversals. Command-to-joint delay. | November 2026 | Joint and command data on one clock. Delay measured, or shown small and stable. |
| 2 | Fit the model ladder. Held-out test. Repeat on a second day. | December 2026 | One selected model with repeatable parameters, or a written reason none is identifiable. |
| 3 | Energy law [3] with local balance. Both MPPI variants. Simulation against each candidate plant. | January 2027 | A prediction, before hardware, of which mismatch changes swing-up. |
| 4 | Hardware trials. At least 20 per controller. Randomized order. Every failure kept. | February to March 2027 | Success rate with intervals, time to upright, torque and timing statistics. |
| 5 | Thesis. Archive the dataset, the model ladder, and the scripts. | April to May 2027 | Submission. |

If phase 1 finds a small and stable delay, the model comparison moves onto torque scale and friction, and the delay is kept as a fixed buffer. That outcome does not cancel the thesis. If phase 2 cannot separate the parameters, the thesis reports that boundary and runs the hardware comparison with the rigid remote-drive model and the energy law only.

## Conclusion

The thesis asks a question the published Acrobot work does not answer: on a belt-driven, remotely driven robot, which small model of the command-to-joint channel is worth putting inside a predictive swing-up controller. The classical baseline already exists [3]. The predictive methods already exist [6, 9, 10]. The bench can now put joint samples and current commands on one clock, and the planner meets the 20 ms period on the Jetson GPU. The remaining work is the channel measurement, the model ladder with a second-day check, and the three-way hardware comparison. The result holds whether the richer model helps swing-up or not.

The reference list has the 27 sources checked for the literature review. The proposal form asks for at least 30. No further source is invented here. Three more journal or conference papers from the same search can be added before submission if the form is applied strictly.

## References

[1] M. W. Spong, "Swing up control of the Acrobot," in Proc. IEEE Int. Conf. Robotics and Automation, 1994, pp. 2356–2361. doi:10.1109/ROBOT.1994.350934

[2] M. W. Spong, "The swing up control problem for the Acrobot," IEEE Control Systems Magazine, vol. 15, no. 1, pp. 49–55, 1995. doi:10.1109/37.341864

[3] X. Xin and T. Yamasaki, "Energy-based swing-up control for a remotely driven Acrobot: Theoretical and experimental results," IEEE Trans. Control Systems Technology, vol. 20, no. 4, pp. 1048–1056, 2012. doi:10.1109/TCST.2011.2159220

[4] F. Wiebe, S. Kumar, L. J. Shala, S. Vyas, M. Javadi, and F. Kirchner, "Open source dual-purpose Acrobot and Pendubot platform: Benchmarking control algorithms for underactuated robotics," IEEE Robotics and Automation Magazine, vol. 31, no. 2, pp. 113–124, 2024. doi:10.1109/MRA.2023.3341257

[5] F. Wiebe et al., "Reinforcement learning for robust athletic intelligence: Lessons from the 2nd AI Olympics with RealAIGym competition," arXiv:2503.15290, 2025.

[6] B. Burchard and F. Stark, "Real-time model predictive control for the swing-up problem of an underactuated double pendulum," arXiv:2504.05363, 2025.

[7] S. Li, V. R. Konkala, X. Ning, and A. A. Udupa, "System identification and acados-based NMPC for swing-up control of an underactuated double pendulum," arXiv:2608.08952, 2026.

[8] N. Karydakis and K. Chatzilygeroudis, "Real-time nonlinear MPC via sequential quadratic programming with structure-exploiting ADMM and interior-point methods for underactuated double-pendulum swing-up," arXiv:2608.09272, 2026.

[9] G. Williams, P. Drews, B. Goldfain, J. M. Rehg, and E. A. Theodorou, "Information-theoretic model predictive control: Theory and applications to autonomous driving," IEEE Trans. Robotics, vol. 34, no. 6, pp. 1603–1622, 2018. doi:10.1109/TRO.2018.2865891

[10] I. Alentev, L. Kozlov, I. Domrachev, S. Nedelchev, and J.-H. Ryu, "VIMPPI: Enhancing model predictive path integral control with variational integration for underactuated systems," arXiv:2505.05507, 2025.

[11] M. S. Gandhi, B. Vlahov, J. Gibson, G. Williams, and E. A. Theodorou, "Robust model predictive path integral control: Analysis and performance guarantees," IEEE Robotics and Automation Letters, vol. 6, no. 2, pp. 1423–1430, 2021. doi:10.1109/LRA.2021.3057563

[12] J. Yin, Z. Zhang, and P. Tsiotras, "Risk-aware model predictive path integral control using conditional value-at-risk," in Proc. IEEE Int. Conf. Robotics and Automation, 2023, pp. 7937–7943. doi:10.1109/ICRA48891.2023.10161100

[13] M. Vahs, J. Choi, N. Schmid, J. Tumova, and C. Fan, "Parameter-robust MPPI for safe online learning of unknown parameters," arXiv:2601.02948, 2026.

[14] C. Pinneri, S. Sawant, S. Blaes, J. Achterhold, J. Stueckler, M. Rolinek, and G. Martius, "Sample-efficient cross-entropy method for real-time planning," in Proc. Conf. Robot Learning, PMLR vol. 155, 2021, pp. 1049–1065.

[15] M. Gautier and W. Khalil, "Direct calculation of minimum set of inertial parameters of serial robots," IEEE Trans. Robotics and Automation, vol. 6, no. 3, pp. 368–373, 1990. doi:10.1109/70.56655

[16] M. Gautier and W. Khalil, "Exciting trajectories for the identification of base inertial parameters of robots," Int. J. Robotics Research, vol. 11, no. 4, pp. 362–375, 1992. doi:10.1177/027836499201100408

[17] V. Léchappé, J. De Léon, E. Moulay, F. Plestan, and A. Glumineau, "Delay and state observation for SISO nonlinear systems with input delay," Int. J. Robust and Nonlinear Control, vol. 28, no. 6, pp. 2356–2368, 2018. doi:10.1002/rnc.4020

[18] M. Calì, A. Sinigaglia, N. Turcato, R. Carli, and G. A. Susto, "Finetuning deep reinforcement learning policies with evolutionary strategies for control of underactuated robots," arXiv:2507.10030, 2025.

[19] IEEE ICRA 2025, "AI Olympics with RealAIGym: Towards global policies for swing up in the real world," competition description, 2025.

[20] G. Williams, N. Wagener, B. Goldfain, P. Drews, J. M. Rehg, B. Boots, and E. A. Theodorou, "Information theoretic MPC for model-based reinforcement learning," in Proc. IEEE Int. Conf. Robotics and Automation, 2017, pp. 1714–1721. doi:10.1109/ICRA.2017.7989202

[21] J. Sacks and B. Boots, "Learning sampling distributions for model predictive control," in Proc. Conf. Robot Learning, PMLR vol. 205, 2023, pp. 1733–1742.

[22] A. D. Ames, X. Xu, J. W. Grizzle, and P. Tabuada, "Control barrier function based quadratic programs for safety critical systems," IEEE Trans. Automatic Control, vol. 62, no. 8, pp. 3861–3876, 2017. doi:10.1109/TAC.2016.2638961

[23] T. Koller, F. Berkenkamp, M. Turchetta, and A. Krause, "Learning-based model predictive control for safe exploration," in Proc. IEEE Conf. Decision and Control, 2018, pp. 6059–6066. doi:10.1109/CDC.2018.8619572

[24] F. Berkenkamp, M. Turchetta, A. P. Schoellig, and A. Krause, "Safe model-based reinforcement learning with stability guarantees," in Advances in Neural Information Processing Systems, 2017.

[25] T. Horibe and N. Sakamoto, "Nonlinear optimal control for swing up and stabilization of the Acrobot via stable manifold," IEEE Trans. Control Systems Technology, vol. 27, no. 6, pp. 2374–2387, 2019. doi:10.1109/TCST.2018.2865762

[26] X. Xin and Y. Liu, "Remotely driven Acrobot," in Control Design and Analysis for Underactuated Robotic Systems, Springer, 2014, pp. 71–97. doi:10.1007/978-1-4471-6251-3_4

[27] Y. Liu and X. Xin, "Stable stabilizing controllers for remotely driven Acrobot: Existence and design methods," SICE J. Control, Measurement, and System Integration, vol. 8, no. 6, pp. 396–403, 2015. doi:10.9746/jcmsi.8.396
