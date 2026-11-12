# Claim log for Chapter 2

Three lists only. Every "supported" sentence was checked against the PDF on 1 Nov 2026 (see [`../paper-cards/evidence_rows.md`](../paper-cards/evidence_rows.md) for the full conditions). A sentence may enter the chapter only in a form at least as narrow as the one written here.

IDs are stable; new entries are appended, never renumbered. S1–S47, N1–N20, and D1–D15 come from the first pass. S48–S56, N21–N25, and D16–D18 come from the targeted search of 1 Nov 2026 ([`search_2026-11-01.md`](search_2026-11-01.md)). S57–S65, N26, and D19–D20 come from the seven PDFs supplied after that search (Homburger, Nambu, Nakatani, Eom, Wei, Horibe, Xin and Kaneda). The family labels F1–F5 match the synthesis notes in this folder.

## Supported

### F1–F2. Swing-up of arms with a passive joint

- **S30.** The Acrobot is not feedback linearizable by static state feedback. Partial feedback linearization leaves zero dynamics, the LQR balance basin is very small, and the response is very sensitive to the outer-loop gains and switching times. — `spong1995` (partial feedback linearization section, conclusion). Simulation.
- **S31.** In every paired comparison found, the Acrobot was harder than the Pendubot. On the 2nd AI Olympics hardware, the four finalists swung up the Acrobot 10, 8, 1, and 0 times out of 10, and the Pendubot 10, 10, 7, and 2 times. — `wiebe2024ram` (Table 2), `burchard2025nmpc` (results), `alentev2025vimppi` (Tables II–III), `karydakis2026nmpc` (Figs. 1–2), `li2026nmpc` (Table VI), `wiebe2025aiolympics` (Section IV).
- **S32.** In simulation, Coulomb friction at the Acrobot's passive joint was the least tolerated quantity for the three highest-scoring Acrobot controllers: iLQR stab on M1 (1 of 21 values) and M2 (9 of 21), and PFL on M2 (1 of 21). The authors note that the Acrobot cannot directly compensate friction in the first joint. — `wiebe2024ram` (Table 2 and text).
- **S33.** An acados NMPC was weakest to the parameters of the passive joint, particularly friction, in both configurations. — `burchard2025nmpc` (results). Simulation, preprint.
- **S34.** A hardware NMPC allowed up to 5 mNm at the Acrobot's passive joint as friction compensation, and its authors state that this is currently needed for reliable Acrobot performance. — `karydakis2026nmpc` (Sections III and V). Preprint.
- **S35.** A 5 mNm passive-joint assist, comparable to the identified Coulomb friction (1.72 and 3.91 mNm), enabled hardware swing-up; it is prohibited in evaluation, so unassisted qualification is unproven. — `li2026nmpc` (Sections IV-C and IX). Preprint.
- **S36.** On the remotely driven Acrobot, the energy controller with E_r = 0 did not swing the arm close to the upright on hardware, and the switch to balancing never occurred; the authors attribute this to unmodeled friction. The 2005 paper attributes the simulation–experiment mismatch to friction and uncertain parameters. — `xin2012rda` (Section VI-A), `xin2005ifac` (Section 5).
- **S37.** The hardware results of the energy-law, benchmark, and NMPC papers relied on hand-set compensation:
  - an energy excess;
  - a constraint parameter chosen to overcome friction;
  - friction compensation on the motors;
  - a passive-joint torque, which the 2nd AI Olympics rules allowed up to 0.5 N m;
  - gains found by search in simulation.
  
  — `xin2012rda` (Section VI-B–C), `xin2005ifac`, `moranmacdonald2024vnhc` (Section V), `wiebe2024ram` (controller and experiment setup), `wiebe2025aiolympics` (Section II), `karydakis2026nmpc`, `li2026nmpc`. Bounded to these papers. The robust designs of S61–S63 estimated or compensated friction online instead (D15).
