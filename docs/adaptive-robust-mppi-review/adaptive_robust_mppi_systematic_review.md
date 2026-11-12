# Online parameter adaptation inside robust MPPI: a decision review

Search date: 12 October 2026. Records were checked against OpenAlex, Crossref, and, for the closest papers, the arXiv PDF. Citation counts below are OpenAlex `cited_by_count` on that date. They are provenance for the matrix. They are not used as evidence that a topic is saturated or open.

## 2. Executive decision summary

The proposed sentence, taken as one claim, is partially occupied.

Online physical-parameter learning inside robust MPPI, with an explicit belief, with that belief used in planning, with the belief concentrating as data arrive, and with closed-loop hardware, is already a journal result: Vahs, Choi, Schmid, Tumova, and Fan, IEEE Robotics and Automation Letters, 2026, DOI 10.1109/LRA.2026.3662531. The plant is a Crazyflie with a suspended payload. The learned quantities are cable length and two damping coefficients. The paper is not an Acrobot paper and it does not treat multi-step actuator delay.

A second 2026 preprint, LLA-MPPI, selects online among a bank of physical simulators and then runs MPPI on the selected model, with Unitree Go2 hardware. After selection, planning uses one model.

No verified paper in this search jointly demonstrated all of the following: MPPI or an equivalent path-integral sampler; online physical-parameter learning; an explicit parameter uncertainty used inside the rollouts; online contraction or recentering of that uncertainty; multi-step input delay; underactuated swing-up; and repeated physical trials on a belt-driven robot.

The controller family should not be resold as a new adaptive robust MPPI. The defensible paper is narrower: which actuator-channel parameters of this remotely driven belt Acrobot are repeatably identifiable from safe data, and whether a small scenario set built from that cross-day spread changes swing-up relative to one nominal model and to the energy law of Xin and Yamasaki (2012).

Recommendation: **narrow**. Do not proceed with "identifiability-aware adaptive scenario MPPI" as the title claim. That phrase sits on top of Vahs et al. Proceed with control-oriented actuator-channel identification, and use scenario MPPI only as the test. Outcome **B** in the decision list.

## 3. Research question and review scope

The question under test is whether this direction is still a contribution:

online physical-parameter adaptation inside robust or scenario MPPI, with the uncertainty representation updated online, validated in real time on a belt-driven underactuated Acrobot-type robot whose uncertain effects include actuator delay, effective torque gain, friction, backlash, and transmission loss.

The review covers 2015 through 12 October 2026, plus the 2012 remotely driven Acrobot paper because it is the mechanism match. Nominal, robust, risk-sensitive, optimizer-adaptive, and model-adaptive MPPI are separated using the definitions in the request. Adaptive sampling is not counted as physical-model adaptation.

## 4. Search methodology

### Sources searched

- OpenAlex works search, 31 queries, 15 results each, polite pool, 12 October 2026. This returned 285 unique work records.
- Crossref works API for four DOIs: Williams et al. 2018, Gandhi et al. 2021, Vahs et al. 2026, Xin and Yamasaki.
- arXiv PDFs read in full or in part: Vahs et al. arXiv:2601.02948v1 (8 pages), Alentev et al. arXiv:2505.05507, Li et al. arXiv:2608.08952, Jung et al. arXiv:2610.10465 (first page and figure), Yoon and Kim arXiv:2607.06950 (first page).
- OpenAlex abstracts for the other included records.

IEEE Xplore, Scopus, Web of Science, ACM Digital Library, and a Google Scholar citation crawl were not available as connected tools. OpenAlex indexes many IEEE, PMLR, and arXiv records, but a full-text IEEE query can still hide a paper whose title does not match. That limit is stated wherever a joint gap is claimed.

### Query families

