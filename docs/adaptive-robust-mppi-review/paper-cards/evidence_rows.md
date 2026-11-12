# Evidence rows for the literature set

Notes for later Chapter 2 writing. Not thesis prose. One block per paper, in the order a review section would use them.

Two sources, stated on each block:

- **PDF read for this file** means the result numbers were taken from `docs/literature-pdfs/` on 1 Nov 2026.
- **Card, PDF re-checked** means the block started from `paper-cards/01`–`11` and `study/15MIN_READS.md`. The method, results, and limitation sections of the PDF were then re-read on 1 Nov 2026, and the block was corrected where the card was wrong or incomplete. The corrections are listed under "Not supported" in [`../lr-synthesis/claim_log.md`](../lr-synthesis/claim_log.md).

A field left as "not stated" was not in the notes used for that block. Do not fill it from memory.

Spong (1995) is included below. His PDF is `docs/literature-pdfs/spong1995acrobot.pdf`.

Five blocks come from the targeted search of 1 Nov 2026 (`../lr-synthesis/search_2026-11-01.md`): `yoon2026rcmppi`, `yoon2026covmppi`, `wiebe2025aiolympics`, `franco2021idapbc`, and `moranmacdonald2024vnhc`. Their PDFs were read in full on that date. Candidates found by the same search whose PDF is not available have no block; they are listed in the search record as "needs PDF".

Figures that still hold numbers or shapes not copied into these blocks are listed in [figures_to_reopen.md](figures_to_reopen.md). Open the PDF page before using that information in the thesis.

## gandhi2021rmppi

- **Cite key:** `gandhi2021rmppi`. Gandhi, Vlahov, Gibson, Williams, Theodorou. RA-L, 2021. DOI 10.1109/LRA.2021.3057563. Source: card `02`, PDF re-checked (Sections IV–V, Fig. 1, Table I).
- **What it changes:** Robustness without learning a parameter. Dual state, real and nominal. The importance sampler rolls out the closed loop with an ancillary tracker (iLQG, or a controller from a control contraction metric, CCM). The next nominal state is chosen so a free-energy estimate stays under a threshold.
- **Plant:** Simulation of a linear double integrator and of a nonlinear system, with control-channel noise 100 and 150 times the variance the controller expects. The 1/5-scale AutoRally car in Gazebo and on hardware, with a neural-network dynamics model.
- **Uncertainty:** Disturbances that push the real state to where the sampler is no longer valid. Not a parameter posterior.
- **Baseline:** MPPI and Tube-MPPI.
- **Result:** The bound on free-energy growth depends on the cost slope, the stiffness of the dynamics, and the convergence rate of the tracker. With iLQG the bound was far above the observed growth and, in their words, not very useful. With CCM it was tight, but the CCM tracker ran on the CPU only and not in real time (Fig. 1). Hardware, about 15 laps per controller (Table I): RMPPI reached a higher top speed (10.31 m/s against a 9 m/s target), but its mean lap time of 31.07±0.33 s was not shorter than MPPI's 30.67±0.53 s or Tube-MPPI's 31.21±0.43 s, because it drove a longer line. On hardware RMPPI used a "robust" cost and the baselines used the standard cost. Failures of MPPI and Tube-MPPI were "observed during tuning" and are not counted.
- **Limit they state:** Unless a large disturbance occurs, RMPPI and Tube-MPPI select the real state and behave like MPPI. The CCM tracker is not real time.
- **Use in the thesis:** The robust-without-learning baseline with a tracker. Its guarantee is only as informative as the tracker's convergence on the plant. Not tested on an underactuated arm.

## yin2023cvar

- **Cite key:** `yin2023cvar`. Yin, Zhang, Tsiotras. ICRA, 2023. DOI 10.1109/ICRA48891.2023.10161100. Source: card `06`, PDF re-checked (Section V, Table I, Fig. 5).
- **What it changes:** The cost. Conditional value-at-risk replaces the average cost, so the bad tail is penalized. The dynamics stay nominal. No parameter learning.
- **Plant:** Simulated aggressive racing among obstacles, 100 laps per data point. Hardware: a 1/28-scale race car tracked by ten OptiTrack cameras on the same track layout. About 80 Hz on a GPU.
- **Uncertainty:** Risk over the costs of noisy rollouts of the nominal model. Not a physical parameter.
- **Baseline:** Standard MPPI.
- **Result:** Hardware, 10 laps per controller (Table I): 20.3 collisions per lap for MPPI and 9.0 for RA-MPPI (55.7% fewer), with mean lap times of 7.11 s and 7.38 s. In simulation, collisions fell by at least 50% for each of three noise types.
- **Limit they state:** An overly strict CVaR constraint worsens overall performance, which they attribute to CVaR being time-inconsistent. A risk measure is not an identified delay or friction.
- **Use in the thesis:** Risk-sensitive MPPI. Do not merge with Yoon, who adapts the risk schedule by reinforcement learning.

## yin2023shield

- **Cite key:** `yin2023shield`. Yin, Dawson, Fan, Tsiotras. RA-L, 2023. DOI 10.1109/LRA.2023.3315211. Source: card `05`, PDF (arXiv v1) re-checked (Section VI, Tables I–II).
- **What it changes:** The applied command. A discrete control barrier function enters the MPPI cost, and a second layer repairs the output command by a local gradient step when it is unsafe. Rollouts stay on the nominal model.
- **Plant:** The 1/5-scale AutoRally car, in simulation and on hardware.
- **Uncertainty:** Unmodeled external disturbances on the track. The hardware model was calibrated on the undisturbed track. Not a parameter belief.
- **Baseline:** MPPI, RA-MPPI (the CVaR controller above), PT-MPPI, and a chance-constrained stochastic MPC (CS-SMPC).
- **Result:** Simulation with 10^4 samples for every MPPI variant and a deliberately poor cost (Table I): crash rate 0.02 (Shield-MPPI), 0.08 (CS-SMPC), 0.15 (RA-MPPI), 0.31 (PT-MPPI), 0.46 (MPPI). Hardware on the disturbed track (Table II): with 20 CPU samples at about 220 Hz, Shield-MPPI reached a maximum speed of 6.99 m/s and an average of 4.61 m/s, against 6.31 m/s and 4.30 m/s for MPPI with 10^4 GPU samples at about 150 Hz. The paper's "10.78% speed improvement with 0.2% of the samples" is the maximum-speed ratio. "No collisions" were observed. The number of laps is not stated. The introduction summarizes the experiments as about 10–15 percent faster with under 0.5 percent of the samples.
- **Limit they state:** The shield needs a barrier function for the task. Future work names learned certificates.
- **Use in the thesis:** A safety filter on the command and a way to cut the sample count. It acts through the actuators. Not channel identification.

## balci2022tube

- **Cite key:** `balci2022tube`. Balci, Bakolas, Vlahov, Theodorou. ACC, 2022. DOI 10.23919/ACC53348.2022.9867864. Source: card `07`, PDF (arXiv v2) re-checked (Section VI and the closing section).
- **What it changes:** After MPPI proposes a trajectory, constrained covariance steering shapes the mean and covariance and enforces chance constraints. Aimed at stochastic linear systems.
- **Plant:** Numerical experiments only: a double integrator with an Euler step of 0.05 s and white noise, on an obstacle-avoidance problem and a circular track.
- **Uncertainty:** State covariance. Not a physical parameter.
- **Baseline:** Standard MPPI and Tube-MPPI.
- **Result:** Safer than both baselines against stochastic disturbances and against poorly designed costs, in those simulations.
- **Limit they state:** Linear stochastic systems. Uncertain nonlinear systems are future work.
- **Use in the thesis:** The tube family. Unlikely as the swing-up method.

## pravitra2020l1