- **S38.** In 1995, Spong left robust and adaptive swing-up control open, and noted that inertia parameters enter nonlinearly after partial feedback linearization, so standard rigid-robot adaptive control does not apply directly. Karydakis et al. (2026) name online system identification as future work. — `spong1995` (conclusion), `karydakis2026nmpc` (Section V). Present Spong's statement as the 1995 position, not as the current state (D15, N21).
- **S39.** Over measurement delays of 0–0.04 s in simulation, the best Acrobot controller succeeded at 13 (M1) and 16 (M2) of 21 values; the measured hardware delay was 5–10 ms. Delay was the Pendubot's weakest criterion for an NMPC, good up to 0.025 s. — `wiebe2024ram` (Table 2, experiment setup), `burchard2025nmpc` (results).
- **S40.** NMPC swung up the direct-drive Acrobot on hardware: 100% without and 70% with torque disturbances over 10 episodes per scenario, with the passive-joint torque; and 74.61 s mean uptime over 16 × 300 s trials with the assist, cell dependent. — `karydakis2026nmpc` (Fig. 2), `li2026nmpc` (Table VI).
- **S41.** MPPI swung up the double pendulum in simulation under randomized disturbances, 20 runs per controller, using the competition's model without identification. — `alentev2025vimppi` (Section IV, Tables II–III, conclusion).
- **S42.** A base-parameter model identified on one cell (full-rollout RMSE 8.0°/10.9° on a held-out free swing) did not give unassisted swing-up. With the assist, the Acrobot scored about 150 s on two cells and zero on two others. — `li2026nmpc` (Sections III, VI, VII).
- **S43.** The direct-drive double-pendulum benchmark defines robustness as success under one-at-a-time variation of link parameters, friction, noise, torque response, and delay. — `wiebe2024ram` (robustness criteria), `burchard2025nmpc` (RealAIGym benchmark classes), `wiebe2025aiolympics` (Section II, six criteria including random perturbations).
- **S44.** In the remotely driven Acrobot, link 1 is passive and link 2 is driven by a base-mounted motor through a belt, so the torque acts on the absolute angle of link 2 (B = [1 1]^T in relative joint angles). — `xin2005ifac` (Section 2), `xin2012rda` (Section II).
- **S45.** With E_r = 0.5, about 3.3% of the potential-energy magnitude at the downward position, the remotely driven Acrobot swung up, switched to balancing at 13.8 s, and was balanced; E_r between 0.5 and 1.0 also worked. The model has no friction, the parameters come from drawings, and no trial counts are given. — `xin2012rda` (Sections V–VI).
- **S48.** In the 2nd AI Olympics (IROS 2024), all four finalists were reinforcement-learning controllers. On the hardware Acrobot, in 10 trials of 10 s per controller with unknown torque perturbations and up to 0.5 N m allowed at the passive joint:
  - MC-PILCO swung up 10 times, with a simulated robustness score of 0.24;
  - AR-EAPO 8 times, score 0.73;
  - HistorySAC once, score 0.75;
  - EvolSAC never, score 0.69.
  
  — `wiebe2025aiolympics` (Sections II, IV-A). Preprint.
- **S49.** Wiebe et al. attribute MC-PILCO's hardware result to training on data recorded from the real system, which captured effects missing from the simple model, and EvolSAC's failure to the simulation-reality gap. — `wiebe2025aiolympics` (Section IV-A). Present as the authors' explanation (D10).
- **S50.** In the competition's simulated robustness tests, all four Acrobot finalists were most sensitive to velocity noise. — `wiebe2025aiolympics` (Section IV-A). Preprint.
- **S51.** In simulation with Coulomb friction of 0.2 on both Acrobot joints:
  - IDA-PBC without friction compensation settled at q1 = 0.198, q2 = −0.489 rad;
  - compensating only the actuated joint gave 0.176 and −0.431 rad;
  - adaptive (I&I) estimation at both joints gave 0.018 and −0.036 rad, and the estimates converged to the true coefficients.
  
  The design adds a matching condition that is derived for each system, and experiments are future work. — `franco2021idapbc` (Sections 3, 5, 6). Accepted manuscript read.