Phase A used MPPI with parameter estimation, online identification, parameter belief, residual dynamics, Gaussian process, ensemble, input delay, friction, and safe online learning. Phase B used robust MPPI, Tube-MPPI, CVaR, shield, distributionally robust, and scenario wording. Phase C used sampling-based MPC with online parameter estimation, and information-theoretic MPC with parameter uncertainty. Phase D used MPPI Acrobot, MPPI Pendubot, underactuated double-pendulum identification, belt-driven MPC friction, and Acrobot NMPC hardware. Forward citations of Vahs et al. were not informative: OpenAlex reported 0 citations on the retrieval date.

### Inclusion, exclusion, deduplication

A paper enters the closest-prior-art table only if it meets at least three of the seven conditions in the request. Optimizer-only adaptation is labeled separately. Preprint and journal versions of the same work are one paper. Vahs et al. arXiv:2601.02948 and RA-L 2026 are one paper. The matrix has 21 rows. "Not reported" means the source that was read did not state the field.

## 5. Taxonomy

**Nominal MPPI.** Williams, Aldrich, and Theodorou, Journal of Guidance, Control, and Dynamics, 2017, give the parallel sampler. Williams et al., IEEE Transactions on Robotics, 2018, derive the information-theoretic form and run it on a dirt track. One dynamics model. No parameter belief.

**Robust MPPI.** Gandhi et al., RA-L, 2021, keep a nominal state and an actual state, add an ancillary tracker, and prove a free-energy bound. The uncertainty is state mismatch, not a posterior over friction or delay. Balci et al., ACC, 2022, steer a covariance tube around MPPI for linear stochastic systems. Yin et al., RA-L, 2023, add a control-barrier shield so MPPI tolerates unpredicted disturbances with fewer simulations.

**Risk-sensitive MPPI.** Yin, Zhang, and Tsiotras, ICRA, 2023, put CVaR in the MPPI objective. Yoon et al., MED, 2023, adapt the risk level and the noise strength with reinforcement learning. That is optimizer adaptation.

**Optimizer-adaptive MPPI.** Trevisan and Alonso-Mora, RA-L, 2024, change the sampling distribution by mixing ancillary controllers. The plant model stays fixed. This family is excluded from the novelty claim.

**Model-adaptive MPPI.** Williams et al., ICRA, 2017, put a neural network trained from collected data inside information-theoretic MPC, including hardware driving. Hou et al., Sensors, 2022, tune a pretrained peeling model online and plan with MPPI on the physical process. Zhang et al., IROS, 2025, write a sliding-mode disturbance estimate into the MPPI model; the study is AirSim only. Pravitra et al., IROS, 2020, leave MPPI on the nominal multirotor model and cancel mismatch with an L1 tracker, in simulation.

**Parameter-belief or scenario MPPI.** Vahs et al., RA-L, 2026, are the match. A particle belief over physical parameters is updated online by Stein variational gradient descent, parameter samples enter the safety check, and a nominal trajectory and a robust backup are optimized together. LLA-MPPI, arXiv:2610.10465, keeps a bank of simulators and selects one from recent prediction error before MPPI runs. Du et al., Journal of Medical Robotics Research, 2026, estimate mass-spring-damper parameters with a dual EKF and then run MPPI; the abstract does not say that the EKF covariance is sampled inside the rollouts.

**Adjacent adaptive robust MPC.** Vahs et al. cite cautious Gaussian-process MPC as prior art for exposing model uncertainty to a predictive controller. That line is not MPPI. It is the neighboring mechanism for "use the uncertainty, do not only use the mean." It was not re-reviewed paper by paper beyond that citation.

## 6. Closest prior art

Three papers meet the inclusion bar with a real overlap. Others are background.

| Paper | Overlap with the proposal | What it does not do |
|---|---|---|
| Vahs et al., RA-L, 2026 | MPPI; online physical parameters; particle belief; belief used in planning; belief concentrates; conformal safety; nominal plus backup; Crazyflie hardware at 30 Hz; 500+500 control sequences | Underactuated swing-up; belt; multi-step delay; gain-versus-friction confounding; cross-day identifiability |
| Jung et al., arXiv:2610.10465, 2026 | MPPI; online choice among physical models; hardware on a Unitree Go2, including added mass and a disabled leg | After selection, one model is planned through; no continuous posterior in every rollout; no Acrobot; preprint |
| Du et al., JMRR, 2026 | MPPI; dual-EKF parameter updates; physical snake robot; compared with LQR | Covariance-in-the-rollout not reported; no swing-up; abstract only in this review |