- **Cite key:** `pravitra2020l1`. Pravitra, Ackerman, Cao, Hovakimyan, Theodorou. IROS, 2020. DOI 10.1109/IROS45743.2020.9341154. Source: card `03` and the L1 study note, which transcribed Table II from the PDF. Section VI and the conclusion re-checked.
- **What it changes:** Nothing inside the rollouts. MPPI still uses the nominal model. After planning, a geometric baseline plus an L1 law adds a compensation so the vehicle tracks that nominal model. The L1 law compensates only the matched part of the estimated uncertainty, within the bandwidth of a low-pass filter. The unmatched part arises because a multirotor produces thrust only along its body z-axis. It is estimated to improve the state predictor and is left to the baseline controller to cancel indirectly.
- **Plant:** Multirotor racing in the FlightGoggles simulator. The paper names flight tests as future work.
- **Uncertainty:** Lumped force and moment error, split into matched and unmatched parts. Not a structured delay or friction parameter.
- **Baseline:** The same MPPI plus geometric baseline, with L1 off.
- **Result:** Fifteen runs per case. Table II: with the known model, both succeed. Mass increased by 50 percent: L1 off fails, L1 on succeeds. Inertia doubled on every axis: both succeed. A constant 0.1 Nm nose-up moment: L1 off fails, L1 on succeeds. Thrust authority reduced by 40 percent: L1 off fails, L1 on succeeds. Figure 6 shows lap time only when all 15 runs succeed, and L1 shortens that time.
- **Limit they state:** Simulation only. Future work names flight testing, a detailed robustness analysis, and control limits. The sampler never sees the adapted compensation.
- **Use in the thesis:** The outer-loop pattern. A possible cheap baseline, not belt-parameter identification. On an arm with a passive joint, an error at that joint is unmatched, so this pattern cannot cancel it directly.

## zhang2025da

- **Cite key:** `zhang2025da`. Zhang, Su, Yang, Li. IROS, 2025. DOI 10.1109/IROS60139.2025.11246842. Source: card `04`, PDF re-checked (Sections I–II and IV, Tables I–III).
- **What it changes:** An extended high-order sliding-mode observer estimates a lumped disturbance. That estimate is inserted into the rollout dynamics and held constant over the horizon. Sampling, cost, and weights stay as in nominal MPPI. The authors argue that feedforward compensation, including L1-MPPI, assumes matched disturbances, and that putting the estimate into the rollouts handles mismatched ones.
- **Plant:** Quadrotor tracking in AirSim with a Crazyflie model whose nominal mass, inertia, and rotor coefficients differ slightly from the simulated ones (Table I). MPPI runs at 50 Hz and the observer at 200 Hz on a laptop RTX 3060.
- **Uncertainty:** One disturbance estimate. Not a parameter posterior.
- **Baseline:** MPPI without the observer. L1-MPPI is criticized in the related work but not run.
- **Result:** Twenty runs in each of four scenarios. Mean RMSE lower by 8.0, 17.7, 6.17, and 12.9 percent, and its spread lower by 11.5, 26.0, 10.4, and 9.2 percent. Simulation only.
- **Limit they state:** No hardware. No actuator delay or belt. The estimate is a disturbance, not a physical-parameter belief.
- **Use in the thesis:** The pattern "put an estimate inside the model." Middle ground before a particle belief.

## jung2026lla

- **Cite key:** `jung2026lla`. Jung, AL-Sunni, Alvarez-Padilla, Manchester, Liu, Dolan. arXiv:2610.10465, 2026. Preprint. Source: card `08`, PDF re-checked (Table I, Figs. 1, 4–5, conclusion).
- **What it changes:** A bank of contact simulators is scored on recent motion. MPPI then plans on the single selected model. A switching margin keeps the current model when intermittent excitation makes the hypotheses hard to tell apart.
- **Plant:** Simulated whole-body locomotion of a Unitree Go2 in MuJoCo, four tasks. Hardware on a Go2: mass added to a pushed box, a 2.3 kg payload added on one side mid-walk, and the rear-left leg disabled mid-walk.
- **Uncertainty:** A finite list of physical and structural hypotheses. After selection, one model. Not a particle cloud inside every sample.
- **Baseline:** Nominal MPPI; a disturbance-observer MPPI (DOB) that estimates a lumped generalized force from the inverse-dynamics residual; continuous parameter estimation (CPE); an oracle MPPI with the true model; and domain-randomized PPO.
- **Result:** Simulation, four tasks with 50 trials each (Table I): success 25.5% (MPPI), 42.5% (DOB), 74.0% (CPE), 97.5% (LLA-MPPI), 98.5% (oracle). Falls 65.3%, 33.3%, 21.3%, 0.0%, 0.0%. Successes out of 50 per task (Fig. 5): slope and friction, MPPI 2, DOB 0, CPE 50, LLA 50; leg lock, 0, 0, 31, 46 (oracle 47); asymmetric payload, 1, 49, 24, 50; box push, 48, 36, 43, 49. Solve time about 15–18 ms on an i9 with an RTX 2080 Ti. Hardware (Fig. 1): LLA-MPPI delivered the box in about 74 s against 166 s for nominal MPPI. With the side payload and with the disabled leg, only LLA-MPPI reached the goal. The figure shows single runs. A repeated-trial count is not given.
- **Limit they state:** The bank is fixed at design time. Models must be distinguishable from recent motion, and become indistinguishable when the motion does not excite the uncertainty. Not a belt-driven arm. Planning over several candidates at once is their stated future work.
- **Use in the thesis:** Select-then-plan. The closest pattern to a small model list, on a different plant.

## vahs2026prmippi

- **Cite key:** `vahs2026prmippi`. Vahs, Choi, Schmid, Tumova, Fan. RA-L, 2026. DOI 10.1109/LRA.2026.3662531. Source: card `01`, PDF (arXiv:2601.02948v1) re-checked (Section IV, Tables I–III, Remark 1).
- **What it changes:** A particle belief over physical parameters is updated online by Stein variational gradient descent. Parameter samples enter the rollouts and a conformal safety check. A performance trajectory and a robust backup are optimized together. If the performance trajectory fails the check, the backup command is applied.
- **Plant:** Simulation in safe-control-gym, 100 simulations of 3 runs each. Cart-pole: drive the cart to the origin with the pole upright, which is stabilization and not swing-up, with masses randomized by ±10%. Quadrotor: circle tracking with constraints, parameters randomized by up to 50%. Hardware: a Crazyflie 2.1 brushless (41.1 g) with a 23 g cable-suspended payload, Lighthouse positioning, a 1.5 m square among three obstacles, at 30 Hz. The quadrotor with a swinging payload is an underactuated system.
- **Uncertainty:** Payload length L = 0.52 m, treated as unknown with prior U(0.3, 0.9) m. In a second setting, also two damping coefficients. The belief concentrates.
- **Baseline:** An oracle MPPI with the true parameters (10^5 rollouts), nominal MPPI, robust MPPI that keeps sampling the fixed prior, PRMPPI with a UKF belief, and a Gaussian-process MPC. All but the oracle use 10^4 rollouts. PRMPPI uses 500 samples each for the nominal and the robust optimization.
- **Result:** Table I, cart-pole: RMSE 0.59 (PRMPPI), 0.60 (UKF), 0.73 (GPMPC), 1.37 (nominal), 5.57 (fixed prior), against 0.56 for the oracle. Success 100/100 for every controller except nominal MPPI, at 64/100. Quadrotor: success 100/100 (PRMPPI), 97 (UKF), 78 (GPMPC), 74 (fixed prior), 10 (nominal), with RMSE 0.17 against 0.15 for the oracle. Parameter accuracy was lower on the cart-pole, which "could be because the pendulum mass becomes unobservable in the upright pole position." The robust backup raised success from 97 to 100 when obstacles are fully observed, and from 86 to 95 when they are revealed late (Table II). One step took 9.2–11.4 ms on an RTX 5090 desktop (Table III). Hardware: no collisions observed; the controller fell back to the robust trajectory near the hardest obstacle. The number of flights is not stated.
- **Limit they state:** The safety guarantee holds only if parameters are sampled from the true posterior. With finitely many particles it may be conservative or occasionally violated (Remark 1). Future work: this belief mismatch, and the coupling of parameter and state estimation. Not swing-up of a belt-driven arm. No multi-step input delay.
- **Use in the thesis:** The closest published "parameter belief inside robust MPPI." A generic claim of that form is already taken. It also gives the only published comparison of a fixed prior against an updated belief. The open question is the belt-driven swing-up, not the name of the method.

