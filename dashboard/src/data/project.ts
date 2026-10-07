import type { ClaimElement, RangeParam, VenueMetric } from "../types";

export const project = {
  name: "Belt-driven Acrobot research-topic decision dashboard",
  systemStatusDate: "September 2026",
  scoreProvenance:
    "Initial 1–5 judgments supplied with the September 2026 notes. They are editable decision inputs, not measurements.",
};

export const mechanism = {
  type: "Underactuated planar Acrobot-type mechanism",
  passiveJoint: "Shoulder",
  actuatedJoint: "Elbow",
  actuator: "LK-TECH MS12025 V3",
  transmission: "1:1 belt",
  shoulderToElbowM: 0.335,
  elbowToEndM: 0.2,
};

export const communication = {
  bus: "Classical CAN",
  bitrateMbps: 1,
};

export const power = {
  supplyVoltageV: 24,
  supplyCurrentLimitA: 2,
  planningTorqueClipNm: 3.5,
  note: "Datasheet stall torque is not reachable with the existing supply.",
};

export const task = {
  hangingState: "q1 = 0, q2 = 0",
  uprightTarget: "q1 = π, q2 = 0",
  estimatedEnergyDifferenceJ: 7.8,
};

export const stateNames = ["q1", "q2", "dq1", "dq2"];

export const model = {
  planner: "Relative-elbow planar Spong-type equations",
  integration: "Semi-implicit Euler",
  substepMs: 2,
  evaluation: ["Same planar model", "MuJoCo 3.1 or newer"],
  mujocoDifferences: [
    "Small out-of-plane inertia products",
    "Center-of-mass offset along the hinge axis",
  ],
  samplingNote: "MuJoCo is not called inside MPPI rollouts.",
};

export const controller = {
  type: "Nominal Williams-style MPPI",
  sequences: 768,
  horizonSteps: 40,
  controlStepMs: 20,
  horizonSeconds: 0.8,
  lambda: 0.45,
  explorationSigmaNm: 1.0,
  tasks: ["Regulation", "Energy pumping", "Swing-up"],
  knownCostProblem: "Elbow winding is cheap while hanging.",
  robustEnsemble: false,
  parameterAdaptation: false,
};

export const delay = {
  measurementMode: "Unmounted position command, command 0xA8",
  encoder: "Internal motor encoder",
  meanMs: 55,
  observedWorstMs: 110,
  sampleCount: 281,
  validity: [
    "Not measured in torque mode",
    "Not measured through the belt",
    "Not measured while mounted",
  ],
  fifoSubsteps: 28,
  fifoSubstepMs: 2,
  fifoApproximateMs: 56,
};

export const parameterWarning =
  "These are engineering ranges, not identified confidence intervals.";

export const uncertainParameters: RangeParam[] = [
  { name: "Damping", low: "0", high: "0.05", unit: "N·m·s/rad" },
  { name: "Coulomb friction", low: "0", high: "0.15", unit: "N·m" },
  { name: "Torque gain", low: "0.8", high: "1.0", unit: "scale" },
  { name: "Belt efficiency", low: "0.85", high: "1.0", unit: "scale" },
  { name: "Backlash", low: "0", high: "0.02", unit: "rad" },
  { name: "Mass", low: "−5", high: "+5", unit: "%" },
  { name: "Center of mass", low: "−5", high: "+5", unit: "mm" },
  { name: "Inertia", low: "−20", high: "+20", unit: "%" },
];

export const sensing = {
  externalEncoders: "RLS Orbis SPI",
  status: "Bring-up",
  inControlLoop: false,
  velocitySource: "Differentiated angle",
};

export const compute = {
  target: "Jetson Xavier NX",
  gpuArchitecture: "Volta",
  fp32CudaCores: 384,
  jetpack: "5",
  deadlineMs: 20,
  gpuKernelStatus: "Not implemented",
};