Vahs et al. are explicit about the static-uncertainty failure mode. A wide prior that never changes is either too cautious or too brittle. Their particles move toward high-likelihood parameters, and performance improves as the payload length is learned. On hardware the unknown length has prior Uniform(0.3, 0.9) m and the paper states the length as 0.52 m. Damping can be estimated jointly. Simulation used 100 random runs of 3 repetitions in safe-control-gym. The hardware section does not give an integer trial count. A video is linked. Collisions are reported as absent in the runs they discuss.

That is enough to retire the claim "nobody has put physical-parameter learning inside robust MPPI, with uncertainty used in the rollouts, on a real robot."

## 7. Hardware evidence

Physical closed-loop MPPI with some form of model update:

- Vahs et al., 2026, Crazyflie payload, repeated simulation trials, hardware runs without a stated trial count.
- Jung et al., 2026, Unitree Go2, full runs shown, repeated-trial count not reported.
- Du et al., 2026, microsurgical snake, trial count not in the abstract.
- Hou et al., 2022, glass peeling, trial count not in the abstract.
- Williams et al., ICRA, 2017, neural dynamics and hardware driving. The abstract does not describe an online parameter posterior.

Underactuated swing-up with a predictive controller, on the open direct-drive pendulum, not on a belt:

- Alentev et al., arXiv:2505.05507, MPPI with a variational integrator at 500–700 Hz. The PDF that was read emphasizes simulation. A physical trial count was not found.
- Li et al., arXiv:2608.08952, offline identification plus acados NMPC. Organizer testing was 16 trials of 300 s per configuration on cells 201–204. Assisted acrobot mean uptime was 74.61 s. Acrobot scored zero on two cells. Seven trials ended on safety-limit exceptions. A 5 mNm passive-joint assist was used in development and is prohibited in evaluation.
- Burchard and Stark, arXiv:2504.05363, and Karydakis and Chatzilygeroudis, arXiv:2608.09272, report real-time NMPC swing-up for the same competition class.

The belt-driven remotely driven mechanism with hardware swing-up is Xin and Yamasaki, IEEE Transactions on Control Systems Technology, 2012 (Crossref date July 2012). The controller is energy shaping. No delay, torque-scale, friction, or backlash model is part of that controller. No MPPI paper in this search uses that mechanism.

No verified paper in this search handles multi-step actuator delay inside MPPI rollouts on a physical underactuated robot.

## 8. Findings already settled

- Nominal MPPI is a standard sampler. The 2017–2018 Williams papers are the foundation.
- Robust MPPI with a nominal/actual split and an ancillary tracker is published (Gandhi et al., 2021).
- Tube-style covariance steering around MPPI is published for linear stochastic systems (Balci et al., 2022).
- CVaR-MPPI and shielded MPPI are published (Yin et al., 2023, two papers).
- Changing the sampling distribution or the risk temperature is published and is not plant adaptation (Trevisan and Alonso-Mora, 2024; Yoon et al., 2023).
- Online physical-parameter beliefs inside MPPI, with safety constraints and hardware, are published (Vahs et al., 2026).
- Predictive swing-up of the direct-drive acrobot and pendubot is an active competition topic, and an identified model plus NMPC still fails safety limits on some cells (Li et al., 2026).
- Energy swing-up of a remotely driven, belt-coupled acrobot is published with hardware (Xin and Yamasaki, 2012).

## 9. Findings that remain open

No verified paper in this search jointly demonstrated:

- a path-integral or MPPI sampler;
- online estimation of a physical channel parameter;
- use of a parameter uncertainty inside the rollouts;
- an update of that uncertainty from data;
- a multi-step input delay;
- underactuated swing-up;
- repeated physical trials;
- on a belt-driven plant.

