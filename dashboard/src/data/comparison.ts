export type ClaimStanding =
  | "Occupied"
  | "Partly occupied"
  | "Open on this rig"
  | "Dead as formulated";

export interface ClaimComparison {
  id: string;
  claim: string;
  standing: ClaimStanding;
  heldBy: string;
  consequence: string;
}

export interface PaperComparison {
  id: string;
  family: string;
  problem: string;
  method: string;
  finding: string;
  plant: string;
  closes: string;
  leaves: string;
}

export const claimComparisons: ClaimComparison[] = [
  {
    id: "C01",
    claim: "A new or first MPPI controller",
    standing: "Occupied",
    heldBy: "L01 Williams et al. 2018; L16 applies it to the Acrobot",
    consequence: "Implementing MPPI can stay in the thesis. It cannot be the contribution.",
  },
  {
    id: "C02",
    claim: "First MPPI swing-up of an Acrobot or Pendubot",
    standing: "Occupied",
    heldBy: "L16 Alentev et al. 2025, VIMPPI",
    consequence: "Do not put MPPI-for-an-Acrobot in the title.",
  },
  {
    id: "C03",
    claim: "Variational or structure-preserving integration inside MPPI rollouts",
    standing: "Occupied",
    heldBy: "L16, rollout step 0.02 s, 4096 samples, 500–700 Hz",
    consequence: "A better integrator is their result. This thesis can test whether a 2 ms semi-implicit Euler step is enough once belt delay dominates.",
  },
  {
    id: "C04",
    claim: "Adaptive robust MPPI, or online parameter beliefs inside robust MPPI",
    standing: "Occupied",
    heldBy: "L04 Gandhi et al. 2021; L15 Vahs et al. 2026 on a quadrotor payload",
    consequence: "Drop this as the registered title. L15 is a larger method than a bachelor thesis should copy.",
  },
  {
    id: "C05",
    claim: "Risk-aware or CVaR MPPI",
    standing: "Occupied",
    heldBy: "L05 Yin et al. 2023",
    consequence: "A CVaR score needs a statistical reason on a small scenario set. It is not a novelty by itself.",
  },
  {
    id: "C06",
    claim: "Energy shaping or partial-feedback-linearization swing-up",
    standing: "Occupied",
    heldBy: "L02 Spong 1994; L21 Spong 1995",
    consequence: "Use it as the mandatory baseline, not as the claim.",
  },
  {
    id: "C07",
    claim: "First open physical Acrobot benchmark, or first hardware swing-up on that benchmark",
    standing: "Occupied",
    heldBy: "L03 Wiebe et al. 2024; L20 Wiebe et al. 2025, IROS hardware",
    consequence: "Their pendulum is quasi-direct-drive, 0.2 m and 0.3 m links. It is not this belt.",
  },
  {
    id: "C08",
    claim: "Real-time optimal swing-up of the RealAIGym Acrobot",
    standing: "Occupied",
    heldBy: "L17 Burchard and Stark 2025; L19 Karydakis and Chatzilygeroudis 2026",
    consequence: "Their controllers are SQP and acados, not a belt-drive model-selection study.",
  },
  {
    id: "C09",
    claim: "Base-parameter identification before swing-up on a physical Acrobot",
    standing: "Partly occupied",
    heldBy: "L08 Gautier and Khalil 1990 for the method; L18 Li et al. 2026 on CloudPendulum",
    consequence: "The method and the quasi-direct-drive case are taken. The belt path is not.",
  },
  {
    id: "C10",
    claim: "Which low-order command-to-joint model is necessary for swing-up of a belt-driven Acrobot",
    standing: "Open on this rig",
    heldBy: "No paper in this review measures delay, lag, lumped torque scale, friction, backlash, and compliance on a belt-driven Acrobot and ties the choice to capture",
    consequence: "This is the claim to take to the supervisor. It stays plausible until a fuller database search is recorded.",
  },
  {
    id: "C11",
    claim: "Which of delay and lumped torque scale can be identified, and which must stay uncertain",
    standing: "Open on this rig",
    heldBy: "L10 treats delay estimation as known; L18 refuses separate link parameters; neither maps this belt input path",
    consequence: "Strong companion to C10. A negative identifiability result is a successful outcome.",
  },
  {
    id: "C12",
    claim: "How to split a fixed 20 ms budget between MPPI sequences and plant scenarios",
    standing: "Partly occupied",
    heldBy: "L16 spends the budget on a longer horizon by enlarging the integrator step, not on extra plants",
    consequence: "Usable as a companion study. A grid alone will be read as benchmarking.",
  },
  {
    id: "C13",
    claim: "Separate estimates of motor gain and belt efficiency",
    standing: "Dead as formulated",
    heldBy: "Both multiply the same torque path in the available measurements",
    consequence: "Use one effective input scale.",
  },
  {
    id: "C14",
    claim: "A learned residual on top of the rigid-body model",
    standing: "Occupied",
    heldBy: "L14 Williams et al. 2017; the residual literature is crowded",
    consequence: "Only an ablation if the structured delay, scale, and friction models fail first.",
  },
];