export const claimAudit: ClaimElement[] = [
  {
    element: "Implement MPPI",
    status: "Saturated",
    reason: "Information-theoretic MPPI and real-time GPU implementations are established.",
    remaining: "None by itself.",
  },
  {
    element: "Use MPPI for Acrobot swing-up",
    status: "Saturated",
    reason:
      "Alentev, Kozlov, Domrachev, Nedelchev, and Ryu, arXiv:2505.05507 (2025), already apply MPPI to the Acrobot and Pendubot. Burchard and Stark, arXiv:2504.05363 (2025), already apply real-time NMPC to the same benchmark family.",
    remaining:
      "Repeated evidence about a phenomenon that those papers do not measure: mounted belt-drive delay, input-channel mismatch, or sequence-versus-plant allocation on this rig.",
  },
  {
    element: "Run MPPI on Jetson",
    status: "Weak engineering contribution",
    reason: "Real-time GPU sampling MPC is established.",
    remaining:
      "A general fixed-deadline allocation rule or evidence about diminishing return, not raw rollout throughput.",
  },
  {
    element: "Robust MPPI",
    status: "Saturated method family",
    reason: "RMPPI, tube-style methods, and risk-aware variants already exist.",
    remaining:
      "Structured plant scenarios obtained from measured confidence sets for this delayed actuator, with an equal-budget comparison.",
  },
  {
    element: "CVaR or risk-sensitive score",
    status: "Saturated method family",
    reason: "CVaR-based MPPI already exists.",
    remaining:
      "Evidence about whether CVaR is statistically meaningful with a small parameter scenario set compared with mean and maximum costs.",
  },
  {
    element: "Online parameter adaptation inside robust MPPI",
    status: "Closely occupied",
    reason: "Robust online-learning and parameter-belief MPC precedents exist.",
    remaining:
      "Adapt only identifiable lumped parameters; contract only their uncertainty dimensions; expose when adaptation fails because excitation is insufficient.",
  },
  {
    element: "Delay FIFO",
    status: "Not novel",
    reason: "Representing committed delayed commands is standard delayed-control practice.",
    remaining:
      "Identify whether the real mounted torque-mode channel is a FIFO-like transport delay at all.",
  },
  {
    element: "Estimate motor gain and belt efficiency separately",
    status: "Dead end as formulated",
    reason: "Both multiply the same input path in the available observations.",
    remaining: "Use one effective input-scale parameter.",
  },
  {
    element: "Estimate delay, gain, friction, inertia, and backlash simultaneously",
    status: "High drift risk",
    reason:
      "The effects can trade off, while backlash needs a model with dead-zone or hysteresis state.",
    remaining: "Produce an empirical identifiability map and justify the smallest adaptive set.",
  },
  {
    element: "Adapt the mean while sampling the original wide ranges",
    status: "Incorrect or unnecessarily conservative",
    reason:
      "The learned belief should change the planning uncertainty. Otherwise the controller may continue planning for uncertainty that the estimator claims to have resolved.",
    remaining:
      "Compare a fixed prior, a recentered fixed-width set, an intersected shrinking set, and a shrinking set with a minimum uncertainty floor.",
  },
  {
    element: "Energy-shaping baseline",
    status: "Mandatory baseline",
    reason: "Classical Acrobot control makes it the natural competitor.",
    remaining:
      "Show whether the proposed controller improves capture probability, constraint use, disturbance recovery, or adaptation to mismatch.",
  },
];