Also open, and more realistic for a bachelor thesis than a new robust-MPPI theorem:

- Which of delay, one lumped torque scale, viscous and Coulomb friction, and backlash are repeatable across days on this robot, from excitation that respects the cable limits.
- Whether scoring a few scenarios drawn from that cross-day spread changes swing-up relative to a single nominal model.
- The mounted torque-mode delay. The 55 ms figure supplied with the hardware context is an unmounted position-mode logger bound. It is not a measurement of the mounted channel.

## 10. Contradictions and methodological weaknesses

Li et al. show the main methodological trap. An identified model and a fast predictive controller can still lose on hardware because of friction, cell-to-cell variation, latency, and safety stops. A lower open-loop fit error is not, in that paper, a guarantee of swing-up.

Vahs et al. compare against a static robust MPPI that keeps sampling the original prior. That baseline is worse than the adapting particle controller on their quadrotor task. The result does not say that adaptation always wins. It says that, for a payload length that is constant but unknown, shrinking the belief helped. If the parameter is not separately identifiable, shrinking the belief onto one arbitrary split can be worse than keeping a static set. Their paper does not test that case.

Gandhi et al. correct the gap between nominal and actual state with a tracking controller. An acrobot has one torque and two joints. Part of the state error cannot be cancelled. Importing RMPPI unchanged can fail because of missing control authority. That failure was not found already documented on an acrobot in this search. It would have to be produced.

Several 2025–2026 records are preprints. Alentev et al., Li et al., Karydakis and Chatzilygeroudis, Burchard and Stark, and Jung et al. are in that class. A preprint can still be prior art. It is a weaker archival source than RA-L or IEEE Transactions on Control Systems Technology.

## 11. Novelty threats

The threat that actually binds is Vahs et al., 2026, not the citation count of Williams et al.

Any sentence of the form "we propose adaptive robust MPPI that learns physical parameters online, keeps a belief, and stays safe on hardware" describes their paper. Adding the words "identifiability-aware" is a real distinction only if the experiment shows a case their method gets wrong: two parameters that trade off, a belief that collapses onto the wrong split, and a static scenario set that does better. That experiment has not been done. Until it has, the distinction is a hypothesis.

LLA-MPPI blocks the nearby sentence "we select the physical model online and then run MPPI." Their selection is on a legged robot, and planning after selection is certainty-equivalent. It still removes the claim that online physical-model choice plus MPPI is untouched.

Xin and Yamasaki block "first belt-driven acrobot swing-up." Wiebe et al. and the 2025–2026 competition papers block "first predictive swing-up of an underactuated double pendulum."

## 12. Defensible contribution options

**Option B, recommended.** Fix the channel model before touching the robust-MPPI algorithm. Identify which parameters of this belt repeat across days. Build the scenario set from that spread, or drop the parameter. Compare three controllers on swing-up: energy shaping plus local balance (Xin and Yamasaki), MPPI with one nominal remote-drive model, and MPPI that scores a few scenarios of the repeatable parameters only. The algorithmic novelty is small on purpose. The paper is the identifiability result and the closed-loop consequence.

**Option A, only after a negative result against Vahs et al.** Implement their particle controller on this arm, with a parameter vector that is known to be confounded (torque scale versus friction, or delay versus lag). If the belief collapses and swing-up gets worse than a static scenario controller, then an identifiability gate is a contribution. If their controller works, Option A is not supported.

**Option C, fixed budget of sequences versus scenarios,** is a compute paper. It is interesting on the Jetson only after the scenario set is known to matter. It is not the first paper.

**Option D, timing-aware estimation,** is the right fallback if the mounted delay dominates and is stable. A fixed delay buffer plus a nominal model may then beat adaptation. That is a result. It is a smaller paper.

**Option E, abandon,** would be correct if the goal is a new robust-MPPI algorithm. It is not correct if the goal is the channel study, because that joint hardware setting was not found.

## 13. Recommended thesis claim