## xin2005ifac

- **Cite key:** `xin2005ifac`. Xin, Kaneda, Yamasaki, Omasa. IFAC World Congress, 2005. DOI 10.3182/20050703-6-CZ-1902.01310. Source: card `11`, PDF re-checked (Sections 2 and 5). This is not `xin2012rda`.
- **What it is:** Energy-based swing-up for a remotely driven Acrobot. Torque acts on the absolute angle of the second link through a timing belt, so the input matrix in relative joint angles is B = [1 1]^T (citing Fujiwara et al., 2003). Not MPPI.
- **Plant:** Theory, simulation, and hardware. The arm swung up quickly and close to the vertical. Trial counts are not given.
- **Result:** The authors attribute the differences between simulation and experiment to unmodeled friction and uncertain mechanical parameters, and report that a nonzero energy reference lessened the effect of the friction. Use the 2012 block for the journal proof and the balanced experiment.
- **Limit they state:** Not a predictive controller.
- **Use in the thesis:** Earlier version of the mechanism paper. Cite 2012 for the journal result.

## wiebe2024ram

- **Cite key:** `wiebe2024ram`. Wiebe, Kumar, Shala, Vyas, Javadi, Kirchner. IEEE RAM, 2024. DOI 10.1109/MRA.2023.3341257. Source: card `10`, PDF re-checked ("System identification", "Robustness criteria", Table 2, "Experiments").
- **What it is:** An open hardware platform, not a controller paper. Two quasi-direct-drive actuators. One can be left passive, so the same arm is an Acrobot or a Pendubot. Controllers compared in simulation: TVLQR, iLQR MPC stabilizing a precomputed trajectory ("iLQR stab"), iLQR with Riccati gains, free iLQR MPC, and collocated partial feedback linearization handing over to LQR.
- **Plant:** Direct drive, low friction. Not a chassis-mounted belt. A 15-parameter model, identified as base (composed) parameters from about 4 min of excitation; motor friction measured separately.
- **Uncertainty:** A simulation protocol that varies one quantity at a time over 21 values: link parameters 75–125% of identified, viscous friction ±0.1, Coulomb friction ±0.2 N m, motor inertia, velocity noise 0–0.5, torque noise 0–2 N m, a first-order torque-response factor 0.1–2, and measurement delay 0–0.04 s. Success means swinging up to a state tolerance. Noise cases need at least 5 successes in 10 runs.
- **Result:** Table 2, successes out of 315 (15 categories × 21 values). Acrobot, model M1: iLQR stab 191, TVLQR 84, Riccati 61, PFL 26, free iLQR 20. Model M2: iLQR stab 233, PFL 202, TVLQR 120. Summed over controllers, the Acrobot scored 382 (M1) and 634 (M2), the Pendubot 861 and 827. Coulomb friction at the Acrobot's passive joint 1 was the least tolerated quantity for the three highest-scoring Acrobot controllers: iLQR stab on M1 (1 of 21) and M2 (9 of 21), and PFL on M2 (1 of 21). The authors note that the Acrobot "cannot directly compensate for the friction in the first joint". On the Pendubot, whose passive joint is joint 2, the leading controllers tolerated friction at joint 2 less well than friction at the actuated joint 1 (for example, Coulomb friction 5 against 21 of 21 values for TVLQR on M1). Over delays of 0–0.04 s, the best Acrobot controller succeeded at 13 (M1) and 16 (M2) of 21 values. Hardware: measured delay 0.005–0.01 s, torque-response factor 0.4–0.9, friction compensation on both motors for the Acrobot. The Acrobot's TVLQR swing-up tracked the reference except in the final phase, and LQR balancing was shown in a separate experiment. The Pendubot swung up and was balanced in one run, which is the hardware result the conclusion claims.
- **Limit they state:** Controllers tuned in simulation often fail on hardware (the sim-to-real gap). The hardware LQR chattered between torque limits and could not be tuned out by hand.
- **Use in the thesis:** The robustness protocol of this benchmark family, and the evidence that passive-joint friction and delay limit Acrobot swing-up on a direct-drive arm. Methods that work here still have to be tried on the belt.

## alentev2025vimppi

- **Cite key:** `alentev2025vimppi`. Alentev, Kozlov, Domrachev, Nedelchev, Ryu. arXiv:2505.05507, 2025. Preprint. Source: card `09`, PDF re-checked (Sections III–V, Tables I–III).
- **What it changes:** The integrator inside the MPPI rollout. A variational integrator replaces Euler, so the time step can be larger and the horizon longer at similar cost. Control interpolation aligns the sequence with the 500–700 Hz control loop. A disturbance detector compares predicted and measured state change and, above a threshold, warm-starts MPPI from a reinforcement-learning policy (AR-EAPO). Horizon 20, 4096 samples, rollout step 0.02 s. No parameter belief and no dual plan.
- **Plant:** RealAIGym Acrobot and Pendubot. Twenty test runs per controller with randomized disturbance patterns, run on an RTX 4070 Ti Super. No physical-robot runs are reported.
- **Baseline:** Competition baselines (evolsac, History SAC, AR-EAPO, MC-PILCO, TVLQR) and the same MPPI with explicit, implicit, and implicit-fast integrators.
- **Result:** Acrobot uptime (Table III): VIMPPI 38.6±2.51 s, MPPI with the explicit integrator 27.24±3.35 s, AR-EAPO 21.4±2.12 s, TVLQR 1.09±1.75 s. Pendubot (Table II): VIMPPI 47.63±1.12 s (48.03±0.9 s with the warm start), AR-EAPO 39.54±2.46 s, explicit-integrator MPPI 36.35±11.33 s. The warm start slightly lowered Acrobot uptime. The authors attribute the larger Acrobot gap to its reduced direct control authority, and state that no system identification was needed.
- **Limit they state:** Not a belt drive. Not robust or adaptive MPPI. The model is the one supplied by the competition.
- **Use in the thesis:** MPPI already swings up a direct-drive double pendulum in simulation under disturbances. Changing only the rollout integrator raised Acrobot uptime from 27.2 s to 38.6 s, so the accuracy of the rollout model matters. The integrator is an implementation choice, not the contribution.

## williams2017jgcd


- **Cite key:** `williams2017jgcd`. Williams, Aldrich, Theodorou. *Model Predictive Path Integral Control: From Theory to Parallel Computation.* JGCD, 2017. DOI 10.2514/1.G001921. PDF: 14 pages.
- **What it changes:** This is the nominal sampler. Generalized importance sampling for discrete-time diffusion processes, so the exploration variance can be chosen rather than left at the process noise. No derivatives of dynamics or cost. Trajectories are sampled in parallel on a GPU.
- **Plant:** Nonlinear simulation tasks, including a quadrotor and a multi-vehicle cluttered navigation task. The conclusion does not report a physical robot.
- **Uncertainty:** Process noise in the stochastic dynamics. No physical-parameter estimate.
- **Baseline:** Model-predictive differential dynamic programming.
- **Result:** The sampling controller outperformed that DDP baseline on the two simulated tasks they emphasize. They state that a nine-quadrotor case (144 states, 40 inputs) is not yet real-time on the hardware they had, and that near-term GPUs could make it so.
- **Limit they state:** Only a constant multiple of the natural variance was tested. Real-time multi-vehicle control was left as future hardware.
- **Use in the thesis:** Definition of nominal MPPI. Not a robust or adaptive method.