- **S52.** On a physical servo-driven Acrobot, a virtual nonholonomic constraint injected energy and recovered from a stop and from pushes. Energy gain stopped below the level reached in simulation, which the authors attribute to unmodeled pivot friction and servo timing errors. The constraint parameter |I| = 10 was determined experimentally to overcome friction. The task is energy regulation, not balance, and no trial counts are given. — `moranmacdonald2024vnhc` (Sections V–VI). arXiv version read.
- **S55.** MC-PILCO alternates between learning a Gaussian-process model from recorded data, optimizing the policy on that model, and running the policy, so its model is updated between its learning iterations, not within a run of the final policy. The model is a Gaussian process with uncertainty, so "used as if exact" would be wrong. — `wiebe2025aiolympics` (Section III-A).
- **S61.** On a hardware Pendubot, an earlier energy-based swing-up and balance controller showed a limit cycle at the top because of friction, and in simulation it diverged. An energy-based robust swing-up with a nonlinear disturbance observer stabilized the hardware arm quickly, also under an external disturbance. The design uses a lemma that couples the uncertainties of the Pendubot's actuated and unactuated equations, so that estimating one compensates both. Representative runs; no trial counts. — `eom2015pendubot` (Lemma 1, Section V).
- **S62.** On one hardware Pendubot with dynamic friction and backlash, three friction-compensating swing-up controllers were compared, one run each. The signal-compensation method converged in 1.032 s, against 1.512 s and 1.418 s, with a final tracking error of 1.728°/1.944° against 9.792°/12.24° and 3.528°/5.112°. — `wei2022pendubot` (Section V, Tables I–II). Accepted manuscript read.
- **S63.** On a hardware Acrobot whose elbow is driven through a timing belt, one continuous optimal controller swung up and balanced the arm in about 2 s, with a nonlinear observer estimating Coulomb friction at the actuated joint. The identified Coulomb friction was 0.0728 at the actuated joint and 0.0004 at the passive joint. The controller works in a restricted region, and one experiment is reported. — `horibe2019acrobot` (Sections V–VIII, Appendix A). Accepted version read.
- **S64.** In simulation, a quadratic-stabilization controller captured and balanced the Acrobot where LQR failed, for a range of its design parameter; the authors state that the gain-tuning difficulty was ameliorated but not overcome. — `xin2001robust` (Sections 4–5).
- **S65.** Each robust design read is derived for one configuration and its structure:
  - a coupled-uncertainty lemma for the Pendubot (`eom2015pendubot`);
  - the Pendubot's passivity and a fitted linear model (`wei2022pendubot`);
  - matching conditions solved per system (`franco2021idapbc`);
  - a stable manifold computed for one Acrobot's parameters and valid in a restricted region (`horibe2019acrobot`).
  
  — method sections of these four papers.

### F3. MPPI and its rollout model

- **S1.** MPPI needs only forward rollouts of a model and no derivatives, so the rollout model can be analytic, a neural network, or a basis-function model without changing the optimizer. — `williams2017jgcd` (method), `williams2017icra` (non-affine dynamics, learned network), `williams2018tro` (two model classes).
- **S2.** With IT-MPC and a neural model, every failure on the dirt track was a clockwise lap at the 11 m/s target, where the model made the car understeer, and the trajectories failed the same way. — `williams2018tro` (results, Fig. 12).
- **S3.** Retraining the learned model on newly collected data did not noticeably improve lap times. — `williams2017icra` (hardware results).
- **S4.** With randomized parameters, nominal MPPI succeeded in 64/100 cart-pole and 10/100 quadrotor runs against 100/100 for an MPPI with the true parameters; over four simulated legged tasks, 25.5% against 98.5%. — `vahs2026prmippi` (Table I), `jung2026lla` (Table I). Simulation.
- **S5.** Replacing the explicit integrator in the MPPI rollouts by a variational integrator raised simulated Acrobot uptime from 27.24±3.35 s to 38.6±2.51 s. — `alentev2025vimppi` (Table III). Simulation, 20 runs per controller. Preprint.
- **S6.** The MPPI foundation papers show swing-up only for a simulated cart-pole; their hardware is ground vehicles. — `williams2017icra`, `williams2017jgcd`, `williams2018tro`.
- **S7.** A nine-quadrotor case with 144 states and 40 inputs was not real time on the authors' hardware. — `williams2017jgcd` (conclusion).
- **S57.** Nominal MPPI swung up a hardware Furuta pendulum. The dSPACE DS1104 board sampled 40 trajectories every 75 ms, and simulation needed at least 30. On hardware an LQR was required for balance: the authors give as reasons the 40 samples and unmodeled effects. The time to reach the LQR region was 1.18 s and 2.76 s on hardware, against 0.92 s and 2.11 s in simulation. One representative run per setting. — `homburger2022furuta` (Sections IV, VII, Table III).
- **S58.** Homburger et al. treat unmodeled effects as torque noise injected into the sampler, and name a neural-network model that includes the encoder cable's restoring force as future work. — `homburger2022furuta` (Sections III-D, VIII).
- **S59.** In hardware MPPI swing-up of a rotary pendulum at 60 Hz on an RTX 5090, 10 trials per model:
  - two neural rollout models needed more than 1/60 s per step, and their controllers did not work;
  - Euler rollouts were fast but inaccurate, and control was worse than with RK4;
  - a multi-step physics-informed network matched RK4's control at close to Euler's computation time.
  
  The networks were trained on the nominal ODE, not on hardware data. — `nambu2026msdpinn` (Section VI).