For this remotely driven belt Acrobot, report which of delay, one lumped torque scale, and friction are repeatable under safe excitation, and test whether MPPI rollouts scored on a scenario set sized by that cross-day spread swing the arm up more reliably than MPPI with a single nominal model and than the energy controller of Xin and Yamasaki, under the same torque, timing, and cable limits.

Do not claim a new adaptive robust MPPI. Do not estimate motor torque constant and belt efficiency as two numbers. Do not treat the unmounted 55 ms figure as the mounted delay.

## 14. Research questions and hypotheses

1. Which candidate channel model has the best held-out multi-step prediction: fixed delay; delay plus one torque scale; plus viscous and Coulomb friction; backlash only if the residuals require it?
2. Which of those parameters return, within a tolerance fixed before the second day, when the same safe excitation is repeated?
3. On hardware, with at least 20 trials each, in randomized order, does the scenario controller change success, time to upright, and cable-limit failures relative to nominal MPPI and to energy swing-up?

Hypothesis that would support adaptation: a parameter that repeats, and whose scenario spread changes swing-up. Hypothesis that would reject it: the parameter moves across days, or swing-up is unchanged once the nominal remote-drive model is used. Both are publishable if the protocol is fixed first.

## 15. Required algorithmic components

- Remote-drive rigid body, input along q1+q2.
- A delay line as a candidate, identified on the mounted torque-mode channel, not copied from the unmounted 55 ms bound.
- One torque scale, not two.
- Friction terms added only as the next rung.
- Scenario scoring only over parameters that passed the second-day test. The scenario set is the cross-day range. It is not the original wide prior left in place after the mean has moved.
- If no parameter passes, the controller is nominal MPPI plus the energy baseline. That is the fallback, not a failure of the thesis.
- A cable-limit stop that counts as a failed trial.

## 16. Required hardware experiments

- Mounted step and reversal tests with joint encoders and the current command on one clock. This measures delay.
- Safe excitation inside the shoulder cable limits already observed, about +1.37 and -1.21 turns from rest. Fit on day one. Repeat the protocol on day two.
- Only then swing-up trials.

The existing GPU timing result, median 4.84 ms at 768 sequences, says the nominal sampler fits in 20 ms. It does not say that a particle belief of the Vahs type will fit. Any scenario controller has to be timed on the Jetson before it is claimed to be real-time.

## 17. Mandatory baselines and ablations

- Energy swing-up of the remotely driven acrobot, plus a local balance law.
- Nominal MPPI, one remote-drive model, no scenarios.
- Static robust MPPI that samples the original prior and does not update it.
- Scenario MPPI whose set is the cross-day spread of repeatable parameters only.
- An ablation that updates the mean and keeps the original wide set. This is the double-counting case. It should be reported, not hidden.
- Do not add a new sampler, a new risk cost, or a new ancillary tracker in the same paper.

## 18. Evaluation protocol

Held-out prediction error by joint, training logs excluded, and the same score on the second day. Hardware: fraction of trials that reach and hold the upright region, time to get there, peak command, fraction of steps over 20 ms, fraction stopped by the cable. The trial is the unit. Every failure stays in the denominator. State the trial count before running. Twenty per controller is the minimum copied from the earlier plan. Li et al. used 16 trials of 300 s and still needed that count to see cell failures. A handful of swings will not support a paper.

## 19. Risks, falsifying conditions, and fallbacks

- If the mounted delay is a few milliseconds and stable, drop delay adaptation. Keep a fixed buffer if the data say so.
- If torque scale and friction trade off and neither repeats, do not adapt. The paper is the non-identifiability result plus nominal MPPI versus energy swing-up.
- If scenario MPPI misses the 20 ms deadline, the real-time claim is false. Reduce the scenario count or drop scenarios. Do not report laptop timing as Jetson timing.
- If nominal MPPI and energy swing-up match within the trial noise, the channel model did not earn a place in the controller. Report that.
- Falsifier for Option A: Vahs-style particles improve swing-up on this arm without an identifiability failure. Then there is no redesign to publish.