## williams2017icra

- **Cite key:** `williams2017icra`. Williams, Wagener, Goldfain, Drews, Rehg, Boots, Theodorou. *Information Theoretic MPC for Model-Based Reinforcement Learning.* ICRA, 2017. DOI 10.1109/ICRA.2017.7989202. PDF: 8 pages.
- **What it changes:** The rollout model may be a neural network trained on data from the system. The information-theoretic derivation allows non-affine dynamics. The sampler itself is still MPPI.
- **Plant:** Simulated cart-pole swing-up and quadrotor navigation. Hardware: aggressive driving at the Georgia Tech Autonomous Racing Facility. A trial is three laps from a stop. Training used a 9 m/s speed target and a slip-angle threshold of 0.275 rad. Testing raised the target to 13 m/s and the slip threshold to 0.375 rad.
- **Uncertainty:** Model error is absorbed into the learned network. No parameter belief.
- **Baseline:** The same controller on the initial identified model, then after retraining. Lap times are described as slightly faster than their previous MPPI driving result.
- **Result:** With only the initial identification data, the car completed the track. Five iterations of three trials gave 45 laps (a little over 8 minutes). Retraining on the new data did not noticeably improve lap time. Aggressive test runs held speed into the corner and slid. Table II gives training lap times near 11 s (best laps about 10.3–10.8 s) and top speeds near 7.5–8.1 m/s.
- **Limit they state:** More data and retraining did not automatically improve the closed-loop laps.
- **Use in the thesis:** MPPI can swing up a cart-pole in simulation and can use a learned model on a physical vehicle. The learned object is a network, not a belt parameter.

## williams2018tro

- **Cite key:** `williams2018tro`. Williams, Drews, Goldfain, Rehg, Theodorou. *Information-Theoretic Model Predictive Control: Theory and Applications to Autonomous Driving.* IEEE T-RO, 2018. DOI 10.1109/TRO.2018.2865891. Author manuscript, 20 pages.
- **What it changes:** Derives the sampling update from an information-theoretic argument. One dynamics model. No online parameter estimator.
- **Plant:** Physical aggressive driving on a dirt track. Compared with a model-predictive cross-entropy method. Two model classes: a neural network and a basis-function model.
- **Uncertainty:** Not a parameter posterior. Failures are attributed to systematic model error.
- **Result:** IT-MPC had a higher success rate than CEM-MPC in their comparison. The neural model generally beat the basis-function model. With IT-MPC and the neural model, the failures they describe were all clockwise laps at an 11 m/s target: the model made the car understeer, and the trajectories failed in the same way. CEM-MPC violated the track boundary even with the neural model, because its sampler keeps samples that violate the constraint.
- **Limit they state:** A wrong model produces a repeated, systematic failure, not a random one.
- **Use in the thesis:** The nominal method and the warning that model error, not the sampler alone, decides success.

## trevisan2024biased

- **Cite key:** `trevisan2024biased`. Trevisan and Alonso-Mora. *Biased-MPPI.* RA-L, 2024. DOI 10.1109/LRA.2024.3397083. Author manuscript, 8 pages.
- **What it changes:** The sampling distribution. Ancillary controllers (classical and learned) are fused into the proposal. The plant model is not updated.
- **Plant:** Multi-agent motion planning. Simulation: 50 randomized runs in the Herengracht map. Hardware: one Clearpath Jackal, velocity-controlled unicycle model, motion-capture state, a box thrown in front of the robot. The box is predicted at constant velocity.
- **Uncertainty:** Other agents and a moving obstacle. Not a physical parameter of the robot.
- **Baseline:** The same interaction-aware MPPI with the usual Gaussian proposal (IA-MPPI).
- **Result:** Table II, 50 runs. At 50 samples, successes were 34 (IA-MPPI) and 40 (biased), with collisions 16 and 0. At 1000 samples, successes were 45 and 50, with collisions 5 and 0. Biased-IA-MPPI also brakes and slows, so travel time on the runs both methods finished stayed similar (Fig. 7).
- **Limit they state:** The bias toward braking makes the successful motion slightly slower.
- **Use in the thesis:** Changing the proposal is not the same as changing the dynamics. Do not cite this as plant adaptation.

## hou2022olmppi

- **Cite key:** `hou2022olmppi`. Hou, Wang, Zou, Zhou. *Sensors*, 2022. DOI 10.3390/s22031292. Published PDF, 20 pages.
- **What it changes:** The rollout model. A forward model is pretrained with a little task data, then updated online from the peeling process. MPPI plans with that model. They call it OL-MPPI.
- **Plant:** A robot peeling an LCD glass substrate off an adsorption pad. Contact-rich. Physical experiments, not only simulation.
- **Uncertainty:** The contact process. Not a belt parameter and not a posterior sampled inside each rollout.
- **Baseline:** Two planning baselines reported as Baseline1 and Baseline2 in Table 1.
- **Result:** On the 20th peeling task, Table 1 gives completion time and summed contact force: Baseline1 13.5 s, 1388.48 N and 836.37 N; Baseline2 10.4 s, 1057.54 N and 612.41 N; OL-MPPI 7.1 s, 784.64 N and 486.45 N. Table 2 varies the MPPI sample count N, horizon H, and temperature λ. Cost falls as N goes from 10 to 100, with diminishing returns. Cost is lowest at H = 5 among the values they list, then rises at H = 7 and H = 10.
- **Limit they state:** A longer horizon can miss the control period. The online model is a process model, not an identified rigid-body parameter.
- **Use in the thesis:** Online model update plus MPPI has been run on a physical contact task. The task is not swing-up.

## du2026ekf

- **Cite key:** `du2026ekf`. Du, Esfandiari, Wei, Jinno, Gehlbach, Munawar, Kazanzides, Iordachita. *Journal of Medical Robotics Research*, 2026. DOI 10.1142/S2424905X26500078. Author manuscript, 29 pages.
- **What it changes:** The model used by MPPI. A coupled mass-spring-damper is identified with a dual extended Kalman filter (state and parameters). The authors then manually retune those parameters because of hysteresis, pick the set with the lowest prediction RMSE, and design MPPI on that model.
- **Plant:** The I2RIS retinal snake robot. Pitch and yaw tracking on hardware. Compared with LQR.
- **Uncertainty:** Coupling parameters of the mass-spring-damper. The filter has a covariance. The method section that was read does not say that this covariance is sampled inside the MPPI rollouts. Ask before writing that sentence.
- **Result:** The conclusion says MPPI tracks the coupled axes better than LQR. Table 2 is not uniformly in that direction. For the rectangle, pitch RMSE is 2.54±0.78 deg (LQR) and 2.65±1.08 deg (MPPI). For the oval, pitch RMSE is 2.78±1.06 (LQR) and 2.17±0.40 (MPPI). For the infinity curve, yaw RMSE is 2.19±0.68 (LQR) and 1.83±0.34 (MPPI). Report the table, not only the conclusion sentence.
- **Limit they state:** Unmodeled hysteresis. Parameters are refined by hand after the filter.
- **Use in the thesis:** MPPI on a model that was identified from hardware. Not evidence that a parameter covariance enters the rollouts.

## yoon2023risk