export const paperComparisons: PaperComparison[] = [
  {
    id: "L21",
    family: "Classical Acrobot",
    problem: "Swing the elbow-actuated Acrobot up and balance it",
    method: "Partial feedback linearization, energy and zero dynamics",
    finding: "Two swing-up designs. The IEEE abstract reports simulation.",
    plant: "Ideal planar Acrobot",
    closes: "Energy-based swing-up as a contribution",
    leaves: "Belt delay, current limits, and wrap constraints",
  },
  {
    id: "L02",
    family: "Classical Acrobot",
    problem: "Same swing-up problem, conference version",
    method: "Partial feedback linearization",
    finding: "Foundational swing-up result from 1994",
    plant: "Acrobot; sim versus hardware not recorded here",
    closes: "Acrobot swing-up as novelty",
    leaves: "Mounted belt-drive behavior",
  },
  {
    id: "L03",
    family: "Benchmark hardware",
    problem: "Give the community a reproducible Acrobot and Pendubot",
    method: "Open quasi-direct-drive platform and a benchmark protocol",
    finding: "One mechanism can be either robot. Controllers can be compared on hardware.",
    plant: "QDD double pendulum, not a belt",
    closes: "First open Acrobot platform",
    leaves: "This actuator’s delay and transmission",
  },
  {
    id: "L20",
    family: "Benchmark hardware",
    problem: "Compare learned controllers on the physical pendulum",
    method: "IROS 2024 competition: simulation, remote hardware, on-site disturbances",
    finding: "Hardware swing-up was already a competition task. Identified parameters were supplied.",
    plant: "0.2 m and 0.3 m links, 0.5 kg tip mass",
    closes: "First physical swing-up on that open benchmark",
    leaves: "A belt-driven channel and a sampling controller with measured delay",
  },
  {
    id: "L01",
    family: "MPPI method",
    problem: "Real-time nonlinear MPC by sampling trajectories",
    method: "Information-theoretic MPPI, exponential weighting, GPU",
    finding: "The algorithm and the GPU implementation are established.",
    plant: "Autonomous driving",
    closes: "MPPI itself, and GPU MPPI",
    leaves: "Actuator-channel selection on an underactuated arm",
  },
  {
    id: "L16",
    family: "MPPI on this plant class",
    problem: "Make MPPI look far enough ahead to swing up an Acrobot",
    method: "Variational integrator in the rollout, 0.02 s step, 4096 samples, JAX",
    finding: "Reported to beat other integrators and competition baselines on Acrobot and Pendubot.",
    plant: "AI Olympics double pendulum; runs named on an RTX 4070. Mounted belt hardware is not stated.",
    closes: "MPPI Acrobot, and integrator choice as an untouched idea",
    leaves: "Whether belt delay makes the integrator the wrong place to spend effort",
  },
  {
    id: "L04",
    family: "Robust and adaptive MPPI",
    problem: "Make MPPI robust when the model used for planning is wrong",
    method: "Nominal and actual dynamics, ancillary tracking, importance sampling",
    finding: "Robust MPPI is a published method family, shown on AutoRally.",
    plant: "AutoRally",
    closes: "Generic robust MPPI",
    leaves: "Scenarios built from a measured confidence set on a delayed actuator",
  },
  {
    id: "L05",
    family: "Robust and adaptive MPPI",
    problem: "Make MPPI aware of tail cost",
    method: "Conditional value-at-risk inside the MPPI score",
    finding: "Risk-aware MPPI already exists.",
    plant: "Not recorded in this database",
    closes: "CVaR-MPPI as novelty",
    leaves: "Whether CVaR means anything with only a few plant scenarios",
  },
  {
    id: "L15",
    family: "Robust and adaptive MPPI",
    problem: "Learn unknown parameters online without becoming unsafe",
    method: "Particle belief by Stein variational descent, conformal safety, nominal plus backup MPPI",
    finding: "Parameter-belief robust MPPI is published, including hardware.",
    plant: "Crazyflie with an unknown hanging payload",
    closes: "First adaptive parameter-belief robust MPPI",
    leaves: "A small identifiable belt-drive parameter set",
  },
  {
    id: "L17",
    family: "Real-time optimal swing-up",
    problem: "Swing up the competition Acrobot in real time",
    method: "acados nonlinear MPC, SQP and SQP-RTI",
    finding: "Real-time optimal swing-up of that benchmark is reported. Acrobot was the harder case.",
    plant: "RealAIGym Acrobot and Pendubot",
    closes: "First real-time MPC swing-up of that benchmark",
    leaves: "Sampling control and the belt channel",
  },
  {
    id: "L19",
    family: "Real-time optimal swing-up",
    problem: "Swing up a remote pendulum with unknown parameters",
    method: "SQP with stagewise ADMM or an interior-point QP solver",
    finding: "Swing-up is reported. Friction compensation and online identification are left unfinished.",
    plant: "CloudPendulum, 4th AI Olympics",
    closes: "Unknown-parameter hardware swing-up as an empty niche",
    leaves: "The identifiability study itself",
  },
  {
    id: "L18",
    family: "Identification",
    problem: "Identify one physical pendulum cell well enough to track a swing-up",
    method: "Base parameters plus friction, from free swing, multisine, and chirp, then acados",
    finding: "Individual link parameters are not fitted. Assisted runs swung up; the assist is forbidden in the official score.",
    plant: "CloudPendulum cell 203, quasi-direct drive",
    closes: "Identifying a physical Acrobot before model-based swing-up",
    leaves: "Belt scale, backlash, compliance, and torque-mode delay",
  },
  {
    id: "L08",
    family: "Identification",
    problem: "Which inertial parameters of a serial robot are observable",
    method: "Base-parameter calculation",
    finding: "Not every CAD parameter can be identified.",
    plant: "Serial robots, theory",
    closes: "Estimating every inertial parameter",
    leaves: "The same question when delay and belt scale are also unknown",
  },
  {
    id: "L10",
    family: "Delay",
    problem: "Observe state and an unknown input delay together",
    method: "Delay and state observer for nonlinear single-input systems",
    finding: "Input-delay estimation is an existing idea.",
    plant: "SISO nonlinear systems, not recorded as an Acrobot",
    closes: "Delay estimation as a new concept",
    leaves: "Whether this torque-mode belt channel is a pure delay",
  },
];