- **S60.** A GPU sampling-based MPC swung up a hardware cart-pole and planned through wall collisions included in its model. The result depended on the wall position and the restitution coefficient, and no trial counts are given. — `nakatani2019mcmpc` (Section 4). Peripheral.

### F4. Robust MPPI that keeps the nominal model

- **S8.** CVaR-MPPI, risk-adaptive path integral control, residual-conservative MPPI, covariance-adaptive MPPI, Biased-MPPI, RMPPI, CCS Tube-MPPI, Shield-MPPI, and L1-MPPI all roll out the nominal model. They act in the cost, the sampling distribution, feedback in the sampler, or on the command, and none represents a physical parameter inside the rollouts. — `yin2023cvar`, `yoon2023risk`, `yoon2026rcmppi`, `yoon2026covmppi`, `trevisan2024biased`, `gandhi2021rmppi`, `balci2022tube`, `yin2023shield`, `pravitra2020l1` (method sections).
- **S9.** On a 1/28-scale car over 10 laps per controller, CVaR-MPPI cut collisions from 20.3 to 9.0 per lap, with mean lap time 7.38 s against 7.11 s. An overly strict CVaR constraint worsened overall performance. — `yin2023cvar` (Table I, Section V).
- **S10.** On the AutoRally hardware, about 15 laps per controller, RMPPI reached a higher top speed but not a shorter lap (31.07±0.33 s against 30.67±0.53 s for MPPI), and it used a different cost from the baselines. — `gandhi2021rmppi` (Table I, Section V).
- **S11.** In AutoRally simulation with 10^4 samples and a poor cost, crash rates were 0.46 (MPPI), 0.15 (CVaR-MPPI), and 0.02 (Shield-MPPI). On hardware, Shield-MPPI with 20 CPU samples reached 6.99 m/s maximum and 4.61 m/s average speed, against 6.31 and 4.30 m/s for MPPI with 10^4 GPU samples, with no collisions observed; the lap count is not stated. — `yin2023shield` (Tables I–II).
- **S12.** Yoon et al. adapt the risk level and the noise strength of risk-sensitive path integral control by reinforcement learning, with a nominal model, in simulation. Over 20 episodes with a terminal cost of −100 at the goal and 100 at a collision, their controller averaged −65.5±81.5 on the ground vehicle. The best of six fixed settings averaged −58.3±85.6, and the other five were worse (−35.8, 6.3, 65.6, 123.8, 125.7). On the aerial vehicle the best fixed setting (−99.6±0.4) matched the adaptive controller (−99.5±0.8). — `yoon2023risk` (Table I). Corrected 1 Nov 2026; the first version compared with the two worst settings only (N27).
- **S13.** Biased-MPPI changes the sampling distribution and not the plant model. Over 50 simulated runs it cut collisions from 16 to 0 at 50 samples and from 5 to 0 at 1000 samples; its braking bias makes motion slightly slower. — `trevisan2024biased` (Table II, Fig. 7).
- **S14.** RMPPI's bound on free-energy growth depends on the cost slope, the stiffness of the dynamics, and the tracker's convergence rate. With iLQG the bound was far above the observed growth; with a CCM tracker it was tight but not real time. — `gandhi2021rmppi` (Section IV, Fig. 1).
- **S15.** Unless a large disturbance occurs, RMPPI and Tube-MPPI select the real state and behave like MPPI. Shield-MPPI repairs the command only when it is unsafe. — `gandhi2021rmppi` (Section V), `yin2023shield` (method).
- **S16.** CCS Tube-MPPI is derived for linear stochastic systems and shown numerically on a double integrator. Shield-MPPI requires a barrier function for the task. — `balci2022tube` (Section VI), `yin2023shield` (method, conclusion).
- **S17.** Direct comparisons between robust variants are few: Shield-MPPI against CVaR-MPPI in one simulation table, RMPPI against Tube-MPPI and MPPI, and a fixed-prior robust MPPI against an updated belief. — `yin2023shield` (Table I), `gandhi2021rmppi` (Table I), `vahs2026prmippi` (Table I).
- **S18.** The L1 law in L1-MPPI compensates only the matched part of the uncertainty. The unmatched part, which arises because a multirotor produces thrust only along its body z-axis, is left to the baseline controller. — `pravitra2020l1` (Section VI).
- **S19.** In simulation, 15 runs per case, the vehicle failed without L1 and succeeded with it for +50% mass, a 0.1 Nm moment, and −40% thrust; both succeeded with the known model and with doubled inertia. — `pravitra2020l1` (Table II). Flight tests are future work.
- **S53.** Residual-conservative MPPI keeps the nominal model and uses the filtered prediction residual to tighten constraints, raise the safety penalty, contract exploration, and raise the temperature. In simulation, 50 paired-seed trials, on a fully actuated, horizontal two-link arm with mass error, actuator lag of 0.15 s, saturation, and noise, success rose from 0.56 to 0.96 against vanilla MPPI. — `yoon2026rcmppi` (Sections III–VII). Preprint.
- **S54.** Covariance-adaptive MPPI estimates a spatially varying disturbance covariance online and samples with it; the model stays nominal. Over 20 simulated episodes it reached the goal 6 times against 4 for a fixed covariance (double integrator) and 16 against 15 (bicycle). The authors note that table entries change between CPU and GPU execution. — `yoon2026covmppi` (Sections III, V). Preprint.