- **Cite key:** `yoon2023risk`. Yoon, Tao, Kim, Hovakimyan, Voulgaris. MED, 2023. DOI 10.1109/MED59994.2023.10185876. PDF: 6 pages.
- **What it changes:** Two optimizer settings of risk-sensitive path-integral control: the risk-sensitivity level and the noise strength of the nominal stochastic model. A reinforcement-learning policy switches the controller between risk-seeking and risk-averse. The dynamics model stays nominal. Disturbances are not identified as physical parameters.
- **Plant:** Simulation only. A UAV with double-integrator kinematics and a UGV with simple-car kinematics, both with obstacles and a disturbance region (Fig. 2). Terminal cost is −100 at the goal and 100 on collision.
- **Baseline:** The same risk-sensitive path-integral controller with fixed settings (RS-MPPI), swept over risk and noise values.
- **Result:** Table I. Their adaptive controller scores −65.5±81.5 on the UGV and −99.5±0.8 on the UAV (closer to −100 is better). Table I lists six fixed RS-MPPI settings (risk level and noise strength), each over 20 episodes. On the UGV they average 123.8, 125.7, 65.6, −35.8, 6.3, and −58.3±85.6; the best fixed setting is within one standard deviation of the adaptive controller. On the UAV the adaptive result matches the best fixed one (−99.6±0.4). The first version of this block quoted only the two worst fixed settings; do not repeat that. They interpret the UGV gap as the need to be risk-seeking to find a narrow passage and risk-averse to traverse it.
- **Limit they state:** The adapted objects are the risk level and the noise strength, not a plant parameter.
- **Use in the thesis:** Do not merge this paper with Yin's CVaR-MPPI. Yin changes the cost to a tail risk. Yoon changes the risk and noise schedule with reinforcement learning.

## yoon2026rcmppi

