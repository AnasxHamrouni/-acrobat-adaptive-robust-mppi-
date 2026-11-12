# Robust and adaptive MPPI

> Written from abstracts on 12 Oct 2026. Some statements were corrected after the PDFs were read; for example, Gandhi et al. do report AutoRally hardware. Use [`lr-synthesis/claim_log.md`](lr-synthesis/claim_log.md) instead.

12 October 2026. Each entry below uses the paper's own abstract, or the PDF where noted. If the paper does not state a piece of hardware or a number, that piece is left out.

Nominal MPPI, the sampler with one fixed model, is Williams et al., "Information-Theoretic Model Predictive Control: Theory and Applications to Autonomous Driving," IEEE Transactions on Robotics, 2018. They derive the sampler and drive a vehicle on a dirt track. The papers below change that sampler.

## Literature review

### "Robust Model Predictive Path Integral Control: Analysis and Performance Guarantees," Gandhi, Vlahov, Gibson, Williams, and Theodorou, IEEE Robotics and Automation Letters, 2021

Robust means the controller keeps a nominal copy of the dynamics and the real dynamics, and a tracking controller pulls the real state toward the nominal one. Sampling is weighted with that tracker in mind. A safety rule limits how the nominal state is propagated.

Adaptive does not mean a physical parameter. The tracker is a placeholder. In simulation they used iterative linear-quadratic-Gaussian control and a contraction-metric controller.

Hardware is not stated past the topic of off-road navigation. The validation they describe is simulation.

The reported result is a bound on free-energy growth. The bound depends on how well constraints are met, how well the tracker works, and how large the sampling error is.

### "Constrained Covariance Steering Based Tube-MPPI," Balci, Bakolas, Vlahov, and Theodorou, American Control Conference, 2022

Robust means a covariance tube around the trajectory, with chance constraints, so disturbances are handled by shaping that tube. The plant in the paper is a linear stochastic system.

Adaptive does not appear. No robot parameter is updated.

Hardware is not stated. The demonstrations named in the abstract are an obstacle-avoidance problem and a circular-track path.

The reported result is that MPPI plus covariance steering can keep chance constraints on linear systems, where plain MPPI may not.

### "Risk-Aware Model Predictive Path Integral Control Using Conditional Value-at-Risk," Yin, Zhang, and Tsiotras, IEEE ICRA, 2023

Robust means the cost uses conditional value-at-risk. The average of the worst sampled outcomes drives the command, not the average of all outcomes. The dynamics are the original nonlinear model. They are not linearized.

Adaptive does not appear.

Hardware: simulations and experiments on an autonomous vehicle doing aggressive driving in cluttered scenes. The paper does not name the vehicle in the abstract. The controller runs at up to 80 Hz on a GPU.

The reported result is similar lap times to ordinary MPPI and significantly fewer collisions.

### "Shield Model Predictive Path Integral: A Computationally Efficient Robust MPC Method Using Control Barrier Functions," Yin, Dawson, Fan, and Tsiotras, IEEE Robotics and Automation Letters, 2023

Robust means a control-barrier shield against unpredicted disturbances and unmodeled dynamics. The shield also lets them use fewer parallel simulations, on a CPU.

Adaptive does not appear.

Hardware: an aggressive autonomous racing platform, both in simulation and on the platform.

The reported result is fewer constraint violations than the robust MPPI variants and stochastic MPC methods they compare against.

### "L1-Adaptive MPPI Architecture for Robust and Agile Control of Multirotors," Pravitra, Ackerman, Cao, Hovakimyan, and Theodorou, IEEE/RSJ IROS, 2020

Robust means an L1 adaptive controller wrapped around MPPI. MPPI still plans on the nominal multirotor model. The L1 law makes the real vehicle behave like that nominal model when the true dynamics differ.

Adaptive means that outer L1 law, not a parameter inside the MPPI samples.

Hardware: a simulated multirotor racing environment only.

The reported result is that the combined architecture recovers the behavior of the nominal model that MPPI is simulating.

### "Biased-MPPI: Informing Sampling-Based Model Predictive Control by Fusing Ancillary Controllers," Trevisan and Alonso-Mora, IEEE Robotics and Automation Letters, 2024