### F5. MPPI with an estimate of the error in the rollouts

- **S20.** Zhang et al. argue that feedforward compensation assumes matched disturbances, and put the disturbance estimate into the rollouts to handle mismatched ones. Against plain MPPI only, in AirSim with 20 runs per scenario, mean RMSE fell by 8.0, 17.7, 6.17, and 12.9%. — `zhang2025da` (Sections I–II, IV).
- **S21.** In simulated legged tasks:
  - a lumped-disturbance observer succeeded in 49/50 asymmetric-payload trials and 0/50 slope-and-friction and leg-lock trials;
  - continuous parameter estimation succeeded in 50/50 slope-and-friction and 24/50 payload trials;
  - selection from a model bank succeeded in 46–50/50 on all four tasks.
  
  — `jung2026lla` (Table I, Fig. 5). Preprint.
- **S22.** On the simulated quadrotor, success was 100/100 with a particle belief, 97 with a UKF belief, 78 with a Gaussian-process residual model, 74 with a fixed prior, and 10 with the nominal model. — `vahs2026prmippi` (Table I).
- **S23.** A robust MPPI that keeps sampling the fixed prior was overly conservative on the cart-pole (RMSE 5.57 against 0.59, with equal success) and failed 26 of 100 quadrotor runs. The authors frame static randomization as conservative when broad and brittle when narrow. — `vahs2026prmippi` (Table I, Section I).
- **S24.** The safety guarantee of PRMPPI holds only if parameters are sampled from the true posterior. With finitely many particles it may be conservative or occasionally violated. The cart-pole task is stabilization with the pole upright, and the hardware flights are not counted. — `vahs2026prmippi` (Remark 1, Section IV).
- **S25.** Parameter accuracy was lower on the cart-pole, which the authors suggest "could be because the pendulum mass becomes unobservable in the upright pole position". — `vahs2026prmippi` (Section IV-A3). Quote the hedge.
- **S26.** Candidate models become indistinguishable when the motion does not excite the uncertainty, and LLA-MPPI keeps the current model behind a switching margin. — `jung2026lla` (Sections I–III, conclusion).
- **S27.** Hardware results in this group are single runs or uncounted (Go2, Crazyflie), per-task (peeling), or per-trajectory (snake robot). — `jung2026lla` (Fig. 1), `vahs2026prmippi` (Section IV-B), `hou2022olmppi` (Table 1), `du2026ekf` (Table 2).
- **S28.** After dual-EKF identification, the parameters were retuned by hand because of hysteresis, and MPPI was not uniformly better than LQR (rectangle pitch 2.65 against 2.54 deg). — `du2026ekf` (identification section, Table 2).
- **S29.** Per-step compute was reported on desktop or laptop GPUs: 9.2–11.4 ms on an RTX 5090, about 15–18 ms on an RTX 2080 Ti, and a 50 Hz loop on a laptop RTX 3060. — `vahs2026prmippi` (Table III), `jung2026lla` (Table I), `zhang2025da` (Section IV).