export const proposal = {
  originalClaim:
    "Online adaptation of a small identifiable parameter set inside robust MPPI, scoring each torque sequence on several plants, running at 50 Hz with actuator delay longer than the control period, and closing the loop on hardware against an energy-shaping baseline.",
  assessment:
    "Promising only after narrowing. Robust MPPI, risk-aware MPPI, safe learning MPC, online parameter beliefs, and Acrobot swing-up already exist as method families. The potentially defensible contribution is the interaction among identifiability, uncertainty contraction, multi-step actuator timing, underactuated energy transfer, and fixed edge-compute allocation.",
  strongestRevisedClaim:
    "This work experimentally determines when identifiability-aware adaptation and uncertainty contraction improve scenario MPPI for a delayed belt-driven underactuated mechanism under a fixed 20 ms compute budget.",
  strongerPivotClaim:
    "This work presents a control-oriented model-selection and validation protocol for the mounted actuator channel of a belt-driven Acrobot, distinguishing transport delay, lag, effective torque loss, and friction, and quantifying which effects materially change repeated swing-up and capture performance.",
  assumptionThatBreaksOriginal:
    "If mounted torque-mode delay is stable and well represented by the existing FIFO, or if safe swing-up provides insufficient excitation to distinguish the parameters, online adaptation adds complexity without useful performance.",
  claimsNotToMake: [
    "First MPPI controller for an Acrobot",
    "First physical Acrobot swing-up",
    "First robust MPPI controller",
    "First adaptive robust MPPI",
    "First risk-aware MPPI",
    "First sampling MPC on a GPU",
    "First controller to compensate actuator delay",
    "First energy-shaping swing-up",
    "First use of a structure-preserving or variational integrator inside MPPI rollouts",
    "First online parameter-belief robust MPPI",
  ],
};

export const gates = {
  gate1: {
    id: "G1",
    question: "Can external encoder data be synchronized with motor commands?",
    ifNo: "Do not select online delay identification, timing-aware estimation, or hardware adaptation as the main claim. Use simulation plus compute allocation, but publication strength will be lower.",
    ifYes: "Continue to mounted torque-mode characterization.",
    experimentId: "E01",
  },
  gate2: {
    id: "G2",
    question: "What does the mounted input channel look like?",
    experimentId: "E02",
    outcomes: [
      {
        name: "Stable transport delay",
        recommendation:
          "Fixed FIFO plus an input-scale and friction model. Pivot the primary novelty to mismatch attribution or sequence-versus-scenario compute allocation.",
      },
      {
        name: "Variable, repeatable delay",
        recommendation: "Delay-belief estimation combined with scenario MPC.",
      },
      {
        name: "Delay plus smooth lag",
        recommendation: "Low-order input-channel model selection and timing-aware MPC.",
      },
      {
        name: "Direction-dependent dead zone",
        recommendation: "Friction and dead-zone identification, then a control-oriented model comparison.",
      },
      {
        name: "Backlash or compliance dominates",
        recommendation:
          "Transmission-state model selection. Do not treat a delay parameter as an explanation of the mechanism.",
      },
      {
        name: "No clear model",
        recommendation:
          "Empirical mismatch attribution and robust static scenarios, rather than aggressive online parameter adaptation.",
      },
    ],
  },
  gate3: {
    id: "G3",
    question: "Can delay and effective torque scale be identified repeatably?",
    ifYes: "Test adaptive scenario MPPI with contraction of those dimensions only.",
    ifNo: "Use static scenario MPPI and make the identifiability boundary a finding.",
    experimentId: "E03",
  },
};

export const preferredPackage = {
  primary: "Mounted actuator-channel model selection",
  secondary: "Identifiability map",
  controllerValidation: "Nominal MPPI versus static scenario MPPI",
  computeComponent: "Sequence-versus-plant budget sweep",
  requiredBaseline: "Energy shaping plus a local stabilizer",
  safetyComponent: "Independent supervisor",
  reason:
    "This package remains valuable whether adaptation succeeds or fails. It produces a reusable engineering conclusion about what must be modeled, what can be identified, and what robustness is worth paying for.",
};

