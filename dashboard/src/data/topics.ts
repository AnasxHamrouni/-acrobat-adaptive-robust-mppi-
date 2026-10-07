import type { Topic } from "../types";

export const topics: Topic[] = [
  {
    id: "T01",
    authorRank: 1,
    title: "Control-oriented model selection of the mounted actuator channel",
    status: "Recommended primary topic",
    shortClaim:
      "Determine which low-order command-to-joint model is necessary and sufficient for prediction and closed-loop swing-up: transport delay, delay plus lag, effective torque scale, friction, dead zone, backlash, or belt compliance.",
    scores: {
      novelty: 4,
      researchNeed: 5,
      hardwareFit: 5,
      feasibility: 4,
      evidenceStrength: 5,
      publicationPotential: 4,
      saturationRisk: 3,
      hardwareDependencyRisk: 3,
    },
    gapStatus: "Plausible",
    gapNote:
      "The need for a smallest sufficient actuator model is real on this rig. It is not a confirmed gap. Alentev et al. (L16) already run MPPI on an Acrobot, and Li et al. (L18) already identify base parameters and friction on a quasi-direct-drive CloudPendulum before NMPC. The remaining opening is the belt-driven torque-mode channel: delay, lumped scale, backlash, and compliance, tied to capture. No systematic search of IEEE Xplore or Scopus is stored here.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Weak",
        note: "Nested model comparison, held-out prediction, and information criteria are established tools. The method contribution is the protocol’s control-oriented stopping rule, not a new estimator.",
      },
      {
        kind: "Empirical",
        level: "Primary contribution",
        note: "Which command-to-joint effects change repeated swing-up and capture on a mounted belt drive is the defensible product.",
      },
      {
        kind: "Application",
        level: "Supporting",
        note: "The Acrobot is the specimen. The claim has to travel to other low-cost belt- and gear-driven joints, or it becomes a single-motor report.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Not a contribution",
        note: "No public dataset or shared benchmark is part of the claim unless trajectories and the protocol are actually released.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Supporting",
        note: "A tie among reasonable models is still a result if it shows that a fixed FIFO and a lumped gain are sufficient.",
      },
      {
        kind: "Engineering",
        level: "Supporting",
        note: "Mounted torque-mode logging, synchronized timestamps, and a reusable selection checklist are engineering contributions, not the paper’s lead claim.",
      },
    ],
    noveltyRisk:
      "It becomes a narrow motor-identification report if it only estimates one actuator. Li et al. already did base-parameter identification for a different Acrobot. Tie model selection to closed-loop consequences on this belt drive, and do not repeat VIMPPI’s integrator result as the contribution.",
    falsifyingResult:
      "All reasonable models perform similarly on held-out data and in control. This remains useful if it establishes that a fixed FIFO and a lumped gain are sufficient.",
    formulationStops: [
      "If timestamps cannot be synchronized, do not claim a physical delay estimate.",
      "Do not split motor torque gain and belt efficiency into two identified parameters. They multiply the same input path.",
    ],
    requiresExternalEncoders: true,
    encoderNote:
      "Joint angle independent of the motor encoder, with timestamps aligned to commands, is required before a delay claim is believable. Orbis encoders are in bring-up and are not in the control loop.",
    requiresGpuKernel: false,
    gpuNote:
      "The study uses the existing planner and controller comparisons. A new CUDA kernel is not the object of study.",
    survivesNegativeResult: true,
    negativeResultNote:
      "A null model-selection result still answers which complexity is unnecessary. That is a boundary result, not a failed thesis, if the comparison was pre-declared.",
    experimentIds: ["E01", "E02", "E06", "E09"],
    priorArtIds: ["L02", "L03", "L08", "L10", "L16", "L18", "L19", "L20", "L21"],
    suggestedVenues: [
      "IEEE/ASME Transactions on Mechatronics",
      "IEEE Transactions on Control Systems Technology",
      "Control Engineering Practice",
    ],
    sections: [
      {
        heading: "Why it matters beyond this Acrobot",
        paragraphs: [
          "Low-cost belt- and gear-driven joints are often controlled with nominal rigid-body equations even when actuator timing and transmission effects dominate the prediction error. The useful evidence is the smallest model worth identifying, not a longer parameter vector.",
        ],
        items: [
          "Low-cost robot-joint commissioning",
          "Rehabilitation and pendular mechanisms",
          "Passively jointed booms",
          "Cable-driven devices",
          "Edge controllers that use inexpensive actuators",
        ],
      },
      {
        heading: "Hardware use",
        paragraphs: [
          "Use mounted torque-mode commands, external joint encoders, synchronized timestamps, and current and voltage logging. Fit nested input-channel models, validate them on held-out trajectories, then measure their effect on swing-up and capture.",
        ],
      },
      {
        heading: "Comparisons inside the topic",
        items: [
          "Mounted torque steps at several amplitudes",
          "Direction reversals",
          "Safe chirp or multisine excitation",
          "Passive swing",
          "Low-amplitude active excitation",
          "Full swing-up commands",
          "Held-out prediction tests",
          "Controller tests with each candidate model",
        ],
      },
      {
        heading: "Metrics",
        items: [
          "One-step prediction error",
          "Multi-step prediction error",
          "Cross-validated NRMSE",
          "Estimated delay distribution",
          "Residual autocorrelation",
          "Swing-up success",
          "Capture time",
          "Upright dwell time",
          "Mechanical energy gained per cycle",
          "Current saturation",
        ],
      },
    ],
  },
  {
    id: "T02",
    authorRank: 2,
    title: "Identifiability map for a delayed underactuated mechanism",
    status: "Strong alternative",
    shortClaim:
      "Establish which combinations of delay, effective torque gain, and friction can be identified safely from passive swing, excitation, and task data, and which parameters must remain uncertainty rather than be adapted.",
    scores: {
      novelty: 4,
      researchNeed: 5,
      hardwareFit: 5,
      feasibility: 4,
      evidenceStrength: 4,
      publicationPotential: 4,
      saturationRisk: 3,
      hardwareDependencyRisk: 3,
    },
    gapStatus: "Plausible",
    gapNote:
      "Base-parameter identifiability for serial robots is classical, and Li et al. (L18) already refuse to estimate every link parameter on a physical Acrobot. Vahs et al. (L15) already adapt a parameter belief inside robust MPPI on a quadrotor payload. The remaining question is the empirical map for delay plus lumped input scale on this belt drive. That map is plausible, not confirmed.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Already occupied",
        note: "Minimum inertial parameter sets and exciting trajectories are classical. Profile likelihood and condition numbers are tools, not the contribution.",
      },
      {
        kind: "Empirical",
        level: "Primary contribution",
        note: "Which lumped parameters repeat across passive swing, calibration, and swing-up is the product.",
      },
      {
        kind: "Application",
        level: "Supporting",
        note: "The underactuated belt drive is the specimen. The reusable statement is which effects must stay in the uncertainty set.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Not a contribution",
        note: "No new benchmark is claimed.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Primary contribution",
        note: "Showing that a combination is not repeatably identifiable is a successful result. It is the reason to stop adaptation.",
      },
      {
        kind: "Engineering",
        level: "Weak",
        note: "The fitting pipeline is supporting work.",
      },
    ],
    noveltyRisk:
      "The topic collapses into a generic identifiability tutorial if it does not use this actuator’s delay and the one-path product of motor gain and belt efficiency.",
    falsifyingResult:
      "No candidate parameter combination is repeatably identifiable under safe excitation. The useful conclusion is then to stop adaptation and retain static robust scenarios.",
    formulationStops: [
      "Do not adapt mass, center of mass, inertias, backlash, or belt compliance in the first parameter set.",
      "Do not report separate motor-gain and belt-efficiency estimates as if both were observed.",
    ],
    requiresExternalEncoders: true,
    encoderNote:
      "Repeatable joint-side identification needs a measurement that is not only the differentiated motor encoder.",
    requiresGpuKernel: false,
    gpuNote: "Identifiability can be assessed from logged trajectories and does not require the GPU kernel.",
    survivesNegativeResult: true,
    negativeResultNote:
      "Non-identifiability is the result that protects the thesis from an invalid adaptive controller.",
    experimentIds: ["E01", "E03", "E05", "E09"],
    priorArtIds: ["L08", "L09", "L10", "L15", "L18", "L19"],
    suggestedVenues: [
      "IEEE Transactions on Control Systems Technology",
      "Control Engineering Practice",
      "IEEE Transactions on Instrumentation and Measurement",
    ],
    sections: [
      {
        heading: "Why it matters beyond this Acrobot",
        paragraphs: [
          "Adaptive controllers often estimate a larger parameter vector than the excitation can support. That produces drift and unjustified confidence on any mechanism where input scale, inertia, friction, and delay trade off.",
        ],
      },
      {
        heading: "Parameterization to test first",
        paragraphs: [
          "Motor gain and belt efficiency multiply the same input path and should normally be one effective torque scale. Input scale and inertia can also trade off in acceleration data.",
        ],
        items: [
          "Recommended initial set: discrete delay bin; lumped effective input scale",
          "Optional if supported: effective elbow viscous friction; effective elbow Coulomb friction",
          "Keep as nuisance at first: separate motor torque gain; separate belt efficiency; mass; center of mass; inertias; backlash; belt compliance",
        ],
      },
      {
        heading: "Comparisons",
        items: [
          "Compare passive swing, calibration excitation, and swing-up datasets",
          "Fit nested parameter sets",
          "Compute profile likelihood or cost surfaces",
          "Compare estimates across runs",
          "Validate on withheld trajectories",
        ],
      },
      {
        heading: "Metrics",
        items: [
          "Regressor condition number",
          "Parameter confidence interval",
          "Confidence-set volume",
          "Estimate bias in simulation",
          "Across-run repeatability",
          "Prediction coverage",
          "Closed-loop benefit",
        ],
      },
    ],
  },
  {
    id: "T03",
    authorRank: 3,
    title: "Fixed-budget allocation between MPPI sequences and plant scenarios",
    status: "Strong fallback or companion study",
    shortClaim:
      "Determine how a fixed 20 ms propagation budget should be divided between candidate control sequences and uncertain plant models.",
    scores: {
      novelty: 3,
      researchNeed: 4,
      hardwareFit: 5,
      feasibility: 5,
      evidenceStrength: 4,
      publicationPotential: 3,
      saturationRisk: 3,
      hardwareDependencyRisk: 2,
    },
    gapStatus: "Plausible",
    gapNote:
      "Sample-efficient CEM, learned MPC proposals, and robust MPPI already exist. VIMPPI (L16) already spends a fixed sample budget on a longer horizon by enlarging the integrator step, which is a neighboring allocation question, not a sequence-versus-plant comparison. The plant-scenario split remains plausible and is not confirmed as unoccupied.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Weak",
        note: "A grid is not a new algorithm. An allocation heuristic, convergence indicator, or stopping rule would be the only method increment, and it is not yet specified.",
      },
      {
        kind: "Empirical",
        level: "Primary contribution",
        note: "Whether sequences or plant scenarios buy more swing-up reliability at a fixed budget is the result.",
      },
      {
        kind: "Application",
        level: "Supporting",
        note: "The Acrobot makes the plant-scenario axis concrete. The question is the edge budget, not Acrobot swing-up itself.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Not a contribution",
        note: "The sequence and plant grid is an experiment design, not a community benchmark.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Supporting",
        note: "If one plant and more sequences always dominate, that boundary is useful and may still need a second contribution for a paper.",
      },
      {
        kind: "Engineering",
        level: "Supporting",
        note: "Measuring the real deadline distribution is engineering. Raw Jetson throughput is not the claim.",
      },
    ],
    noveltyRisk:
      "A grid search alone may be viewed as benchmarking. Strengthen it with an allocation heuristic, convergence indicator, or reproducible stopping rule.",
    falsifyingResult:
      "One plant with more sequences always dominates. This would be a useful boundary result but may need a second contribution for publication.",
    formulationStops: [
      "Do not compare configurations that hide unequal propagation counts.",
      "Do not call the largest configuration that once finished under 20 ms the answer. Use the Pareto knee.",
      "Do not report CPU timings as GPU-kernel results. The kernel is not implemented.",
    ],
    requiresExternalEncoders: false,
    encoderNote:
      "The broad grid is a simulation study. Hardware validation can use the existing sensing path. External encoders are not required to answer the allocation question.",
    requiresGpuKernel: false,
    gpuNote:
      "The 20 ms figure is the Jetson control deadline. The grid can be run as a propagation-count study without a new CUDA kernel. Deadline-miss claims must name the implementation that was actually timed. The GPU kernel is unfinished, and implementing it is not this topic.",
    survivesNegativeResult: true,
    negativeResultNote:
      "A boundary in which more sequences always win is still a thesis result. Publication as a standalone letter is weaker unless a second contribution is added.",
    experimentIds: ["E04", "E06"],
    priorArtIds: ["L01", "L04", "L11", "L12", "L16"],
    suggestedVenues: [
      "IEEE Robotics and Automation Letters",
      "IEEE Embedded Systems Letters",
      "Control Engineering Practice",
    ],
    sections: [
      {
        heading: "Why it matters beyond this Acrobot",
        paragraphs: [
          "Edge deployment forces a choice about what computation is for. More sequences improve the optimization. More plant scenarios improve robustness. Throughput alone does not answer the allocation.",
        ],
      },
      {
        heading: "Grid",
        items: [
          "Sequence counts: 192, 384, 768, 1536",
          "Plant counts: 1, 3, 5, 9",
          "Compare configurations at equal, or explicitly reported, total propagation count",
        ],
      },
      {
        heading: "Metrics",
        items: [
          "Planning-time distribution",
          "Deadline misses",
          "Swing-up success",
          "Capture probability",
          "First applied torque variance",
          "Effective softmax sample size",
          "Worst-scenario cost",
          "Scenario violations",
          "Energy per successful trial",
        ],
      },
    ],
  },
  {
    id: "T04",
    authorRank: 4,
    title: "Timing-aware state estimation for sampling MPC",
    status: "Strong alternative",
    shortClaim:
      "Quantify the separate effects of actuator delay, sensor timestamp error, velocity-estimator phase lag, and differentiated-angle noise on MPPI.",
    scores: {
      novelty: 4,
      researchNeed: 5,
      hardwareFit: 5,
      feasibility: 5,
      evidenceStrength: 5,
      publicationPotential: 4,
      saturationRisk: 2,
      hardwareDependencyRisk: 3,
    },
    gapStatus: "Plausible",
    gapNote:
      "Observers and input-delay estimation already exist as methods. The plausible contribution is the measured split between actuator delay and estimator phase on this sampling controller. That split is not a confirmed literature gap.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Already occupied",
        note: "Finite differences, alpha-beta observers, and Kalman-style observers are classical. Do not claim a new filter.",
      },
      {
        kind: "Empirical",
        level: "Primary contribution",
        note: "How much of the apparent delay is the actuator, the timestamp, or the velocity estimate is the result that changes the model.",
      },
      {
        kind: "Application",
        level: "Supporting",
        note: "Position-only encoders are common on low-cost joints. The Acrobot is the closed-loop specimen.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Not a contribution",
        note: "No dataset claim.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Supporting",
        note: "If estimator choice does not move capture, the actuator channel has to carry the explanation. That boundary is useful.",
      },
      {
        kind: "Engineering",
        level: "Supporting",
        note: "Timestamp alignment and a logged estimator comparison are required measurements.",
      },
    ],
    noveltyRisk: "It must remain a control-impact study rather than a generic filter comparison.",
    falsifyingResult:
      "Estimator choice does not change prediction residuals or capture, once actuator timing is modeled. That would move the thesis back to the actuator channel rather than invalidate the measurement effort.",
    formulationStops: [
      "Do not attribute encoder phase lag to the motor.",
      "Do not publish a filter horse-race that never closes the swing-up loop.",
    ],
    requiresExternalEncoders: true,
    encoderNote:
      "The topic is about timestamp error and differentiated position. External encoders are the planned joint sensors and are not yet in the loop.",
    requiresGpuKernel: false,
    gpuNote: "The controller can be the existing MPPI. The kernel is not required.",
    survivesNegativeResult: true,
    negativeResultNote:
      "A null effect of the estimator is a boundary: it says the remaining error should be sought in the actuator or transmission.",
    experimentIds: ["E01", "E07", "E06", "E09"],
    priorArtIds: ["L01", "L10"],
    suggestedVenues: [
      "IEEE Transactions on Instrumentation and Measurement",
      "IEEE Transactions on Control Systems Technology",
      "Control Engineering Practice",
    ],
    sections: [
      {
        heading: "Why it matters beyond this Acrobot",
        paragraphs: [
          "Position-only encoders are common in low-cost systems. Differentiation and filtering add noise and delay that can be charged, incorrectly, to the actuator.",
        ],
      },
      {
        heading: "Estimators to compare",
        items: [
          "Raw finite difference",
          "Causal low-pass differentiated velocity",
          "Alpha-beta observer",
          "Extended-state or Kalman-style observer",
          "Delay-aware observer",
        ],
      },
      {
        heading: "Metrics",
        items: [
          "Velocity RMSE",
          "Phase lag",
          "Effective estimator latency",
          "Prediction residual",
          "Swing-up success",
          "Capture success",
          "Upright dwell",
          "Command high-frequency content",
        ],
      },
    ],
  },
  {
    id: "T05",
    authorRank: 5,
    title: "Systematic mismatch attribution across planar model, MuJoCo, and hardware",
    status: "Strong alternative",
    shortClaim:
      "Rank which mismatch sources actually dominate closed-loop performance: delay, torque scale, friction, backlash, compliance, three-dimensional inertia products, or center-of-mass and frame error.",
    scores: {
      novelty: 3,
      researchNeed: 4,
      hardwareFit: 5,
      feasibility: 5,
      evidenceStrength: 4,
      publicationPotential: 4,
      saturationRisk: 2,
      hardwareDependencyRisk: 3,
    },
    gapStatus: "Plausible",
    gapNote:
      "Sim-to-real discussions are common. A pre-declared sensitivity rank across the planar planner, MuJoCo, and the mounted arm is a plausible empirical contribution. It is not confirmed as unoccupied, and a narrative transfer story would not count.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Weak",
        note: "One-factor sensitivity and held-out validation are standard. The protocol has to be fixed before looking at the rank.",
      },
      {
        kind: "Empirical",
        level: "Primary contribution",
        note: "The ranked list of mismatch sources that move closed-loop capture is the contribution.",
      },
      {
        kind: "Application",
        level: "Supporting",
        note: "The belt-driven arm supplies the hardware residuals. The claim is the ranking method’s result, not the arm itself.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Weak",
        note: "A released residual set could become a small benchmark later. It is not the current claim.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Supporting",
        note: "A flat ranking, where no single mismatch dominates, still tells the project to stop broad domain randomization.",
      },
      {
        kind: "Engineering",
        level: "Supporting",
        note: "Aligned logs from the planar model, MuJoCo, and hardware are the enabling artifact.",
      },
    ],
    noveltyRisk:
      "The work must use a controlled sensitivity and validation protocol rather than a narrative sim-to-real discussion.",
    falsifyingResult:
      "The ranking is unstable across tasks, so no mismatch source can be singled out. Report that instability instead of forcing a story.",
    formulationStops: [
      "Do not randomize every parameter and call the cloud of outcomes an attribution.",
      "MuJoCo is an evaluator. It is not inside the MPPI rollouts.",
    ],
    requiresExternalEncoders: true,
    encoderNote:
      "Hardware residuals need joint measurements. External encoders are the intended source and are not yet in the loop.",
    requiresGpuKernel: false,
    gpuNote: "Attribution does not require the GPU kernel.",
    survivesNegativeResult: true,
    negativeResultNote:
      "An unstable or flat ranking is still evidence against unfocused domain randomization.",
    experimentIds: ["E01", "E02", "E08", "E09"],
    priorArtIds: ["L03", "L04", "L14", "L16", "L18", "L20"],
    suggestedVenues: [
      "IEEE Robotics and Automation Letters",
      "IEEE Transactions on Control Systems Technology",
      "Control Engineering Practice",
    ],
    sections: [
      {
        heading: "Why it matters beyond this Acrobot",
        paragraphs: [
          "Broad domain randomization is difficult to justify without evidence about which uncertainties matter. A ranked attribution study can decide where identification effort goes.",
        ],
      },
      {
        heading: "Hierarchy",
        items: [
          "Planar planner on a planar evaluator",
          "Planar planner on a MuJoCo evaluator",
          "Planar planner on mounted hardware",
          "One-factor mismatch injection",
          "Combined-mismatch validation",
        ],
      },
      {
        heading: "Metrics",
        items: [
          "Sensitivity index",
          "Closed-loop performance loss",
          "Applied-torque disagreement",
          "Residual signature",
          "Ranking stability across tasks",
          "Success probability",
        ],
      },
    ],
  },
  {
    id: "T06",
    authorRank: 6,
    title: "Safe commissioning and fault-supervision layer",
    status: "Required enabler; weak primary novelty",
    shortClaim:
      "Develop and test an independent constraint and stop layer for current, torque rate, cable wrap, stale encoder data, and planning deadline failures.",
    scores: {
      novelty: 2,
      researchNeed: 5,
      hardwareFit: 4,
      feasibility: 5,
      evidenceStrength: 5,
      publicationPotential: 3,
      saturationRisk: 4,
      hardwareDependencyRisk: 2,
    },
    gapStatus: "Saturated",
    gapNote:
      "Control barrier functions, safety filters, and supervisory control are a mature method family. This layer is required before hardware trials. It is a weak primary research claim.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Already occupied",
        note: "CBF-QP safety filters and supervisory interlocks are established. Do not claim a new safety theory.",
      },
      {
        kind: "Empirical",
        level: "Supporting",
        note: "Fault-injection latencies on this rig are useful evidence for the thesis, not a new safety principle.",
      },
      {
        kind: "Application",
        level: "Weak",
        note: "Cable wrap, stale SPI, and a missed 20 ms deadline are specific hazards. Specificity alone is not novelty.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Not a contribution",
        note: "No benchmark claim.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Weak",
        note: "A supervisor that fails fault injection is an engineering defect, not the intended scientific product.",
      },
      {
        kind: "Engineering",
        level: "Primary contribution",
        note: "An independent stop path is the contribution, and it should be paired with identification or excitation rather than offered as the sole claim.",
      },
    ],
    noveltyRisk:
      "CBF, safety filters, and supervisory control are mature. Combine this with actuator identification or safe excitation rather than making it the sole claim.",
    falsifyingResult:
      "Injected faults pass through the supervisor. Fix the layer before any novelty claim. Do not write the pass-through up as a contribution.",
    formulationStops: [
      "Do not claim formal safety unless the model, measurement, and feasibility assumptions are actually verified.",
      "No hardware test runs without this independent stop path.",
    ],
    requiresExternalEncoders: false,
    encoderNote:
      "The layer must detect stale external-encoder data, but it can be built and fault-injected before the Orbis sensors are in the loop.",
    requiresGpuKernel: false,
    gpuNote: "Deadline-miss detection watches the planner clock. It does not require a new GPU kernel.",
    survivesNegativeResult: false,
    negativeResultNote:
      "A failed stop layer is not a usable negative result. It means the hardware campaign is not safe to run.",
    experimentIds: ["E09"],
    priorArtIds: ["L06", "L07", "L13"],
    suggestedVenues: ["Control Engineering Practice", "IEEE Robotics and Automation Letters"],
    sections: [
      {
        heading: "Why it still has to be built",
        paragraphs: [
          "Sampling costs and torque clipping do not guarantee a safe response to stale measurements, missed deadlines, cable wrap, or an invalid state estimate.",
        ],
      },
      {
        heading: "Faults to inject",
        items: [
          "Stale encoder",
          "Missing message",
          "Planning deadline overrun",
          "NaN or invalid state",
          "Wrap-limit approach",
          "Current saturation",
          "Torque-rate violation",
        ],
      },
      {
        heading: "Metrics",
        items: [
          "Detection latency",
          "Stop latency",
          "Unsafe-command pass-through",
          "False stop rate",
          "Recovery rate",
        ],
      },
    ],
  },
  {
    id: "T07",
    authorRank: 7,
    title: "Safe excitation scheduling for identification",
    status: "Valuable but potentially too large",
    shortClaim:
      "Compare pre-task calibration, passive-only updating, and task-embedded probing under hard safety limits.",
    scores: {
      novelty: 3,
      researchNeed: 5,
      hardwareFit: 4,
      feasibility: 3,
      evidenceStrength: 4,
      publicationPotential: 4,
      saturationRisk: 3,
      hardwareDependencyRisk: 4,
    },
    gapStatus: "Plausible",
    gapNote:
      "Persistent excitation and safe exploration are established. A three-way comparison under this rig’s current, wrap, and cable limits is plausible and may be too large for the thesis if it grows into dual control.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Already occupied",
        note: "Optimal excitation, information-gain MPC, and safe model-based exploration already exist. Full dual control is out of scope.",
      },
      {
        kind: "Empirical",
        level: "Primary contribution",
        note: "Only if the study stays a comparison of three short, guarded schedules.",
      },
      {
        kind: "Application",
        level: "Supporting",
        note: "Underactuated swing-up suppresses the excitation that identification wants. That tension is real and not unique to this arm.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Not a contribution",
        note: "No benchmark claim.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Supporting",
        note: "If the three schedules produce the same identifiable set, passive data may be enough. That is useful and smaller than a new excitation theory.",
      },
      {
        kind: "Engineering",
        level: "Supporting",
        note: "Guarded calibration motions are part of commissioning.",
      },
    ],
    noveltyRisk:
      "Full dual control, belief-space planning, and information-gain MPC would be too large for the thesis. Use short guarded calibration motions first.",
    falsifyingResult:
      "The three schedules do not change which parameters are identifiable. Keep the smallest safe schedule and do not add probing to the swing-up.",
    formulationStops: [
      "Stop if the design becomes belief-space planning or dual control.",
      "Do not run task-embedded probing before the independent supervisor exists.",
    ],
    requiresExternalEncoders: true,
    encoderNote: "Identification quality depends on joint measurements that are still in bring-up.",
    requiresGpuKernel: false,
    gpuNote: "Excitation scheduling does not require the GPU kernel.",
    survivesNegativeResult: true,
    negativeResultNote:
      "A tie among schedules is a usable boundary. The topic can still fail the thesis calendar because the design is easy to over-expand.",
    experimentIds: ["E01", "E03", "E09"],
    priorArtIds: ["L06", "L09", "L13"],
    suggestedVenues: [
      "IEEE Transactions on Control Systems Technology",
      "Control Engineering Practice",
    ],
    sections: [
      {
        heading: "Why it matters beyond this Acrobot",
        paragraphs: [
          "Regulation and balance suppress excitation, while identification needs informative motion. Commissioning has to balance learning against safety and task performance on any underactuated or contact-limited mechanism.",
        ],
      },
      {
        heading: "Scope that stays inside a thesis",
        items: [
          "Pre-task calibration",
          "Passive-only updating",
          "Task-embedded probing",
          "Hard limits on current, torque rate, and cable wrap",
        ],
      },
    ],
  },
  {
    id: "T08",
    authorRank: 8,
    title: "Energy-aware input shaping under uncertain timing",
    status: "Possible narrower paper",
    shortClaim:
      "Determine whether phase-aware torque scheduling reduces energy cost and missed capture compared with generic MPPI cost shaping under timing error.",
    scores: {
      novelty: 3,
      researchNeed: 4,
      hardwareFit: 5,
      feasibility: 4,
      evidenceStrength: 4,
      publicationPotential: 3,
      saturationRisk: 4,
      hardwareDependencyRisk: 3,
    },
    gapStatus: "Plausible",
    gapNote:
      "Energy shaping for the Acrobot is classical. A narrower timing-uncertainty comparison is only plausible, and it is easy to overclaim as a new swing-up method.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Already occupied",
        note: "Energy shaping and swing-up are foundational, not available as a method claim.",
      },
      {
        kind: "Empirical",
        level: "Primary contribution",
        note: "The only opening is measured energy and capture under a characterized timing error, against MPPI cost shaping and classical control.",
      },
      {
        kind: "Application",
        level: "Weak",
        note: "Another Acrobot energy swing-up is not application novelty.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Not a contribution",
        note: "No benchmark claim.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Supporting",
        note: "If phase-aware scheduling does not beat a carefully tuned energy baseline under delay, that boundary belongs in the model-selection paper rather than standing alone.",
      },
      {
        kind: "Engineering",
        level: "Weak",
        note: "Phase logs are supporting measurements.",
      },
    ],
    noveltyRisk:
      "Energy shaping is classical. Novelty has to come from uncertain timing, controlled hardware evidence, and an explicit comparison with classical control.",
    falsifyingResult:
      "Phase-aware scheduling does not reduce missed captures or current relative to energy shaping plus a local stabilizer and nominal MPPI. Treat energy shaping as the baseline, not as the contribution.",
    formulationStops: [
      "Do not claim a new energy-shaping swing-up.",
      "Do not start the comparison before mounted timing is characterized.",
    ],
    requiresExternalEncoders: false,
    encoderNote:
      "Capture and current can be logged with the present sensors. A phase claim is stronger with external encoders, which are not required for the first comparison.",
    requiresGpuKernel: false,
    gpuNote: "The comparison uses controllers that already exist or are modest variants. The GPU kernel is not required.",
    survivesNegativeResult: true,
    negativeResultNote:
      "A negative comparison is usable as a baseline result inside another topic. It is a weak standalone paper because the method family is saturated.",
    experimentIds: ["E01", "E06"],
    priorArtIds: ["L01", "L02", "L16", "L17", "L20", "L21"],
    suggestedVenues: ["Control Engineering Practice", "IEEE Robotics and Automation Letters"],
    sections: [
      {
        heading: "Metrics",
        items: [
          "Torque-velocity phase",
          "Mechanical energy added per pumping cycle",
          "Current per successful swing-up",
          "Capture rate",
          "Elbow revolutions",
          "Peak joint speed",
        ],
      },
    ],
  },
  {
    id: "T09",
    authorRank: 9,
    title: "Small residual model over structured rigid-body dynamics",
    status: "Final ablation only",
    shortClaim:
      "Test whether a small linear residual basis improves prediction and control after delay, effective gain, and friction have been modeled.",
    scores: {
      novelty: 2,
      researchNeed: 3,
      hardwareFit: 4,
      feasibility: 3,
      evidenceStrength: 3,
      publicationPotential: 2,
      saturationRisk: 5,
      hardwareDependencyRisk: 4,
    },
    gapStatus: "Dead end as formulated",
    gapNote:
      "Neural residuals, Gaussian processes, and learned MPC are crowded. Leading with a residual model is a dead end as formulated. A small linear ablation is allowed only after structured models fail systematically, and that failure has not been shown.",
    noveltyAssessments: [
      {
        kind: "Method",
        level: "Already occupied",
        note: "Learned dynamics inside MPPI, sample-efficient planners, and residual models are an occupied family.",
      },
      {
        kind: "Empirical",
        level: "Weak",
        note: "A pre-registered ablation of a small linear basis is only informative after T01 has a structured residual left to explain.",
      },
      {
        kind: "Application",
        level: "Not a contribution",
        note: "Putting a learned residual on an Acrobot is not application novelty.",
      },
      {
        kind: "Benchmark/dataset",
        level: "Not a contribution",
        note: "No benchmark claim.",
      },
      {
        kind: "Negative-result or boundary",
        level: "Weak",
        note: "“The residual did not help” is expected in a crowded field and is hard to publish.",
      },
      {
        kind: "Engineering",
        level: "Not a contribution",
        note: "A residual fit is not the engineering product this rig needs first.",
      },
    ],
    noveltyRisk:
      "Do not lead with this topic unless structured models fail systematically.",
    falsifyingResult:
      "The residual does not improve held-out prediction or capture after delay, scale, and friction are modeled. Stop. Do not enlarge the basis.",
    formulationStops: [
      "Do not start with a neural residual, a Gaussian process, or learned MPC.",
      "Do not use this topic to claim that combining learned dynamics and MPPI is new.",
    ],
    requiresExternalEncoders: true,
    encoderNote: "A hardware residual needs joint measurements that are not yet in the loop.",
    requiresGpuKernel: false,
    gpuNote: "A small linear residual does not require the GPU kernel. Learned MPC at scale is out of scope anyway.",
    survivesNegativeResult: false,
    negativeResultNote:
      "A null residual result does not carry a bachelor thesis in this saturated area.",
    experimentIds: ["E02", "E08"],
    priorArtIds: ["L11", "L12", "L14", "L16"],
    suggestedVenues: [],
    sections: [
      {
        heading: "Condition for opening the topic",
        paragraphs: [
          "Run this only as a final ablation. The precondition is a systematic, held-out failure of the structured delay, gain, and friction models from T01. That precondition is currently unmet.",
        ],
      },
    ],
  },
];

export const topicById: Record<string, Topic> = Object.fromEntries(
  topics.map((topic) => [topic.id, topic]),
);