### Search-bounded statements

- **S46.** Allowed wording only (revised 1 Nov 2026): "To the author's knowledge, the searches described in Section 2.1 found no evaluation of a robust or adaptive MPPI variant on the swing-up of an arm with a passive joint. For the remotely driven Acrobot they found no predictive swing-up controller and no swing-up controller that estimates the model error online; its hardware swing-up used an energy law with a hand-tuned energy excess." — `adaptive_robust_mppi_systematic_review.md` (12 Oct, Phase D), `search_2026-11-01.md` (A and B4 queries), `xin2012rda`. Do not drop "to the author's knowledge" or the reference to the searches.
- **S47.** Hardware trial counts in the robust and adaptive MPPI papers are at most about 15 laps per controller, or not stated. In the swing-up papers they are 10 episodes per scenario, 10 trials per controller, and 16 trials per configuration. — `gandhi2021rmppi`, `yin2023cvar`, `yin2023shield`, `vahs2026prmippi`, `jung2026lla`, `karydakis2026nmpc`, `wiebe2025aiolympics`, `li2026nmpc`.
- **S56.** Seven of the eight remotely driven Acrobot records returned by the 1 Nov search are by Xin and co-authors:
  - energy-based swing-up (2005, 2012);
  - posture control by approximate linearization (2005);
  - local stabilization in simulation (2013, 2015);
  - a book and its chapter (2014).
  
  By title and abstract, none of them is a predictive swing-up controller or estimates the model error online. — `search_2026-11-01.md` (query B4). Only the two energy papers were read in full.

## Not supported

Each entry gives the sentence, why it fails, and where it came from.