export const conclusions = {
  strongestOpportunity:
    "Control-oriented model selection and identifiability of the mounted actuator channel, with consequences demonstrated through repeated underactuated swing-up and capture experiments.",
  conditionalOpportunity:
    "Adaptive scenario MPPI is worth retaining only if mounted tests show repeatable uncertainty that is observable online and relevant to control.",
  strongestCompute:
    "Allocation between candidate control sequences and parameter plants under a fixed 20 ms deadline.",
  strongestMeasurement:
    "Separation of physical actuator delay from encoder timing and velocity-estimator phase lag.",
  strongestSimToReal:
    "Controlled ranking of mismatch sources across planar simulation, MuJoCo, and the belt-driven arm.",
  mandatorySupporting: [
    "External encoder timestamps",
    "Mounted torque-mode characterization",
    "Energy-shaping plus local-stabilizer baseline",
    "Torque-rate, current, wrap, and stale-data supervisor",
    "Repeated trials with declared failures",
    "Held-out model validation",
  ],
  avoidAsPrimary: [
    "Implementing MPPI",
    "Porting MPPI to the Jetson",
    "Adding CVaR without a statistical scenario argument",
    "Neural residual dynamics before structured identification",
    "Full dual control",
    "Formal tube MPC for nonlinear swing-up",
    "Generic domain randomization",
    "Contact-rich manipulation comparisons",
    "A first successful swing-up video",
  ],
};

export const evaluationProtocol = {
  preferredTrials: 30,
  minimumTrials: 20,
  trialNote:
    "Reduce the number of principal controllers rather than running only a few trials for many controllers.",
  randomization: [
    "Randomize controller order",
    "Use a declared reset distribution",
    "Preserve every failed and stopped trial",
    "Do not discard estimator divergence or safety stops",
  ],
  successExample:
    "Enter a declared upright pose-and-velocity region and remain inside it for a declared dwell time without a wrap, current, or safety violation.",
  successRequirement: "Define the region and dwell before collecting final comparison data.",
  plots: [
    "Success proportion with binomial confidence intervals",
    "Empirical CDF of time to capture",
    "Upright dwell distribution",
    "Mechanical-energy trajectory",
    "Torque and current trajectory",
    "Saturated-command fraction",
    "Unwrapped elbow angle and revolution count",
    "Parameter estimates and confidence intervals",
    "Prediction residuals on held-out runs",
    "Runtime CDF and deadline misses",
    "Heat map over delay and effective torque scale",
    "First applied torque versus sequence and plant count",
    "Failure-category counts",
  ],
  failureCategories: [
    "No swing-up",
    "Missed capture",
    "Loss of balance",
    "Cable or wrap limit",
    "Current limit",
    "Planning deadline",
    "Stale encoder",
    "Invalid state",
    "Estimator divergence",
    "Unclassified mechanical fault",
  ],
};

export const venueMetricSource = {
  source: "IEEE Title List",
  metricYear: "2025",
  retrievalDate: "2026-09-30",
  note: "Supplied extract. This dashboard does not fetch the list. Re-check it before submission. Quartiles for non-IEEE venues are not in this extract.",
};

export const venueMetrics: VenueMetric[] = [
  { venue: "IEEE Robotics & Automation Magazine", jif: 7.1, fiveYearJif: 7.3, quartile: "Q1", citeScore: 7.9 },
  { venue: "IEEE Robotics and Automation Letters", jif: 5.3, fiveYearJif: 6.0, quartile: "Q1", citeScore: 10.3 },
  { venue: "IEEE Transactions on Automatic Control", jif: 7.0, fiveYearJif: 7.2, quartile: "Q1", citeScore: 12.0 },
  { venue: "IEEE Transactions on Control Systems Technology", jif: 3.9, fiveYearJif: 5.0, quartile: "Q1", citeScore: 11.1 },
  { venue: "IEEE Transactions on Industrial Electronics", jif: 7.2, fiveYearJif: 7.8, quartile: "Q1", citeScore: 16.8 },
  { venue: "IEEE Transactions on Instrumentation and Measurement", jif: 5.9, fiveYearJif: 6.0, quartile: "Q1", citeScore: 10.1 },
  {
    venue: "IEEE Transactions on Neural Systems and Rehabilitation Engineering",
    jif: 5.2,
    fiveYearJif: 5.7,
    quartile: "Q1",
    citeScore: 9.1,
  },
];

export function venueMetricFor(venue: string): VenueMetric | undefined {
  return venueMetrics.find((metric) => metric.venue === venue);
}