Robust, in their wording, means fewer failures caused by a bad sampling distribution. Ordinary MPPI draws noise around the previous input sequence and can get stuck. They derive MPPI for an arbitrary sampling distribution and mix classical and learned ancillary controllers into the samples.

Adaptive means that sampling distribution. The dynamics model is not updated.

Hardware: the abstract says simulated and real-world tests. It does not name the robot. The abstract sentence is incomplete in the record that was retrieved.

The reported result, as stated, is more informative samples and fewer local minima than sampling around the previous input.

### "Adaptive Risk Sensitive Path Integral for Model Predictive Control via Reinforcement Learning," Yoon, Tao, Kim, Hovakimyan, and Voulgaris, Mediterranean Conference on Control and Automation, 2023

Robust means a risk-sensitive path-integral cost, so the controller can be more or less willing to accept risky samples.

Adaptive means the risk level and the noise strength. A reinforcement-learning policy chooses them. The internal dynamics model stays nominal.

Hardware: simulation only, in environments that include disturbances.

The reported result is better performance than standard MPPI in those simulations.

### "Residual-Conservative Model Predictive Path Integral Control," Yoon and Kim, arXiv:2607.06950, 2026

This is a preprint.

Robust means the safety margin tightens when the gap between predicted and executed motion is large, and the MPPI temperature rises so the controller trusts the sampled costs less.

Adaptive means those margins and that temperature, from the residual. A slower loop can also refine the model. The abstract's tested mechanism is the residual acting on margins and temperature.

Hardware: none. Simulations of a linear point mass and a planar two-link arm.

The reported result is a better safety margin, success rate, and control effort than ordinary MPPI when the model and the plant disagree.

### "DA-MPPI: Disturbance-Aware Model Predictive Path Integral via Active Disturbance Estimation and Compensation," Zhang, Su, Yang, and Li, IEEE/RSJ IROS, 2025

Robust means unknown disturbances are estimated and written into the model that MPPI rolls forward, instead of assuming the disturbance enters in one simple way.

Adaptive means that disturbance estimate, from an extended high-order sliding-mode observer. It is not a named friction or delay parameter.

Hardware: none. AirSim only.

The reported result against plain MPPI, in four scenarios, is a lower mean tracking error by 8.0%, 17.7%, 6.17%, and 12.9%, and a lower spread of that error by 11.5%, 26.0%, 10.4%, and 9.2%.

### "Information Theoretic MPC for Model-Based Reinforcement Learning," Williams, Wagener, Goldfain, Drews, Rehg, Boots, and Theodorou, IEEE ICRA, 2017

Robust is not a separate mechanism in this paper.

Adaptive means the rollout model can be a neural network trained on data from the system.

Hardware: cart-pole swing-up and quadrotor navigation in simulation, and aggressive driving on hardware.

The reported result is high performance using only data collected from the system. The abstract does not give a numeric score.

### "Robotic Manipulation Planning for Automatic Peeling of Glass Substrate Based on Online Learning Model Predictive Path Integral," Hou, Wang, Zou, and Zhou, Sensors, 2022

Robust is not stated as a risk or tube method. Uncertainty of the real peel is handled by updating the model.

Adaptive means a neural model pretrained in simulation, then tuned online on measurements from the peeling experiments. MPPI plans with that model.

Hardware: glass-substrate peeling experiments. The robot model is not named in the abstract.

The reported result is that the method was validated on those peeling tasks. The abstract does not give a numeric score.

### "Dual-EKF System Identification and Model Predictive Path Integral Control of a Retinal Microsurgical Robot," Du, Esfandiari, Wei, Jinno, Gehlbach, Munawar, Kazanzides, and Iordachita, Journal of Medical Robotics Research, 2026

Robust is the authors' word for MPPI beating LQR on coupled axes. A robust scenario set is not described in the abstract.

Adaptive means pitch and yaw parameters of a mass-spring-damper model, estimated together with the state by a dual extended Kalman filter. The abstract does not say that the filter's covariance is sampled inside MPPI.