- **Cite key:** `yoon2026rcmppi`. Yoon and Kim. arXiv:2607.06950, 2026. Preprint. PDF read: 9 pages.
- **What it changes:** Not the rollout model. The filtered one-step prediction residual (measured state minus the nominal model's prediction) drives three mechanisms: tighter constraints, a larger safety penalty, and sampling changes (contracted exploration and a higher temperature). The argument for the temperature: when the model is wrong, rollout costs are unreliable, so the weights should commit less to their ranking. Probabilistic bounds on constraint violation are derived under Lipschitz dynamics and sub-Gaussian disturbances. An extension updates the model parameters episodically, between episodes; within an episode the model does not change.
- **Plant:** Simulation only. An LTI point mass with an obstacle, and a planar 2R arm in a horizontal plane (no gravity) with torque at both joints (|u_i| ≤ 6 N m), so the arm is fully actuated.
- **Uncertainty:** Point mass: a first-order actuator lag (τ = 0.9 s) missing from the planner's model. Arm: wrong link masses in the planner (1.1 and 0.5 kg against 1.0 and 0.8 kg), actuator lag τ = 0.15 s, torque saturation, and measurement noise.
- **Baseline:** Vanilla MPPI only.
- **Result:** 50 paired-seed trials per system (Tables I–II). Point mass: success 0.64 → 0.94, violation steps 4.16 → 0.62, time to goal 232.8 → 249.0 steps. Arm: success 0.56 → 0.96, violation steps 3.08 → 0.10, time to goal 100.6 → 26.2 steps, control energy 3681 → 1491.
- **Limit they state:** Hardware validation, learned residual models, and belief-space extensions are future work.
- **Use in the thesis:** A robust MPPI that keeps the nominal model and reacts to a measured mismatch signal, including actuator lag. Its manipulator is fully actuated and has no gravity, so it is not evidence about an arm with a passive joint.

## yoon2026covmppi

- **Cite key:** `yoon2026covmppi`. Yoon and Kim. arXiv:2607.08942, 2026. Preprint. PDF read: 19 pages.
- **What it changes:** The sampling distribution. An online, cell-wise estimate of an unknown, spatially varying disturbance covariance, smoothed across neighboring cells, sets the MPPI sampling covariance and the matching control penalty. The dynamics model stays nominal. Most of the paper is a stability-certificate analysis: after a computable crossover time, the adaptive certificate is tighter than the one for any fixed, mismatched covariance.
- **Plant:** Simulation only. The double-integrator (UAV) and bicycle (UGV) environments of `yoon2023risk`; the estimator replaces that paper's RL-adapted settings.
- **Baseline:** The same MPPI with a fixed covariance, and an oracle with the true covariance.
- **Result:** Table I, 20 episodes. Double integrator: goals reached 6 (adaptive), 4 (fixed), 13 (oracle). Bicycle: 16, 15, 11. The authors note that individual entries change between CPU and GPU execution. On a lawnmower trajectory the estimation error fell by 11.5× and 24.5×.
- **Limit they state:** Every cell must be visited (p_min > 0), and the visitation measure must be known or estimated. Directed exploration is future work.
- **Use in the thesis:** Another "adaptive" MPPI that adapts the sampler, not the model. Its closed-loop gain over a fixed covariance is small and, by the authors' own note, depends on the execution platform.

## burchard2025nmpc

- **Cite key:** `burchard2025nmpc`. Burchard and Stark. arXiv:2504.05363, 2025. PDF: 5 pages. Not MPPI.
- **What it is:** Real-time nonlinear MPC (acados, SQP-RTI) for swing-up and balance of the RealAIGym Acrobot and Pendubot. Default horizon 0.5 s, 20 shooting nodes, cycle 0.01 s (Table II).
- **Plant:** The RealAIGym double-pendulum model. The text says real-robot experiments remain open.
- **Result:** In simulation the controller swings the pendulum up and recovers from disturbances. Scores come from the RealAIGym benchmark classes. Pendubot: performance score 0.769, total uptime 46.176 s. Acrobot: 0.508 and 30.484 s. Time delay was the Pendubot's weakest criterion, with good results up to 0.025 s. Both systems were weakest to the parameters of the passive joint, particularly friction, and the Acrobot lost most to torque noise. The controller options include a friction-compensation torque at the passive joint; whether it was on in the reported runs is not stated. The per-criterion bars of Fig. 1 were not copied. Do not invent them.
- **Limit they state:** Behavior on the physical robot is future work.
- **Use in the thesis:** Predictive swing-up of this underactuated plant already exists as NMPC, in simulation, on the direct-drive competition model.

## karydakis2026nmpc

- **Cite key:** `karydakis2026nmpc`. Karydakis and Chatzilygeroudis. arXiv:2608.09272, 2026. PDF: 6 pages. Not MPPI.
- **What it is:** Inverse-dynamics SQP nonlinear MPC for the 4th AI Olympics. The model parameters are unknown to the participant. The controller is run on CloudPendulum hardware.
- **Plant:** Remote Pendubot and Acrobot. Every trial starts from the hanging position. Ten independent 60 s episodes per scenario, without and with torque disturbances (Figs. 1–2). For the Acrobot, a torque of up to 0.005 N m is allowed at the nominally passive joint, which "effectively provides a small amount of friction compensation", against a main actuator limit of 0.08 N m.
- **Result:** Pendubot: swing-up success 100% in both scenarios, median uptime 55.5 s and 52.38 s. Acrobot: 100% without and 70% with disturbances, median uptime 51.48 s and 41.82 s. The conclusion's "greater than 90% on average" is the mean of these four rates. The plant is not identified online.
- **Limit they state:** No prior knowledge of the parameters, and limited time on the hardware. Friction compensation is currently needed for reliable Acrobot performance. Running without it, and integrating online system identification, are future work.
- **Use in the thesis:** A direct-drive remote pendulum can be swung up by NMPC without an online parameter belief, but the Acrobot needed a small torque at its passive joint. This is not a belt drive and not MPPI.

## li2026nmpc

- **Cite key:** `li2026nmpc`. Li, Konkala, Ning, Udupa. arXiv:2608.08952, 2026. PDF: 5 pages. Not MPPI.
- **What it is:** Offline identification of a base-parameter model of CloudPendulum cell 203, then acados SQP-RTI NMPC at a 400 Hz target for both Acrobot and Pendubot.
- **Plant:** Physical CloudPendulum cells 201–204. Base parameters were identified on cell 203, because the individual link parameters are not separately identifiable. Free swings excite gravity, inertia, and passive friction; multisines excite coupling and actuated friction. Full-rollout RMSE was 8.0°/10.9° (q1/q2) on a held-out 6 s free swing and 4.3°/6.6° on a chirp. Development used a 5 mNm passive-joint assist, 3.8% of the main torque limit and comparable to the identified Coulomb friction (1.72 and 3.91 mNm). The authors say the assist is prohibited in the real evaluation.
- **Result:** Organizer tests, 16 trials of 300 s per configuration, assist on. Mean uptime 80.19 s (Pendubot) and 74.61 s (Acrobot). The Acrobot scored about 150 s on cells 202 and 203 and zero in every trial on cells 201 and 204, so 8 of its 16 trials scored zero (Table VI). Seven trials ended on safety-limit exceptions. Without the assist, Pendubot runs left the reference within 0.30–0.35 s. The conclusion says these scores are diagnostic, not qualification, because the assist is prohibited.
- **Limit they state:** Performance is cell dependent. The organizer files omit which model was loaded, so cross-cell model transfer is unverified. Uncompensated swing-up is not shown to qualify.
- **Use in the thesis:** Identification plus predictive control does not by itself remove hardware failures on a direct-drive double pendulum. Stronger than a generic "NMPC works" sentence. Still not a belt and not MPPI.

## xin2012rda

- **Cite key:** `xin2012rda`. Xin and Yamasaki. IEEE TCST, vol. 20, no. 4, pp. 1048–1056, 2012. DOI 10.1109/TCST.2011.2159220. Published PDF, 9 pages. This is not the 2005 IFAC paper (`xin2005ifac`).
- **What it is:** Energy-based swing-up for the remotely driven Acrobot. Link 1 is unactuated. Link 2 is driven by a base-mounted motor through a belt. The controller is a Lyapunov energy law (19), not a predictive sampler. Conditions on the gains for swing-up are proved. A global motion analysis covers the closed-loop solution and the equilibria.
- **Plant:** Their experimental belt-driven arm, plus simulation. The model has no friction. Mechanical parameters come from the drawings and measured masses and lengths. dSPACE DS1104, 1 ms sampling.
- **Result:** With the energy reference E_r = 0, which the theory says suffices, the arm did not swing up close to the upright in experiment and the switch to the balancing controller never occurred; the authors attribute this to unmodeled friction. With E_r = 0.5, about 3.3% of the magnitude of the potential energy at the downward position, the arm reached the upright, switched at 13.8 s, and was balanced. Values of E_r between 0.5 and 1.0 also worked. Simulation Fig. 7 shows failure when the gain condition is not met. No trial counts, and no belt-friction or delay parameter.
- **Limit they state:** Without the gain condition there is no guarantee of approaching the upright equilibrium. Their stated practical remedy for unmodeled friction and parameter error is a positive energy excess.
- **Use in the thesis:** The mechanism baseline. Same class of machine as the candidate hardware. The controller is energy shaping, so a later comparison is against this law, not against another MPPI.

## spong1995

- **Cite key:** `spong1995`. Spong. *The Swing Up Control Problem for the Acrobot.* IEEE Control Systems Magazine, vol. 15, no. 1, pp. 49–55, 1995. DOI 10.1109/37.341864. PDF: 7 pages. A preliminary version was presented at ICRA 1994.
- **What it is:** Not MPPI. Partial feedback linearization of the directly driven Acrobot. The actuator is at the elbow (joint 2). The shoulder (joint 1) is passive. The Acrobot is not feedback linearizable by static state feedback (Spong cites the result), but one joint response can be decoupled and linearized. Swing-up is then designed from the zero dynamics and the energy. Balancing uses an LQR, whose basin the conclusion calls very small.
- **Plant:** Simulation only. No hardware experiment is reported in the conclusion.
- **Uncertainty:** The conclusion says the response is very sensitive to the outer-loop gains and to the switching times. Inertia parameters enter nonlinearly, so the usual rigid-robot adaptive controller does not apply directly. Robust and adaptive swing-up, and a larger balance region, are left open.
- **Baseline:** None in the modern sense. The figures compare gain choices.
- **Result:** Figs. 3–4 show the linearized response at two gains. Figs. 5–6 show swing-up motions in simulation. No success rate and no trial count.
- **Limit they state:** Capture into the balance controller is difficult because the LQR basin is small. Tuning is the practical problem, and Spong suggests repetitive learning control for it.
- **Use in the thesis:** The original swing-up problem for the elbow-actuated Acrobot. Xin later treats the belt-driven (remotely driven) version. Spong is not a belt and not a predictive controller.

## wiebe2025aiolympics

- **Cite key:** `wiebe2025aiolympics`. Wiebe, Turcato, Dalla Libera, and 17 others. arXiv:2503.15290, 2025. Preprint ("submitted to the IEEE"). PDF read: 8 pages.
- **What it is:** The summary of the 2nd "AI Olympics with RealAIGym" competition (IROS 2024) on the dual-purpose double pendulum of `wiebe2024ram`, with separate Acrobot and Pendubot tracks. The task: swing up from hanging, then stabilize upright while unknown torque perturbations are applied. All four finalists were reinforcement-learning controllers:
  - MC-PILCO, model-based, with Gaussian-process dynamics learned from data;
  - AR-EAPO, model-free, average-reward maximum entropy;
  - EvolSAC, SAC fine-tuned by evolution strategies;
  - HistorySAC, SAC with a learned context of past velocities, trained on parameters fitted by differential evolution.
  
  No predictive controller reached the final.
- **Plant:** Attached mass 0.5 kg, link lengths 0.2 m and 0.3 m. Least-squares model parameters were provided, and teams could identify their own. Three phases: simulation, remote hardware, onsite.
- **Protocol:**
  - *Simulation robustness score:* the mean over six criteria, each over 21 severities (50 profiles for perturbations). The criteria are model parameters varied one at a time, velocity noise, torque noise, torque response, measurement delay, and random torque perturbations.
  - *Hardware:* performance score only, 10 trials of 10 s per controller. Gaussian torque perturbations hit both joints at random times, unknown to the controller. A trial succeeds if the end effector is above a height threshold at the end. Up to 0.5 N m was allowed at the passive joint for friction compensation.
- **Result, Acrobot:**
  - *Simulation:* performance 0.66 (HistorySAC), 0.63 (AR-EAPO), 0.52 (EvolSAC), 0.31 (MC-PILCO); robustness 0.75, 0.73, 0.69, 0.24. All four were most sensitive to velocity noise.
  - *Hardware:* MC-PILCO 10/10 swing-ups (average score 0.36), AR-EAPO 8/10 (0.34), HistorySAC 1/10 (0.03), EvolSAC 0/10 (0.00).
  - *Authors' explanations:* MC-PILCO's result comes from training on data recorded on the real system, which "captured knowledge about effects which are not considered in the simple mathematical model". EvolSAC's failure comes from the simulation-reality gap.
- **Result, Pendubot:** simulation robustness 0.91 (AR-EAPO), 0.79 (EvolSAC), 0.77 (HistorySAC), 0.61 (MC-PILCO). Hardware: AR-EAPO and MC-PILCO 10/10 (scores 0.65 and 0.64), HistorySAC 7/10, EvolSAC 2/10 (that team did not attend and did not fine-tune onsite).
- **Limit they state:** None as such. The conclusion presents MC-PILCO and AR-EAPO as promising for a global swing-up and balance policy. The per-criterion bars of Fig. 6 were not transcribed.
- **Use in the thesis:**
  - On the Acrobot, the simulated robustness ranking did not predict hardware success, and the controller whose model was learned from hardware data won.
  - It is another paired result in which the Acrobot is harder than the Pendubot.
  - This competition also allowed a passive-joint torque for friction compensation, as in Karydakis et al. and Li et al., but up to 0.5 N m rather than 5 mNm.

## franco2021idapbc

- **Cite key:** `franco2021idapbc`. Franco. International Journal of Control, vol. 94, no. 4, pp. 860–870, 2021 (online 2019). DOI 10.1080/00207179.2019.1622039. Version read: accepted manuscript from Spiral (Imperial College), 31 pages.
- **What it is:** Not predictive control. IDA-PBC (energy shaping), extended with adaptive estimation of Coulomb friction on all joints, actuated and unactuated, plus a nonlinear dissipative term that gives an extra matching condition. Two estimators are compared, immersion and invariance (I&I) and time-delay control (TDC). The friction coefficients are not assumed known.
- **Plant:** Simulation only, on a disk-on-disk system and the Acrobot (actuator at the elbow, passive shoulder). The Acrobot runs start at q1 = π, q2 = 0, which under the paper's potential energy is the hanging configuration, and the aim is to stabilize the upright.
- **Uncertainty:** Coulomb friction of 0.2 on both joints, unknown to the controller.
- **Result:**
  - Baseline IDA-PBC without friction compensation settled at q1 = 0.198, q2 = −0.489 rad.
  - Compensating only the actuated joint gave 0.176 and −0.431 rad, "confirming the limitations of friction compensation on the actuated joint alone".
  - With I&I adaptation on both joints the arm settled at 0.018 and −0.036 rad, and the estimates converged to the true coefficients. TDC was comparable.
- **Limit they state:** Other disturbance types, higher degrees of underactuation, and experiments are future work.
- **Use in the thesis:** Adaptive compensation of passive-joint friction exists outside predictive control, in simulation. Compensating friction only where the motor acts left the Acrobot off the upright. This is the matched and unmatched point of `pravitra2020l1` and `wiebe2024ram`, seen in another control family.

## moranmacdonald2024vnhc

- **Cite key:** `moranmacdonald2024vnhc`. Moran-MacDonald, Maggiore, Wang. IEEE TCST, vol. 32, no. 1, pp. 47–60, 2024. DOI 10.1109/TCST.2023.3294065. Version read: arXiv:2410.08653v1, 14 pages.
- **What it is:** Not predictive control. A virtual nonholonomic constraint (VNHC) makes an Acrobot inject or dissipate energy, as a gymnast does in a giant swing. The Acrobot is actuated only at the middle joint, and the sign of a design parameter I selects injection or dissipation. The task is energy regulation and full rotations, not balance at the inverted position.
- **Plant:** Simulation, and the physical acrobot SUGAR. The links are 3D-printed. The hip is driven by a Dynamixel servo with no torque mode, commanded by position setpoints through its built-in PID. Velocity comes from a washout filter, and sampling is limited to 500 Hz by inter-board communication.
- **Result:**
  - On hardware the constraint injected energy, and the acrobot recovered after being stopped by a rod and after forward and reverse pushes.
  - Energy gain stopped at a lower level than in simulation. The authors attribute this to pivot friction not modeled in simulation and to timing errors of the servo's PID.
  - The theory asks for a small |I|. On hardware, |I| = 10 was determined experimentally, so that it is large enough to overcome friction.
  - There was one baseline test, one stop test, and a push test in each direction. No trial counts are given.
- **Limit they state:** The theorems do not specify how small |I| must be, and the hardware value was chosen to overcome friction.
- **Use in the thesis:** A third hardware case, after Xin 2012 and the NMPC assists, in which unmodeled friction at the passive pivot limited an Acrobot controller and a parameter was tuned on the hardware to overcome it. It is not swing-up to balance.

## homburger2022furuta

- **Cite key:** `homburger2022furuta`. Homburger, Wirtensohn, Reuter. MED 2022, pp. 7–12. DOI 10.1109/MED54222.2022.9837274. Published PDF, 6 pages (supplied by the user, 1 Nov 2026).
- **What it is:** Nominal MPPI after Williams et al. for swing-up and stabilization of a Furuta pendulum, an actuated rotary arm carrying a passive pendulum.
  - The model is taken from the literature, with parameters identified in a student thesis (Table I).
  - Settings: RK4 with a 15 ms step, control period 75 ms, horizon 750 ms (10 steps), temperature 1, and the joint limit as an indicator cost.
  - Torque noise variance is 0.001 ("slow") or 0.01 ("fast") N² m²/s. The authors interpret this noise as the part of the controller that covers unmodeled effects: the actual torque is assumed to be the desired torque plus Gaussian noise.
  - An LQR with an elliptic catching region is designed for balance.
- **Plant:** Simulation, and a physical Furuta pendulum on a dSPACE DS1104 board. The board could sample 40 trajectories every 75 ms; simulation needed at least 30. Torque is set by a 1 ms current loop.
- **Result:**
  - *Simulation:* MPPI alone swung up and kept the pendulum near the upright with both settings.
  - *Hardware:* "despite the influence of real disturbance torques due to unmodelled effects, swinging up the Furuta pendulum is possible". However, "since only 40 predicted trajectories are sampled … and due to the influence of unmodelled effects, applying an LQR is required for good performance".
  - *Table III, hardware against simulation:* time to reach the LQR catching region 1.18 s (fast) and 2.76 s (slow), against 0.92 s and 2.11 s; normalized cost 105% and 181%, against 100% and 136%.
  - One representative run per setting, selected from various tests. No trial count.
- **Limit they state:** Future work is a more accurate model, learned by a neural network, that includes the restoring force of the encoder cable and other state-dependent effects.
- **Use in the thesis:** The only hardware MPPI swing-up of a pendulum on an arm found. It shows the two limits that matter for an embedded computer, the sample budget and model error, and balance was handed to an LQR. It is a single pendulum, not an Acrobot, and has no robustness mechanism beyond the injected noise.

## nambu2026msdpinn

- **Cite key:** `nambu2026msdpinn`. Nambu and Hosoe. IEEE Control Systems Letters, vol. 10, pp. 571–576, 2026. DOI 10.1109/LCSYS.2026.3700691. Open access (CC BY). PDF, 6 pages (supplied by the user).
- **What it changes:** The rollout model of MPPI. A multi-step discrete-time physics-informed neural network predicts several future states per inference, which shortens the sequential prediction loop. The networks are trained on the plant's nominal ODE (textbook model, manufacturer's parameters), not on hardware data.
- **Plant:** A Quanser Qube-Servo 3 rotary inverted pendulum, swung up and balanced by MPPI alone at 60 Hz. The controller ran on an RTX 5090 GPU under Windows 11. There were 10 real-time trials per prediction model, with the same random seeds.
- **Baseline:** MPPI with Euler, RK4, a continuous-time PINN, and a one-step discrete-time PINN.
- **Result:**
  - The continuous-time PINN and the one-step DPINN needed more than 1/60 s per control step, and "the corresponding control laws did not work in the experiments".
  - The four-step DPINN computed almost as fast as Euler, without worse control than RK4.
  - Euler's prediction was too inaccurate, and its control was worse than RK4's.
  - The 100-step prediction error in θ against RK4 was 0.242 (Euler), 0.027 (one-step DPINN), and 0.018 (four-step DPINN).
  - The values of Table III did not extract as text.
