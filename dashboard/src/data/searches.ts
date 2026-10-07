import type { OpenSearch } from "../types";

export const openSearches: OpenSearch[] = [
  {
    id: "S01",
    question: "What is the primary record for parameter-robust MPPI?",
    why: "Resolved on 30 September 2026. The record is arXiv:2601.02948, stored as L15. The citation count is still VERIFY LIVE.",
    suggestedQuery: "arXiv:2601.02948",
    blocks: "Citing the old placeholder, or claiming that online parameter beliefs inside robust MPPI are unstudied.",
  },
  {
    id: "S02",
    question: "What are the live citation counts for every row marked VERIFY LIVE?",
    why: "Citation counts change. Snapshots from 2026-09-30 are already labeled as snapshots. Missing counts must not be filled with zero.",
    suggestedQuery: "Each DOI or publisher page, checked on the day of submission",
    blocks: "A reference list that reports citation counts, and any argument from citation volume.",
  },
  {
    id: "S03",
    question: "Which publisher DOIs belong to L05, L06, L10, L12, and L14?",
    why: "Those rows have an arXiv, HAL, NSF, or PMLR link, or an explicit verify flag, instead of a checked DOI.",
    suggestedQuery: "Publisher DOI for each title and year",
    blocks: "A frozen IEEE-style reference entry for those papers.",
  },
  {
    id: "S04",
    question: "What are the complete author lists for L03 and L12, and the full names behind the initials in L08, L09, and L10?",
    why: "L03 names were read from the magazine feature page on 30 September 2026 and still need the PDF. L12 and the initialled lists in L08, L09, and L10 are still incomplete. L20’s long author list was read from HTML and was not checked against the Atom API.",
    suggestedQuery: "Publisher author metadata for each DOI or proceedings page",
    blocks: "Copying those author strings into the thesis bibliography.",
  },
  {
    id: "S05",
    question: "Does a mounted belt- or cable-driven command-to-joint model-selection study already tie delay, lag, torque scale, and friction to underactuated capture?",
    why: "T01 is a plausible gap. It is not a confirmed gap. This search has not been run inside the dashboard.",
    suggestedQuery:
      "belt OR cable driven, actuator delay, backlash, model selection, underactuated, swing-up",
    blocks: "Calling T01 confirmed, or calling the protocol method-novel, before this search is recorded.",
  },
  {
    id: "S06",
    question: "Who has already published identifiability results for input delay together with a lumped torque scale on an underactuated mechanism?",
    why: "Base-parameter identification is classical. The specific map is only plausible.",
    suggestedQuery:
      "input delay identifiability, torque constant, friction, underactuated, profile likelihood",
    blocks: "Treating T02 as an unoccupied method.",
  },
  {
    id: "S07",
    question: "Who has compared control-sequence count against model-scenario count at a fixed real-time propagation budget?",
    why: "Robust MPPI and sample-efficient CEM already cover the neighboring method families.",
    suggestedQuery:
      "MPPI scenario allocation, fixed computational budget, samples versus models, real-time MPC",
    blocks: "Describing T03 as a new algorithm rather than an empirical allocation study.",
  },
  {
    id: "S08",
    question: "Who has separated actuator delay from velocity-estimator phase lag inside sampling MPC?",
    why: "Observers are classical. The empirical split is the only opening, and it has not been searched here.",
    suggestedQuery:
      "velocity estimation delay, actuator delay, model predictive path integral, phase lag",
    blocks: "Claiming a new observer, or calling T04 a confirmed gap.",
  },
  {
    id: "S09",
    question: "What are the current venue metrics for IJRR, IJRNC, NeurIPS, CoRL/PMLR, ICRA, and CDC?",
    why: "The stored quartile table is the 2025 IEEE title list only. Non-IEEE and conference venues in the database have no metric on purpose.",
    suggestedQuery: "Journal citation reports or Scopus CiteScore for the submission year",
    blocks: "Assigning a quartile to ICRA, CDC, IJRR, IJRNC, NeurIPS, or PMLR from this dashboard.",
  },
  {
    id: "S10",
    question: "Does the Gandhi et al. robust MPPI paper evaluate each sampled sequence on a parameter ensemble?",
    why: "The stored limitation is a working reading of L04, not a quotation.",
    suggestedQuery: "Re-read IEEE RA-L 2021, DOI 10.1109/LRA.2021.3057563",
    blocks: "Writing that robust MPPI has never scored sequences on parameter plants.",
  },
  {
    id: "S11",
    question: "Did VIMPPI run on a physical Acrobot, or only on the RealAIGym simulator?",
    why: "The results section names an RTX 4070 Ti Super and 20 runs. The HTML read on 30 September 2026 does not say the arm was mounted. L16 must not be described as a belt-drive experiment, and it also must not be dismissed.",
    suggestedQuery: "Re-read arXiv:2505.05507 section IV and any linked repository for sim versus hardware.",
    blocks: "Saying VIMPPI already measured this belt drive, or saying it is irrelevant because the platform sentence is incomplete.",
  },
  {
    id: "S12",
    question: "Does any paper select among delay, lag, torque scale, backlash, and belt compliance on a belt-driven underactuated arm and test the choice on swing-up?",
    why: "The 30 September 2026 search found quasi-direct-drive CloudPendulum identification (L18) and MPPI on the Acrobot benchmark (L16). It did not find this belt channel. The search was not a full IEEE Xplore or Scopus sweep.",
    suggestedQuery:
      "belt-driven OR cable-driven, Acrobot OR underactuated, torque delay, backlash, model selection",
    blocks: "Calling the T01 gap confirmed.",
  },
];

export const literatureSearch = {
  date: "2026-09-30",
  method:
    "arXiv API for 2505.05507, 2504.05363, 2608.08952, 2608.09272, and 2601.02948, plus the arXiv HTML for 2503.15290 and the VIMPPI HTML. Not a systematic IEEE Xplore, Scopus, or Google Scholar search.",
  added: ["L16 VIMPPI", "L17 Burchard and Stark", "L18 Li et al.", "L19 Karydakis and Chatzilygeroudis", "L20 Wiebe et al. 2025"],
  updated: ["L03 author list from the magazine page", "L15 placeholder replaced by arXiv:2601.02948"],
};