## 20. Recommended thesis titles

1. Which actuator-channel terms change swing-up? Held-out identification and scenario MPPI on a remotely driven Acrobot.
2. Repeatability of delay, torque scale, and friction on a belt-driven Acrobot, tested by scenario MPPI and energy swing-up.
3. Control-oriented model selection for the command-to-joint channel of a remotely driven Acrobot.

Avoid "adaptive robust MPPI" in the title.

## 21. Final recommendation

**Narrow. Outcome B.**

"Adaptive robust MPPI" is not an open method. Vahs et al., RA-L, 2026, already learn physical parameters online inside MPPI, propagate a particle belief, concentrate that belief, enforce a safety backup, and fly a quadrotor. The joint setting in the proposed sentence, with delay, a belt, underactuated swing-up, and repeated trials, was not found in this search. That remainder is an experimental paper about this channel. It is not a new controller family.

## 22. Verified reference list

The bibliography file `adaptive_robust_mppi_bibliography.bib` lists the works cited here. DOIs were resolved through OpenAlex or Crossref on 12 October 2026, except where a note says the source was an arXiv PDF.

## Answers to the ten required questions

1. **"Adaptive robust MPPI" is not novel.** Robust MPPI is Gandhi et al., 2021. Risk-sensitive MPPI is Yin et al., 2023. Parameter-robust MPPI with online learning is Vahs et al., 2026. The phrase now names a published method.

2. **Online physical-parameter learning inside robust MPPI is established.** Vahs et al. do it with SVGD particles, conformal safety, a backup trajectory, and Crazyflie hardware. The parameters are payload length and damping, not a belt delay.

3. **Uncertainty contraction after online estimation is established for MPPI in that paper.** Particles are transported toward high-likelihood parameters, and the authors argue against leaving the original wide prior fixed. It is not established for delay, torque gain, and friction on an underactuated mechanism. Adjacent Gaussian-process MPC, cited by Vahs et al., already exposes model uncertainty to a predictive controller outside the MPPI sampler.

4. **No verified paper in this search combined** multi-step input delay, online physical-parameter learning, robust scenario MPPI, underactuated swing-up, and repeated physical hardware validation.

5. **Adaptive sampling is not adaptive plant dynamics.** Trevisan and Alonso-Mora change the distribution from which control sequences are drawn. Vahs et al. change the parameters of the model that is rolled forward. A thesis that only retunes temperature, covariance, or the proposal has not adapted the plant.

6. **A lower prediction error does not, on the evidence in this search, reliably imply better predictive-control performance.** Li et al. identify a direct-drive pendulum and still record safety-limit stops and cells where the acrobot scores zero. Prediction error has to be reported. Swing-up statistics have to be reported separately.

7. **Motor torque gain and belt efficiency should not be estimated as two numbers from joint-angle data.** They enter the joint equation as one product. A fit can trade them, and a second day can report a different split with the same prediction. Estimate one scale.

8. **Keeping the original wide uncertainty set after moving its mean is the conservative case Vahs et al. write down as the reason to adapt the belief.** On their quadrotor it costs performance. On a poorly excited belt it can also be the safer choice, because concentrating the belief on a non-identifiable split is a different error. The ablation in section 17 is mandatory: mean update with the old wide set, versus a set cut down to the cross-day spread, versus no adaptation.

9. **Static robust MPPI is the better controller when** the second-day test says the parameter moves, when safe excitation cannot separate the parameters, or when extra scenarios miss the 20 ms deadline. Adaptation is the better controller when a parameter repeats and the static prior is so wide that the backup trajectory never attempts the swing. Vahs et al. show the second situation for a payload length. They do not show it for this belt.

10. **The minimum paper that is more than "MPPI applied to an Acrobot"** is the cross-day identifiability table for the channel, plus at least twenty physical swing-up trials of energy control, nominal MPPI, and scenario MPPI, with every failure kept. A new sampler, a new risk cost, or a new particle filter is not required, and under the prior art it is not available as the contribution.