- **Limit they state:** The number of steps per inference depends on GPU resources. Bounding the effect of prediction errors on the state covariance is future work.
- **Use in the thesis:** A hardware MPPI swing-up whose outcome was decided by both the accuracy and the cost per step of the rollout model. The model represents no error; it is a faster surrogate of the nominal ODE.

## nakatani2019mcmpc

- **Cite key:** `nakatani2019mcmpc`. Nakatani and Date. SICE Annual Conference 2019, pp. 1050–1055. DOI 10.23919/SICE.2019.8859912. PDF, 6 pages (supplied by the user).
- **What it is:** Monte Carlo MPC, a sample-based MPC on a GPU, for cart-pole swing-up.
  - Settings: 5120 sampled input sequences, the best 10 averaged, 4 iterations, a 1.0 s horizon in 100 steps, and a 0.01 s cycle.
  - The rollout model treats the pendulum angle on the circle, which avoids unwinding, and includes collisions of the cart with sprung walls.
- **Plant:** Simulation and a laboratory cart-pole. The restitution coefficient was measured from the cart speeds.
- **Result:** On hardware the pendulum swung up fastest when the model predicted the collisions, in agreement with simulation. Without collision prediction, the result depended strongly on the wall position. No trial counts.
- **Limit they state:** The results were sensitive to the wall position, the restitution coefficient, and the cart speed before a collision.
- **Use in the thesis:** Sampling-based MPC can plan through a discontinuous model on hardware. Peripheral: there is no model-error mechanism, and the plant is not an arm.