export const meetingConclusion = {
  claim:
    "Determine which low-order command-to-joint model is necessary for prediction and swing-up of this belt-driven Acrobot: transport delay, lag, one lumped torque scale, friction, backlash, or compliance.",
  why: "Every neighboring method claim in the table is occupied or partly occupied. No paper in the review closes this belt-drive question. The gap is plausible, not confirmed, until a broader database search is written down.",
  doNotTitle: "Adaptive robust MPPI",
};

export interface CitationSource {
  source: string;
  count: number;
  retrieved: string;
}

export const citationSources: Record<string, CitationSource[]> = {
  L01: [
    { source: "Google Scholar", count: 632, retrieved: "2026-10-06" },
    { source: "Semantic Scholar", count: 470, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 338, retrieved: "2026-10-06" },
  ],
  L02: [
    { source: "Semantic Scholar", count: 189, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 154, retrieved: "2026-10-06" },
    { source: "IEEE Xplore", count: 1665, retrieved: "2026-10-06" },
  ],
  L03: [
    { source: "Google Scholar", count: 30, retrieved: "2026-10-06" },
    { source: "Semantic Scholar", count: 27, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 16, retrieved: "2026-10-06" },
    { source: "IEEE Xplore", count: 41, retrieved: "2026-10-06" },
  ],
  L04: [
    { source: "Google Scholar", count: 138, retrieved: "2026-10-06" },
    { source: "Semantic Scholar", count: 102, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 63, retrieved: "2026-10-06" },
    { source: "IEEE Xplore", count: 122, retrieved: "2026-10-06" },
  ],
  L05: [
    { source: "Google Scholar", count: 77, retrieved: "2026-10-06" },
    { source: "Semantic Scholar", count: 64, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 29, retrieved: "2026-10-06" },
    { source: "IEEE Xplore", count: 79, retrieved: "2026-10-06" },
  ],
  L08: [
    { source: "Google Scholar", count: 553, retrieved: "2026-10-06" },
    { source: "Semantic Scholar", count: 427, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 413, retrieved: "2026-10-06" },
    { source: "IEEE Xplore", count: 585, retrieved: "2026-10-06" },
  ],
  L10: [
    { source: "Google Scholar", count: 31, retrieved: "2026-10-06" },
    { source: "Semantic Scholar", count: 30, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 29, retrieved: "2026-10-06" },
  ],
  L15: [
    { source: "Reported", count: 2, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 0, retrieved: "2026-10-06" },
  ],
  L16: [
    { source: "Reported", count: 1, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 0, retrieved: "2026-10-06" },
  ],
  L17: [
    { source: "Semantic Scholar", count: 1, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 0, retrieved: "2026-10-06" },
  ],
  L18: [{ source: "OpenAlex", count: 0, retrieved: "2026-10-06" }],
  L19: [
    { source: "Semantic Scholar", count: 0, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 0, retrieved: "2026-10-06" },
  ],
  L20: [
    { source: "Google Scholar", count: 6, retrieved: "2026-10-06" },
    { source: "Semantic Scholar", count: 6, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 0, retrieved: "2026-10-06" },
  ],
  L21: [
    { source: "Google Scholar", count: 1614, retrieved: "2026-10-06" },
    { source: "Semantic Scholar", count: 1047, retrieved: "2026-10-06" },
    { source: "OpenAlex", count: 960, retrieved: "2026-10-06" },
  ],
};

