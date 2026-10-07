import type { LiteratureRecord } from "../types";

export const addedLiterature: LiteratureRecord[] = [
  {
    id: "L16",
    authors: [
      "Igor Alentev",
      "Lev Kozlov",
      "Ivan Domrachev",
      "Simeon Nedelchev",
      "Jee-Hwan Ryu",
    ],
    authorNote:
      "Names and order taken from the arXiv Atom record for 2505.05507v2 on 30 September 2026. The HTML marks the first three authors as equal contribution.",
    title:
      "VIMPPI: Enhancing Model Predictive Path Integral Control with Variational Integration for Underactuated Systems",
    venue: "arXiv",
    year: 2025,
    yearNote: "Submitted 7 May 2025. Updated 14 May 2025 as version 2. Not a journal version.",
    publicationType: "Preprint",
    doi: "10.48550/arXiv.2505.05507",
    doiStatus: "arXiv DataCite DOI, read from the abs page on 30 September 2026. Not a journal DOI.",
    url: "https://arxiv.org/abs/2505.05507",
    urlNote: null,
    citationCount: null,
    citationProvider: null,
    retrievalDate: null,
    citationStatus: "VERIFY LIVE",
    venueQuartile: null,
    venueMetric: null,
    metricYear: null,
    mainResult:
      "Replacing the explicit Euler step inside MPPI rollouts with a variational integrator lets the reported controller use a 0.02 s rollout step, extend the planning horizon at the same sample budget, and outperform other MPPI integrators and competition baselines on both the Pendubot and the Acrobot.",
    methodDetail:
      "Reading of the preprint HTML on 30 September 2026. Rollouts use a discrete Euler–Lagrange momentum residual, with one correction after an explicit Euler guess. The reported hyperparameters are horizon 20, 4096 samples, λ = 50, rollout step 0.02 s, and direct MPPI at 500–700 Hz in JAX, plus linear control interpolation and a disturbance trigger. The paper’s own “first application” sentence is the authors’ claim. Variational integration itself is cited there to West’s 2003 Caltech thesis.",
    hardwareOrModel:
      "Acrobot means elbow actuation and Pendubot means shoulder actuation, on the AI Olympics / RealAIGym double-pendulum task. The results section says the tests ran on an NVIDIA RTX 4070 Ti Super, 20 runs per controller. It does not report the belt-driven arm in this thesis, and the section read here does not state a mounted-hardware trial.",
    invalidates: [
      "MPPI for an Acrobot or Pendubot as novelty",
      "A structure-preserving or variational integrator inside MPPI rollouts as an untouched idea",
      "The claim that integrator choice is irrelevant to the reachable horizon",
    ],
    leavesOpen: [
      "Whether a 2 ms semi-implicit Euler step is enough once belt delay and torque-scale error dominate integrator drift",
      "Mounted torque-mode delay and a lumped input scale on a belt drive",
      "Allocation between control sequences and plant scenarios under a 20 ms Jetson deadline",
    ],
    evidenceQuality: "Strongly supported",
    evidenceNote:
      "Identity, authors, and abstract come from the arXiv API on 30 September 2026. The method and table readings come from the arXiv HTML of version 2. Citation count was not retrieved. This is a preprint, not a version of record.",
    notes:
      "Closest sampling-MPC prior art to this thesis. Their 0.02 s rollout step matches this project’s control period, while this project integrates the planner at 2 ms. Do not treat their reported Acrobot uptime as a result on this belt drive.",
    referenceStatus: "Provisional bibliographic record",
    constrainsTopicIds: ["T01", "T03", "T05", "T08", "T09"],
  },
  {
    id: "L17",
    authors: ["Blanka Burchard", "Franek Stark"],
    authorNote: "Names taken from the arXiv Atom record for 2504.05363v1 on 30 September 2026.",
    title:
      "Real-Time Model Predictive Control for the Swing-Up Problem of an Underactuated Double Pendulum",
    venue: "arXiv",
    year: 2025,
    yearNote: "Submitted 7 April 2025 as version 1.",
    publicationType: "Preprint",
    doi: null,
    doiStatus: "No journal DOI recorded. The arXiv identifier is the link.",
    url: "https://arxiv.org/abs/2504.05363",
    urlNote: null,
    citationCount: null,
    citationProvider: null,
    retrievalDate: null,
    citationStatus: "VERIFY LIVE",
    venueQuartile: null,
    venueMetric: null,
    metricYear: null,
    mainResult:
      "A real-time nonlinear MPC, written for the 3rd AI Olympics with RealAIGym, swings up and stabilizes an underactuated Acrobot and Pendubot and is reported to handle disturbances. The Acrobot is described as slightly less reliable than the Pendubot.",
    methodDetail:
      "Reading of the arXiv abstract and PDF text extract on 30 September 2026. The controller uses acados, with SQP, SQP-RTI, and DDP available. It is gradient-based nonlinear MPC, not MPPI. Detailed score tables were not copied into this row.",
    hardwareOrModel:
      "RealAIGym Acrobot and Pendubot benchmark for the 3rd AI Olympics. This row does not establish that the reported runs were on this belt-driven arm.",
    invalidates: [
      "Real-time optimal swing-up of an Acrobot as novelty",
      "The 3rd AI Olympics task as an unoccupied benchmark",
    ],
    leavesOpen: [
      "Sampling MPC rather than SQP",
      "Belt-drive delay and transmission effects",
      "A fixed-budget split between sequences and uncertain plants",
    ],
    evidenceQuality: "Strongly supported",
    evidenceNote:
      "Authors, title, date, and abstract come from the arXiv API on 30 September 2026. The solver list and the Acrobot-versus-Pendubot remark come from the PDF text extract. Citation count was not retrieved.",
    notes: "Use this paper to block “first real-time MPC swing-up,” not to block an actuator-channel study.",
    referenceStatus: "Provisional bibliographic record",
    constrainsTopicIds: ["T01", "T05", "T08"],
  },
  {
    id: "L18",
    authors: [
      "Sichen Li",
      "Venkateswarlu Reddy Konkala",
      "Xiaojie Ning",
      "Abhishek Alaya Udupa",
    ],
    authorNote:
      "Names taken from the arXiv Atom record for 2608.08952v1 on 30 September 2026. The HTML says the first two authors contributed equally.",
    title:
      "System Identification and acados-Based NMPC for Swing-Up Control of an Underactuated Double Pendulum",
    venue: "arXiv",
    year: 2026,
    month: 8,
    yearNote: "Submitted 9 August 2026 as version 1.",
    publicationType: "Preprint",
    doi: null,
    doiStatus: "No journal DOI recorded. The arXiv identifier is the link.",
    url: "https://arxiv.org/abs/2608.08952",
    urlNote: null,
    citationCount: null,
    citationProvider: null,
    retrievalDate: null,
    citationStatus: "VERIFY LIVE",
    venueQuartile: null,
    venueMetric: null,
    metricYear: null,
    mainResult:
      "A base-parameter model of CloudPendulum cell 203, identified from free swings, multisines, and guarded chirps, is tracked by acados SQP-RTI NMPC at a 400 Hz target. Assisted development runs swung up. Organizer scores are reported as diagnostic because a 5 mN·m passive-joint assist is forbidden in evaluation.",
    methodDetail:
      "Reading of the arXiv HTML on 30 September 2026. Individual link mass, length, center of mass, and inertia are treated as not separately identifiable. The fit uses a base-parameter double-pendulum model plus viscous, Coulomb-like, and velocity-dependent friction. Identification data were logged at 200 Hz. The authors say the contribution is the hardware workflow and the failure analysis, not a new NMPC algorithm.",
    hardwareOrModel:
      "CloudPendulum cells, which are quasi-direct-drive Acrobot and Pendubot mechanisms in the RealAIGym family. Not the belt-driven LK-TECH arm in this thesis.",
    invalidates: [
      "Identifying a physical Acrobot before model-based swing-up as an empty niche",
      "Estimating every link parameter instead of a base-parameter set",
    ],
    leavesOpen: [
      "A belt or cable transmission, where torque scale, backlash, and compliance are not the same as a quasi-direct drive",
      "A measured torque-mode delay longer than the control period",
      "Which of delay, scale, and friction changes repeated capture, rather than a single identified model",
    ],
    evidenceQuality: "Strongly supported",
    evidenceNote:
      "Authors, title, date, and abstract come from the arXiv API on 30 September 2026. The base-parameter and friction reading comes from the HTML. Citation count was not retrieved. The passive-assist caveat is in the abstract and should stay attached to any score quoted from the paper.",
    notes:
      "Closest identification prior art to T01 and T02. It narrows the gap to the belt-driven channel. It does not close that gap.",
    referenceStatus: "Provisional bibliographic record",
    constrainsTopicIds: ["T01", "T02", "T05", "T07"],
  },
  {
    id: "L19",
    authors: ["Nick Karydakis", "Konstantinos Chatzilygeroudis"],
    authorNote: "Names taken from the arXiv Atom record for 2608.09272v1 on 30 September 2026.",
    title:
      "Real-Time Nonlinear MPC via Sequential Quadratic Programming with Structure-Exploiting ADMM and Interior-Point Methods for Underactuated Double-Pendulum Swing-Up",
    venue: "arXiv",
    year: 2026,
    month: 8,
    yearNote:
      "Submitted 10 August 2026 as version 1. The arXiv comment says the work was a finalist in the 4th AI Olympics with RealAIGym.",
    publicationType: "Preprint",
    doi: null,
    doiStatus: "No journal DOI recorded. The arXiv identifier is the link.",
    url: "https://arxiv.org/abs/2608.09272",
    urlNote: null,
    citationCount: null,
    citationProvider: null,
    retrievalDate: null,
    citationStatus: "VERIFY LIVE",
    venueQuartile: null,
    venueMetric: null,
    metricYear: null,
    mainResult:
      "A real-time SQP nonlinear MPC swings up and stabilizes a CloudPendulum whose parameters are not given in advance. The authors report that friction compensation is still required for reliable Acrobot behavior and name online identification as future work.",
    methodDetail:
      "Reading of the arXiv HTML on 30 September 2026. The QP subproblems use stagewise ADMM or HPIPM. Swing-up and stabilization sit in one optimal-control policy. This is not MPPI, and the identification step is proposed rather than completed.",
    hardwareOrModel:
      "Remotely accessible CloudPendulum hardware for the 4th AI Olympics. Limited interaction time and unknown model parameters are part of the problem statement.",
    invalidates: [
      "Remote physical Acrobot swing-up under unknown parameters as an empty niche",
      "Treating friction as optional on this benchmark family",
    ],
    leavesOpen: [
      "The identifiability map and the smallest parameter set that may be adapted",
      "Belt-drive delay and torque scale",
      "A sampling controller under a fixed edge budget",
    ],
    evidenceQuality: "Strongly supported",
    evidenceNote:
      "Authors, title, date, abstract, and finalist comment come from the arXiv API on 30 September 2026. The friction and future-identification sentences come from the HTML. Citation count was not retrieved.",
    notes:
      "Useful because it states the identification gap without filling it. Do not cite it as a completed actuator-channel study.",
    referenceStatus: "Provisional bibliographic record",
    constrainsTopicIds: ["T01", "T02", "T05"],
  },
  {
    id: "L20",
    authors: [
      "Felix Wiebe",
      "Niccolò Turcato",
      "Alberto Dalla Libera",
      "Jean Seong Bjorn Choe",
      "Bumkyu Choi",
      "Tim Lukas Faust",
      "Habib Maraqten",
      "Erfan Aghadavoodi",
      "Marco Cali",
      "Alberto Sinigaglia",
      "Giulio Giacomuzzo",
      "Diego Romeres",
      "Jong-kook Kim",
      "Gian Antonio Susto",
      "Shubham Vyas",
      "Dennis Mronga",
      "Boris Belousov",
      "Jan Peters",
      "Frank Kirchner",
      "Shivesh Kumar",
    ],
    authorNote:
      "Names read from the arXiv HTML of 2503.15290 on 30 September 2026. The Atom API was not re-queried for this identifier. Confirm the list on the PDF.",
    title:
      "Reinforcement Learning for Robust Athletic Intelligence: Lessons from the 2nd “AI Olympics with RealAIGym” Competition",
    venue: "arXiv",
    year: 2025,
    yearNote: "Identifier 2503.15290. The competition was held at IROS 2024.",
    publicationType: "Preprint",
    doi: null,
    doiStatus: "No journal DOI recorded. The arXiv identifier is the link.",
    url: "https://arxiv.org/abs/2503.15290",
    urlNote: null,
    citationCount: null,
    citationProvider: null,
    retrievalDate: null,
    citationStatus: "VERIFY LIVE",
    venueQuartile: null,
    venueMetric: null,
    metricYear: null,
    mainResult:
      "The 2nd AI Olympics compared reinforcement-learning controllers on a physical underactuated double pendulum, including simulation, remote hardware, and an on-site disturbance evaluation at IROS 2024.",
    methodDetail:
      "Reading of the arXiv HTML on 30 September 2026. The task is swing-up and balance of an Acrobot or Pendubot. Least-squares model parameters were given to the teams, and teams could identify the hardware themselves. The submitted methods are reinforcement-learning controllers, not MPPI.",
    hardwareOrModel:
      "Physical dual-purpose double pendulum. The HTML gives link lengths 0.2 m and 0.3 m and a 0.5 kg tip mass. That is a different transmission and geometry from this belt-driven arm.",
    invalidates: [
      "First physical Acrobot or Pendubot swing-up on an open benchmark",
      "The claim that this benchmark family has never been identified or disturbed on hardware",
    ],
    leavesOpen: [
      "A belt-driven actuator channel",
      "Sampling MPC with a measured delay",
      "What a negative identification result implies for adaptation",
    ],
    evidenceQuality: "Strongly supported",
    evidenceNote:
      "The HTML on arXiv was opened on 30 September 2026. Authors were not cross-checked against the Atom API. Citation count was not retrieved.",
    notes:
      "This paper saturates the hardware-swing-up claim for the RealAIGym pendulum. It does not describe the LK-TECH belt drive.",
    referenceStatus: "Incomplete — verify before citing",
    constrainsTopicIds: ["T01", "T05", "T08"],
  },
  {
    id: "L21",
    authors: ["Mark W. Spong"],
    authorNote: "Single author, as given on the IEEE Xplore record and Semantic Scholar.",
    title: "The Swing Up Control Problem for the Acrobot",
    venue: "IEEE Control Systems Magazine",
    year: 1995,
    yearNote: "Volume 15, number 1, February 1995, pages 49–55, as displayed by Semantic Scholar. Confirm pages on the PDF.",
    publicationType: "Journal",
    doi: "10.1109/37.341864",
    doiStatus:
      "DOI displayed by Semantic Scholar for IEEE Xplore document 341864. Re-check the IEEE record before the bibliography is frozen.",
    url: "https://ieeexplore.ieee.org/document/341864",
    urlNote: null,
    citationCount: null,
    citationProvider: null,
    retrievalDate: null,
    citationStatus: "VERIFY LIVE",
    venueQuartile: null,
    venueMetric: null,
    metricYear: null,
    mainResult:
      "Partial feedback linearization plus energy and zero-dynamics analysis gives two swing-up designs for an elbow-actuated Acrobot, with a switch toward balance at the upright equilibrium. The IEEE abstract reports simulation.",
    methodDetail:
      "Journal version of the 1994 ICRA swing-up paper. Collocated and non-collocated partial feedback linearization. The abstract states that simulation results are presented. This row does not establish a hardware trial.",
    hardwareOrModel:
      "Planar two-link Acrobot, shoulder passive, elbow actuated. Simulation in the published abstract. Not a belt drive.",
    invalidates: [
      "Energy or partial-feedback-linearization swing-up as novelty",
      "The Acrobot swing-up problem statement as novelty",
    ],
    leavesOpen: [
      "A belt transmission and a torque-limited mounted actuator",
      "Whether the classical baseline still captures under delay, current limits, and wrap constraints",
    ],
    evidenceQuality: "Strongly supported",
    evidenceNote:
      "Title, author, venue, year, and the simulation abstract were read from IEEE Xplore and Semantic Scholar on 6 October 2026. Citation count was not retrieved. Control Systems Magazine is not in the stored 2025 IEEE title-list extract.",
    notes: "This is the natural classical baseline beside L02. The thesis compares against it. It does not extend it.",
    referenceStatus: "Provisional bibliographic record",
    constrainsTopicIds: ["T01", "T08"],
  },
];