## eom2015pendubot

- **Cite key:** `eom2015pendubot`. Eom and Chwa. IEEE T-RO, vol. 31, no. 2, pp. 331–343, 2015. DOI 10.1109/TRO.2015.2402512. Published PDF, 13 pages (supplied by the user).
- **What it is:** Not predictive control. An energy-based robust swing-up law, plus a robust balancing law with a nonlinear disturbance observer, for the Pendubot (actuated first link, passive second link) with dynamic friction.
  - The friction is a continuous, differentiable dynamic model. Its parameters were fitted so that simulation reproduces the limit cycle observed on hardware.
  - A lemma shows that, for the Pendubot, the uncertainties of the actuated and unactuated equations are coupled (Ω_a = −Γ Ω_u), so estimating one compensates both.
  - The estimation error is shown to converge to zero.
- **Plant:** Simulation and a Quanser Pendubot, 1 ms sampling, velocities from a derivative filter.
- **Result:**
  - With the earlier energy-based controller, the simulated system diverged because of friction (figures omitted by the authors), and the hardware showed a limit cycle at the top.
  - With the proposed controller, the hardware Pendubot was "quickly stabilized at the top position", also under an external disturbance.
  - Representative runs; no trial counts.
- **Limit they state:** The method applies as long as the friction does not break the balanced state in the switching region and does not saturate the input.
- **Use in the thesis:** Hardware evidence that friction defeats a nominal swing-up and balance controller on a two-link arm, and that an online disturbance estimate fixes it, within a design built on the Pendubot's structure.

## wei2022pendubot

- **Cite key:** `wei2022pendubot`. Wei, Chai, Xin, Chen, Wang, Chen. IEEE TIE, vol. 69, no. 3, pp. 3007–3016, 2022. DOI 10.1109/TIE.2021.3065621. Version read: accepted manuscript (early access), 10 pages (supplied by the user). The author Xin Xin is at Okayama Prefectural University, as in the remotely driven Acrobot papers.
- **What it is:** Not predictive control.
  - Data-driven compensation signals cancel the effect of the previously sampled unknown nonlinear term and of its rate of change.
  - A Lyapunov-based robust swing-up law uses the Pendubot's passivity. A PD balance law with compensation is tuned by Ziegler–Nichols on a linear model fitted by least squares.
  - The authors' critique of observer- and estimation-based designs is that their estimation errors enter the controller.
- **Plant:** A physical Pendubot with dynamic friction, backlash, and unmodeled dynamics. It ran on an embedded 1 GHz PowerPC controller at 2 ms, with identified parameters.
- **Baseline:** On the same hardware, a neural-network friction-compensation energy swing-up (Xia, Wang, Chai, 2014) and Eom and Chwa (2015).
- **Result:** One run per method (Figs. 4–6, Tables I–II).
  - Swing-up convergence: 1.032 s, against 1.512 s and 1.418 s.
  - Maximal tracking error over the last 2 s, actuated/unactuated: 1.728°/1.944°, against 9.792°/12.24° and 3.528°/5.112°.
  - RMS control input: 0.572, against 0.182 and 1.096.
- **Limit they state:** None as such.
- **Use in the thesis:** The only hardware head-to-head of robust swing-up controllers found. All three compensate friction, and the comparison rests on one run each.

## horibe2019acrobot

- **Cite key:** `horibe2019acrobot`. Horibe and Sakamoto. IEEE TCST, vol. 27, no. 6, pp. 2374–2387, 2019. DOI 10.1109/TCST.2018.2865762. Version read: accepted version (pagination pending), 14 pages (supplied by the user).
- **What it is:** Not predictive control.
  - One continuous nonlinear optimal feedback law, obtained by the stable manifold method for the Hamilton–Jacobi equation, swings up and balances the Acrobot without switching.
  - A nonlinear (VDSE) observer estimates the velocities and the Coulomb friction at the second, actuated joint as an extra state, and the estimate is fed back as compensation.
- **Plant:** Simulation, and a laboratory Acrobot.
  - The second link is driven by a DC motor through a pulley and timing belt (14:48), and the first link rotates freely. The input enters the second joint's equation.
  - The paper notes that the actuator sits on the far side of the first joint, so link 1's center of mass lies on the negative side.
  - NI CompactRIO, 1 ms.
  - Parameters by least squares from 50 s of data. Coulomb friction is 0.0728 at the actuated joint and 0.0004 at the passive joint (viscous 0.0125 and 0.0055).
- **Uncertainty (simulation):** ±5% on the inertia and gravity parameters, ±20% on the viscous coefficients, and Coulomb friction of 0.1 at the second joint. The arm still converged to the upright. The observer's friction estimate did not equal 0.1, which the authors read as compensation for the model perturbations as well.
- **Result:**
  - On hardware, swing-up and stabilization took about 2 s from the hanging position.
  - The input oscillated around 0, and the angles did not converge exactly to zero because of friction, so the arm was "practically stabilized".
  - The conclusion speaks of "an experiment"; there is no trial count.
  - To the authors' knowledge, it is the first swing-up and stabilization of a real Acrobot with a single continuous controller.
- **Limit they state:** Only part of the stable manifold was computed, so the controller works in a restricted region. The Hamilton–Jacobi equation has nonunique solutions.
- **Use in the thesis:**
  - Hardware Acrobot swing-up with an online friction estimate, outside predictive control.
  - It has a belt at the actuated joint but is not a remotely driven arm: the torque acts on the relative elbow angle.
  - On this machine, the friction that mattered was at the actuated joint.

## xin2001robust

- **Cite key:** `xin2001robust`. Xin and Kaneda. IEEE/RSJ IROS 2001, vol. 3, pp. 1650–1655. DOI 10.1109/IROS.2001.977215. PDF, 6 pages (supplied by the user).
- **What it is:** Not predictive control. Spong's partial-linearization swing-up, followed by a robust capture-and-balance controller designed by quadratic stabilization. The uncertainty is the second link's velocity as it crosses the vertical, not a parameter or friction.
- **Plant:** Simulation only, with Spong's parameters.
- **Result:**
  - LQR failed to capture and balance the arm, also when R was varied from 0.1 to 2 and Q around its value.
  - The robust controller succeeded for δ in [0.35, 0.75] with ε = 0.01, and for δ in [0.2, 0.70] with ε = 0.001.
  - For larger δ, the Riccati equation had no positive solution or the gains were too large.
- **Limit they state:** The tuning difficulty was ameliorated, but "not been overcome completely yet".
- **Use in the thesis:** Early robust control of the Acrobot's capture phase. It addresses Spong's tuning and basin problem, not model error.

## Not in this file

Every PDF in `docs/literature-pdfs/` has a block. Candidates without a PDF are listed under "Needs PDF" in `../lr-synthesis/search_2026-11-01.md`.