- **N1.** "Robust MPPI has not been applied to underactuated robots." Quadrotors, a quadrotor with a swinging payload, a legged robot, cars, and a simulated cart-pole are underactuated. Narrow it to the swing-up of an arm with a passive joint.
- **N2.** "Vahs et al. use a fully actuated multirotor." The quadrotor with a cable-suspended payload is underactuated. *Source: old evidence row, fixed.*
- **N3.** "Gandhi et al. validated RMPPI only in simulation." They report AutoRally hardware, about 15 laps per controller. *Source: `robust_adaptive_mppi_for_hardware.md`. The proposal's "validate the bound in simulation" is incomplete in the same way.*
- **N4.** "RMPPI handled disturbances better than both baselines on hardware." Its laps were not shorter, the costs differed, and the baselines' failures were not counted. *Source: old evidence row, fixed.*
- **N5.** "With one motor and two joints, the tracker cannot correct every state error." No paper here tests RMPPI on an arm, and TVLQR does stabilize Acrobot swing-up trajectories locally (`wiebe2024ram`). What is supported: S14 and S18. *Source: `docs/research-proposal.tex`, State-of-the-Art.*
- **N6.** "Estimates inside the rollouts outperform outer-loop compensation." No head-to-head comparison exists. Zhang et al. compare only with plain MPPI.
- **N7.** "A lumped disturbance estimate is enough", or its opposite, "a disturbance observer is inferior". Jung et al. show that it depends on the task (S21).
- **N8.** "Updating the uncertainty always beats keeping it fixed." Shown for constant parameters in simulation and one hardware task. On the cart-pole the success rates were equal.
- **N9.** "MPPI has swung up an Acrobot on hardware." VIMPPI is simulation. *Source: the proposal's "MPPI swing-up has been reported for the direct-drive double pendulum" needs "in simulation".*
- **N10.** "Karydakis et al. swung up the Acrobot reliably on hardware without help." They used a 5 mNm passive-joint torque, and success under disturbances was 70%.
- **N11.** "Xin and Yamasaki's theoretically sufficient controller swung up the arm on hardware." With E_r = 0 it did not; success needed E_r > 0. *Source: old evidence row, fixed.*
- **N12.** "Wiebe et al. demonstrated full Acrobot swing-up and balance on hardware." In the 2024 paper, the Acrobot swing-up was tracked except the final phase, and balance was shown separately; the full sequence was on the Pendubot. The 2025 competition paper does report hardware Acrobot swing-ups (S48); cite that paper for them. *Source: old evidence row, fixed.*
- **N13.** "A better identified model gives better swing-up." Contradicted or unsupported by `li2026nmpc`, `williams2017icra`, and `du2026ekf`. HistorySAC also fitted its simulator to hardware data and swung up the Acrobot once in 10 trials (`wiebe2025aiolympics`).
- **N14.** "CVaR-MPPI makes MPPI robust to model error." It weights the tail of costs computed with the nominal model plus injected noise, and was tested against noise and obstacles.
- **N15.** "Shield-MPPI is robust to parameter error." It was tested against track disturbances with a model calibrated on the undisturbed track.
- **N16.** "Du et al. sample the EKF covariance inside the rollouts." Not stated.
- **N17.** "Li et al. show that the identified model does not transfer across cells." The authors say transfer is unverified because model provenance is missing. Only the per-cell scores are supported.
- **N18.** "The limitation of PRMPPI is compute." The authors state belief mismatch and the coupling of parameter and state estimation. *Source: old evidence row, fixed.*
- **N19.** "Shield-MPPI is 10.78% faster on average." That figure is the maximum-speed ratio; the average speeds were 4.61 against 4.30 m/s.
- **N20.** "NMPC swung up the Acrobot with over 90% success." The 90% is the mean over both systems and both scenarios. The Acrobot with disturbances reached 70%.
- **N21.** "Robust or adaptive swing-up control of underactuated arms is an open problem", or "no swing-up controller estimates friction online". Several designs estimate or compensate friction online:
  - Franco, at both Acrobot joints, in simulation (S51);
  - Eom and Chwa, and Wei et al., on hardware Pendubots (S61, S62);
  - Horibe and Sakamoto, at the actuated joint of a hardware Acrobot (S63).
  
  Narrow the statement to predictive, sampling-based control (S46). *Source: G5 note of the first pass, which bounded it to predictive papers.*
- **N22.** "MPPI has never swung up a pendulum on hardware." Homburger et al. (Furuta pendulum, S57) and Nambu and Hosoe (rotary pendulum, S59) did, with nominal models. Nakatani and Date did with another sampling-based MPC (cart-pole, S60). N9 still holds for the Acrobot and the double pendulum.
- **N26.** "Friction at the passive joint is always the dominant friction." On Horibe and Sakamoto's belt-transmission Acrobot, the identified Coulomb friction was 0.0728 at the actuated joint and 0.0004 at the passive joint (S63). Where friction matters depends on the mechanism (D7).
- **N27.** "Yoon et al.'s adaptive controller beat fixed settings." It matched the best of six fixed settings: −65.5±81.5 against −58.3±85.6 on the ground vehicle, and −99.5±0.8 against −99.6±0.4 on the aerial vehicle (S12). It beat the average setting, which is the case where the right setting is not known in advance. *Source: the first version of S12, the evidence row, and the F4 table, which quoted the two worst fixed settings only.*
- **N23.** "A controller that is robust in simulation will be robust on hardware." On the 2nd AI Olympics Acrobot, the highest simulated robustness score (0.75) went with 1 of 10 hardware swing-ups and the lowest (0.24) with 10 of 10 (S48).
- **N24.** "Yoon and Kim tested robust MPPI on an underactuated arm." Their two-link arm has torque at both joints and moves in a horizontal plane (S53).
- **N25.** "Adaptive MPPI" as a synonym for model adaptation. In `yoon2023risk`, `yoon2026rcmppi`, `yoon2026covmppi`, and `pravitra2020l1`, "adaptive" refers to the risk level, conservatism, the sampling covariance, or a command correction; the rollout model stays nominal within a trial (S8). Also not supported: "covariance adaptation clearly beats a fixed covariance in closed loop" (6 against 4 and 16 against 15 goals over 20 episodes, platform sensitive; S54).

