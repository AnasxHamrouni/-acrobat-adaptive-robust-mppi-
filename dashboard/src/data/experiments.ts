import type { Experiment } from "../types";

export const experiments: Experiment[] = [
  {
    id: "E01",
    title: "Mounted torque-mode timing characterization",
    hypothesis:
      "The real command-to-joint channel is not adequately represented by the existing unmounted position-mode measurement.",
    decisionRule:
      "Study adaptive delay only if the variation is repeatable, observable, and large enough to alter predicted energy injection or capture.",
    stopCondition:
      "If timestamps cannot be synchronized, do not claim physical delay estimation.",
    sections: [
      {
        heading: "Independent variables",
        items: [
          "Command amplitude",
          "Direction",
          "Initial joint angle",
          "Joint velocity",
          "Mechanical load",
          "Supply state",
          "Command frequency",
        ],
      },
      {
        heading: "Hardware",
        items: [
          "Mounted mechanism",
          "External encoder timestamps",
          "Command-transmission timestamp",
          "Current and voltage logging",
        ],
      },
      {
        heading: "Outputs",
        items: [
          "Command-to-first-motion latency",
          "Delay distribution",
          "Cross-correlation lag",
          "Repeatability",
          "Direction dependence",
          "State dependence",
        ],
      },
    ],
  },
  {
    id: "E02",
    title: "Nested actuator-channel model comparison",
    decisionRule:
      "Choose the smallest model whose held-out prediction and closed-loop performance are statistically indistinguishable from the best model.",
    sections: [
      {
        heading: "Candidate models",
        items: [
          "Nominal rigid-body model",
          "Fixed transport delay",
          "Delay plus effective torque scale",
          "Delay plus scale and viscous friction",
          "Delay plus scale, viscous friction, and Coulomb friction",
          "Delay plus first-order lag",
          "Dead-zone or backlash model",
          "Compliance model, only if residuals demand it",
        ],
      },
      {
        heading: "Training data",
        items: ["Passive swing", "Low-amplitude excitation", "Direction reversals", "Swing-up"],
      },
      {
        heading: "Validation",
        items: [
          "Held-out motion types",
          "Multi-step open-loop predictions",
          "Closed-loop controller comparisons",
        ],
      },
      {
        heading: "Outputs",
        items: [
          "Cross-validated NRMSE",
          "Residual whiteness",
          "Parameter repeatability",
          "An information criterion, if it is statistically appropriate",
          "Swing-up and capture performance",
        ],
      },
    ],
  },
  {
    id: "E03",
    title: "Parameter identifiability study",
    expectedFinding:
      "Delay and lumped input scale are more defensible than separate motor gain, belt efficiency, and inertia estimates.",
    negativeResultValue:
      "Demonstrating non-identifiability prevents invalid online adaptation.",
    sections: [
      {
        heading: "Parameter sets",
        items: [
          "Delay",
          "Effective input scale",
          "Delay + input scale",
          "Delay + input scale + viscous friction",
          "Delay + input scale + viscous + Coulomb friction",
          "Full proposed set, including inertial scale",
        ],
      },
      {
        heading: "Datasets",
        items: ["Passive swing", "Calibration", "Swing-up", "Balance"],
      },
      {
        heading: "Outputs",
        items: [
          "Profile cost or likelihood",
          "Condition number",
          "Confidence intervals",
          "Across-run estimate variation",
          "Held-out prediction coverage",
        ],
      },
    ],
  },
  {
    id: "E04",
    title: "MPPI sequence-versus-plant allocation",
    decisionRule:
      "Choose the Pareto knee rather than the largest configuration that happens to run once under 20 ms.",
    broadGridLocation: "Simulation",
    selectedValidationLocation: "Hardware",
    sections: [
      {
        heading: "Grid",
        items: ["Sequence counts: 192, 384, 768, 1536", "Plant counts: 1, 3, 5, 9"],
      },
      {
        heading: "Controls",
        items: [
          "Equal total propagations where possible",
          "Identical scenario set for candidate sequences",
          "Same cost and random seeds for paired comparisons",
        ],
      },
      {
        heading: "Outputs",
        items: [
          "Applied first-torque variance",
          "Effective softmax sample size",
          "Success probability",
          "Worst-scenario cost",
          "Runtime distribution",
          "Deadline misses",
        ],
      },
    ],
  },
  {
    id: "E05",
    title: "Uncertainty contraction and double-counting",
    keyQuestion: "Does retaining the original wide range erase the benefit of adaptation?",
    failureRisk:
      "Aggressive contraction can become overconfident when backlash or compliance is missing from the model.",
    sections: [
      {
        heading: "Variants",
        items: [
          "Original fixed uncertainty box",
          "Adapted mean with the original fixed box",
          "Recentered fixed-width box",
          "Intersected shrinking confidence set",
          "Shrinking set with a minimum floor and slow inflation",
        ],
      },
      {
        heading: "Outputs",
        items: [
          "Interval width",
          "Prediction coverage",
          "Success",
          "Control cost",
          "Constraint interventions",
          "Worst-case performance",
        ],
      },
    ],
  },
  {
    id: "E06",
    title: "Controller baselines",
    sections: [
      {
        heading: "Controllers",
        items: [
          "Energy shaping plus LQR or a local stabilizer",
          "Nominal MPPI with fixed delay",
          "Static scenario MPPI",
          "Adaptive nominal MPPI",
          "Adaptive scenario MPPI",
          "Adaptive scenario MPPI with an incorrectly fixed wide uncertainty",
          "Oracle-model MPPI in simulation",
        ],
      },
      {
        heading: "Fairness requirements",
        items: [
          "Same torque limit",
          "Same current limit",
          "Same torque-rate limit",
          "Same wrap limit",
          "Same sensing",
          "Same success definition",
          "Same reset distribution",
        ],
      },
      {
        heading: "Outputs",
        items: [
          "Success with a confidence interval",
          "Time to capture",
          "Upright dwell",
          "Energy per successful trial",
          "Elbow revolutions",
          "Current and saturation",
          "Safety stops",
        ],
      },
    ],
  },
  {
    id: "E07",
    title: "Velocity-estimator sensitivity",
    sections: [
      {
        heading: "Methods",
        items: [
          "Raw finite difference",
          "Filtered finite difference",
          "Alpha-beta observer",
          "Delay-aware state observer",
        ],
      },
      {
        heading: "Independent variables",
        items: ["Encoder noise", "Sampling jitter", "Filter cutoff", "Timestamp offset"],
      },
      {
        heading: "Outputs",
        items: [
          "Velocity RMSE",
          "Phase delay",
          "State prediction error",
          "Swing-up success",
          "Capture rate",
          "Torque high-frequency content",
        ],
      },
    ],
  },
  {
    id: "E08",
    title: "Mismatch attribution",
    sections: [
      {
        heading: "Injected factors",
        items: [
          "Delay",
          "Effective torque scale",
          "Viscous friction",
          "Coulomb friction",
          "Inertia",
          "Center of mass",
          "Backlash",
          "Compliance",
          "Out-of-plane products",
          "Hinge-axis center-of-mass offset",
        ],
      },
      {
        heading: "Methodology",
        items: [
          "One factor at a time",
          "Controlled pairwise combinations",
          "Compare simulated signatures with hardware residuals",
        ],
      },
      {
        heading: "Outputs",
        items: [
          "Sensitivity rank",
          "Closed-loop regret",
          "Residual spectrum",
          "Applied-torque disagreement",
          "Rank stability across tasks",
        ],
      },
    ],
  },
  {
    id: "E09",
    title: "Safety and fault injection",
    requirement: "No hardware test without an independent stop and supervision path.",
    sections: [
      {
        heading: "Faults",
        items: [
          "Stale external encoder",
          "Missing encoder packet",
          "Planning deadline miss",
          "NaN state",
          "Wrap-limit approach",
          "Current saturation",
          "Torque-rate violation",
        ],
      },
      {
        heading: "Outputs",
        items: [
          "Detection latency",
          "Stop latency",
          "Unsafe commands passed",
          "False stop rate",
          "Recovery behavior",
        ],
      },
    ],
  },
];

export const experimentById: Record<string, Experiment> = Object.fromEntries(
  experiments.map((experiment) => [experiment.id, experiment]),
);