export const citationNotes: Record<string, string> = {
  L01: "Semantic Scholar dates this paper 2017. The journal year in this database stays 2018. IEEE Xplore had no displayed count.",
  L02: "DOI corrected to 10.1109/ROBOT.1994.350934. Google Scholar had no count. OpenAlex dates the same DOI as 2002; the conference year stays 1994.",
  L03: "DOI corrected to 10.1109/MRA.2023.3341257. Print issue June 2024 per Crossref; Google Scholar and OpenAlex show the 2023 early-access year.",
  L05: "DOI 10.1109/ICRA48891.2023.10161100 confirmed. Semantic Scholar dates it 2022; the conference year stays 2023.",
  L08: "DOI corrected to 10.1109/70.56655. The old DOI 10.1109/70.88114 is a different paper.",
  L10: "DOI 10.1002/rnc.4020 confirmed. Authors now include Vincent Léchappé, Jesús de León, Emmanuel Moulay, Franck Plestan, and Alain Glumineau.",
  L15: "A manual lookup on 6 October 2026 found 2 citations. The index was not named. OpenAlex still shows zero.",
  L16: "A manual lookup on 6 October 2026 found 1 citation. The index was not named. OpenAlex still shows zero.",
  L17: "Google Scholar had no record. OpenAlex shows zero; Semantic Scholar shows 1.",
  L18: "Google Scholar and Semantic Scholar had no record. OpenAlex shows zero citing works.",
  L19: "Google Scholar had no record. Semantic Scholar and OpenAlex both show zero citing works.",
  L20: "OpenAlex shows zero while Google Scholar and Semantic Scholar each show 6.",
  L21: "IEEE Xplore had no displayed count.",
};