## Do not claim

These may be true, but a review cannot assert them.

- **D1.** Any "first" or "only" claim. Use the bounded wording of S46.
- **D2.** A new generic adaptive-robust or parameter-robust MPPI as the contribution. `vahs2026prmippi` occupies it.
- **D3.** That online model selection followed by MPPI is new (`jung2026lla`, and the racing work it cites).
- **D4.** The first belt-driven Acrobot swing-up (`xin2012rda`), or the first predictive swing-up of the double pendulum (`burchard2025nmpc`, `karydakis2026nmpc`, `li2026nmpc`, `alentev2025vimppi`).
- **D5.** Numbers from figures that were not transcribed, such as Burchard's Fig. 1 bars or the per-criterion bars of Wiebe et al. (2025), Fig. 6. See `figures_to_reopen.md`.
- **D6.** Any property of the thesis rig as a literature fact: its delay, belt efficiency, friction values, or cable limits. These belong to Chapters 3–4.
- **D7.** That passive-joint friction dominates on the belt rig. The literature shows it for direct-drive Acrobots and a servo-driven one, and qualitatively for Xin's arm. State it as what the literature suggests, then measure it.
- **D8.** That a particular variant (scenario set, disturbance observer, particle belief, model bank) is the right choice. The review shows that the representation must fit the error (S21, S22); the choice belongs to Chapter 3.
- **D9.** That Wiebe's categories are the standard for all of underactuated robotics. They are the protocol of this benchmark family.
- **D10.** Causal explanations beyond the authors' own, for example why the Acrobot is harder or why MC-PILCO won on hardware. Quote the attributions of VIMPPI, Wiebe et al., and Moran-MacDonald et al. as theirs.
- **D11.** Peer-reviewed status for the preprints:
  - `jung2026lla`, `alentev2025vimppi`;
  - `burchard2025nmpc`, `karydakis2026nmpc`, `li2026nmpc`;
  - `wiebe2025aiolympics`, `yoon2026rcmppi`, `yoon2026covmppi`.
- **D12.** That delay is the limiting factor on belt drives. No paper here measured a belt's delay.
- **D13.** That RMPPI's or Shield-MPPI's guarantees hold, or fail, for an underactuated arm. Untested.
- **D14.** Anything about the method or results of a paper that was not read in full. This covers the remaining rows of the "Needs PDF" table in `search_2026-11-01.md`, and Gautier and Khalil (1990, 1992):
  - Araki et al.; Moore and Tedrake;
  - Liu and Xin; Xin and Liu (2013, 2014);
  - Chen et al.; Kim et al. (DV-MPPI); Turcato et al. (IFAC 2025).
  
  Their existence may be mentioned only as a search result.
- **D15.** That hand-set compensation is the norm in underactuated swing-up in general. Robust and adaptive designs exist outside predictive control (S51, S61–S63, N21). S37 is bounded to the papers listed there.
- **D16.** That a learned model, MC-PILCO, or reinforcement learning would win on the belt rig. The evidence is one competition edition, four controllers, and 10 trials each, on a direct-drive arm.
- **D17.** That the remotely driven Acrobot has no robust controller of any kind. The B4 screening was by title and abstract, and Xin's energy excess is itself a robustness margin. Use only the bounded wording of S46 and S56.
- **D18.** That robust swing-up designs outside predictive control are, in general, "plant-specific" or "need a derivation per configuration". It is shown for the four designs read (S65). Write it about those papers, not about the field.
- **D19.** That MPPI cannot balance an underactuated arm on hardware. Homburger et al. needed an LQR for balance with 40 samples on a DSP board (S57). Nambu and Hosoe balanced with MPPI alone on a desktop GPU (S59).
- **D20.** That Horibe and Sakamoto's arm is a remotely driven Acrobot because it has a belt. Its motor rides on link 1 and the torque acts on the relative elbow angle (S63, S44).