Hardware: the Improved Integrated Robotic Intraocular Snake (I2RIS), a retinal microsurgical robot, on trajectory tracking.

The reported result is that MPPI performed better than LQR on the coupled pitch-yaw motion. No numeric error is given in the abstract. The full paper was not read.

### "Parameter-Robust MPPI for Safe Online Learning of Unknown Parameters," Vahs, Choi, Schmid, Tumova, and Fan, IEEE Robotics and Automation Letters, 2026

Robust means parameter samples from the current belief are checked for safety, and a backup trajectory is optimized beside the performance trajectory. Safety uses conformal prediction.

Adaptive means a particle belief over physical parameters, moved online by Stein variational gradient descent. The particles concentrate as data arrive. On the hardware the unknown parameter is the payload cable length, with a prior from 0.3 m to 0.9 m. The paper states the length as 0.52 m. A second setting also estimates two damping coefficients.

Hardware: simulation on a cart-pole and a quadrotor in safe-control-gym, 100 random simulations of three runs each, with 500 sequences for the nominal plan and 500 for the robust plan. The physical robot is a Crazyflie 2.1 brushless with a 23 g cable-suspended payload (vehicle mass 41.1 g), at 30 Hz, tracking a 1.5 m square among three obstacles. The paper does not state how many hardware flights were flown. Details are from the PDF of arXiv:2601.02948v1, which is the preprint of this journal article.

The reported result in simulation is higher success and lower tracking error than nominal MPPI, a robust MPPI that keeps the original prior fixed, and a Gaussian-process MPC. On the Crazyflie, the paper reports no collisions in the runs it discusses, and shortcuts through the obstacles only once the length estimate is good.

### "LLA-MPPI: Rapidly Adaptive Whole-Body Control of Legged Robots with GPU-Accelerated Parallel Simulations," Jung, AL-Sunni, Alvarez-Padilla, Manchester, Liu, and Dolan, arXiv:2610.10465, 2026

This is a preprint.

Robust is not a tube or a tail-risk cost. A bank of simulators with different mass or structure is kept, and the one that matches recent motion is selected.

Adaptive means that selection, from windowed prediction error. MPPI then plans through the selected simulator only.

Hardware: a Unitree Go2. The paper reports walking with a payload added during the run, walking after one leg is disabled, and pushing a box while the mass increases. In four simulated tasks the success rate is 97.5%, against 74% for the strongest baseline and 98.5% for an oracle that knows the true model. A repeated-trial count for the hardware runs is not stated. Code and video are at https://lla-control.github.io.

## Interpretation

The papers split into three code changes on top of ordinary MPPI.

One group leaves the dynamics model alone and adds a guard. That is Gandhi's tracker, Balci's tube, the CVaR cost, and the racing shield. On this arm, the CVaR cost and a shield on the shoulder cable limits are the guards that match hardware you already have. Gandhi's tracker assumes a controller can pull the real state back to the nominal state. This arm has one motor and two joints, so that assumption has to be checked before the method is blamed or credited. Balci's tube is derived for linear systems.

A second group changes only how the random sequences are drawn, or how sharp the weights are. That is Biased-MPPI, the 2023 risk-and-noise paper, and the residual-temperature preprint. The model of the belt does not change. These are the methods to use if the experiment is about tuning the sampler.

A third group changes the model that is rolled forward. A neural model, an online peel model, a disturbance observer, a dual EKF, a bank of simulators, or Vahs's particle belief. Vahs et al. are the only paper here that both updates a physical parameter and scores samples of the uncertainty inside the plan, on a physical robot. The parameter is a payload length, not a belt. Their hardware loop is 30 Hz with 500 sequences for each of two plans. This Jetson has been timed at 768 sequences of one model inside 20 ms. Adding their particle layer is a new timing test.

For a first hardware experiment, run ordinary MPPI, then one published change and nothing else: either the CVaR weights or the cable-limit shield. Same cost, same 768 sequences, same stop on the cable. The result is what that published method does on this arm.

A claim about tuning is the step after that run, and only if the run shows a concrete defect, such as the tail-risk weights refusing to swing or the shield stopping the arm too early. The paper is then the measured rule for that knob. It is not a new controller.
