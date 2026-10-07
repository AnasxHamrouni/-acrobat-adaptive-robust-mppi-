export type UncertaintyLabel =
  | "Confirmed"
  | "Strongly supported"
  | "Plausible"
  | "Unconfirmed"
  | "Saturated"
  | "Dead end as formulated";

export type NoveltyLevel =
  | "Primary contribution"
  | "Supporting"
  | "Weak"
  | "Not a contribution"
  | "Already occupied";

export type NoveltyKind =
  | "Method"
  | "Empirical"
  | "Application"
  | "Benchmark/dataset"
  | "Negative-result or boundary"
  | "Engineering";

export interface NoveltyAssessment {
  kind: NoveltyKind;
  level: NoveltyLevel;
  note: string;
}

export interface TopicScores {
  novelty: number;
  researchNeed: number;
  hardwareFit: number;
  feasibility: number;
  evidenceStrength: number;
  publicationPotential: number;
  saturationRisk: number;
  hardwareDependencyRisk: number;
}

export interface TopicSection {
  heading: string;
  paragraphs?: string[];
  items?: string[];
}

export interface Topic {
  id: string;
  authorRank: number;
  title: string;
  status: string;
  shortClaim: string;
  scores: TopicScores;
  gapStatus: UncertaintyLabel;
  gapNote: string;
  noveltyAssessments: NoveltyAssessment[];
  noveltyRisk: string;
  falsifyingResult: string;
  formulationStops: string[];
  requiresExternalEncoders: boolean;
  encoderNote: string;
  requiresGpuKernel: boolean;
  gpuNote: string;
  survivesNegativeResult: boolean;
  negativeResultNote: string;
  experimentIds: string[];
  priorArtIds: string[];
  suggestedVenues: string[];
  sections: TopicSection[];
}

export type CitationStatus =
  | "Snapshot"
  | "VERIFY LIVE"
  | "TOO RECENT / VERIFY"
  | "Not recorded";

export type ReferenceStatus =
  | "Provisional bibliographic record"
  | "Incomplete — verify before citing"
  | "Blocked — do not cite until the primary record is checked";

export interface LiteratureRecord {
  id: string;
  authors: string[];
  authorNote: string;
  title: string;
  venue: string;
  year: number | null;
  month?: number | null;
  yearNote: string | null;
  publicationType: string;
  doi: string | null;
  doiStatus: string;
  url: string | null;
  urlNote: string | null;
  citationCount: number | null;
  citationProvider: string | null;
  retrievalDate: string | null;
  citationStatus: CitationStatus;
  venueQuartile: string | null;
  venueMetric: string | null;
  metricYear: string | null;
  mainResult: string;
  methodDetail: string;
  hardwareOrModel: string;
  invalidates: string[];
  leavesOpen: string[];
  evidenceQuality: UncertaintyLabel;
  evidenceNote: string;
  notes: string;
  referenceStatus: ReferenceStatus;
  constrainsTopicIds: string[];
}

export interface Experiment {
  id: string;
  title: string;
  hypothesis?: string;
  expectedFinding?: string;
  negativeResultValue?: string;
  keyQuestion?: string;
  failureRisk?: string;
  decisionRule?: string;
  stopCondition?: string;
  requirement?: string;
  broadGridLocation?: string;
  selectedValidationLocation?: string;
  sections: TopicSection[];
}

export interface ClaimElement {
  element: string;
  status: string;
  reason: string;
  remaining: string;
}

export interface VenueMetric {
  venue: string;
  jif: number;
  fiveYearJif: number | null;
  quartile: string;
  citeScore: number;
}

export interface OpenSearch {
  id: string;
  question: string;
  why: string;
  suggestedQuery: string;
  blocks: string;
}

export interface RangeParam {
  name: string;
  low: string;
  high: string;
  unit: string;
}

export type ExperimentProgress = "Not started" | "Ready" | "Blocked" | "Done";
export type SearchProgress = "Not checked" | "Checked — still open" | "Resolved";

export type ScoreKey = keyof TopicScores;

export interface Weights {
  novelty: number;
  researchNeed: number;
  hardwareFit: number;
  feasibility: number;
  evidenceStrength: number;
  publicationPotential: number;
  saturationRisk: number;
  hardwareDependencyRisk: number;
}
