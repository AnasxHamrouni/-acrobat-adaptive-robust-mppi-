import type { ScoreKey, TopicScores, Weights } from "./types";

export const DEFAULT_WEIGHTS: Weights = {
  novelty: 0.22,
  researchNeed: 0.2,
  hardwareFit: 0.18,
  feasibility: 0.18,
  evidenceStrength: 0.12,
  publicationPotential: 0.1,
  saturationRisk: 0.15,
  hardwareDependencyRisk: 0.1,
};

export const SCORE_META: Record<
  ScoreKey,
  { label: string; help: string; penalty: boolean }
> = {
  novelty: {
    label: "Novelty confidence",
    help: "Judgment that a delimited contribution remains after separating method, empirical, application, benchmark, negative-result, and engineering novelty. A missing identical title does not raise this score.",
    penalty: false,
  },
  researchNeed: {
    label: "Research significance",
    help: "Importance beyond this particular Acrobot: whether another belt-driven, geared, or underactuated system would still need the answer.",
    penalty: false,
  },
  hardwareFit: {
    label: "Hardware fit",
    help: "Whether the available belt-driven Acrobot, 24 V supply, classical CAN bus, encoders, and Jetson can actually produce the evidence.",
    penalty: false,
  },
  feasibility: {
    label: "Bachelor feasibility",
    help: "Whether one bachelor thesis can finish the study, including writing, without expanding into dual control, formal tube MPC, or a new learning method.",
    penalty: false,
  },
  evidenceStrength: {
    label: "Strength of expected evidence",
    help: "How decisive the planned repeated trials, held-out predictions, and pre-declared success rule can be if they are actually run.",
    penalty: false,
  },
  publicationPotential: {
    label: "Publication potential",
    help: "Chance of a later journal or robotics/control paper. This is not the same as thesis feasibility. A saturated method family stays hard to publish even if the experiment works.",
    penalty: false,
  },
  saturationRisk: {
    label: "Prior-art saturation risk",
    help: "How occupied the method family already is. A higher score lowers the decision-support total. Saturation is about claims, not about whether the hardware work is still worth doing.",
    penalty: true,
  },
  hardwareDependencyRisk: {
    label: "Dependence on unfinished hardware",
    help: "How much the topic waits on external-encoder bring-up, mounted torque-mode timing, or the unfinished Jetson GPU kernel. A higher score lowers the total.",
    penalty: true,
  },
};

export const SCORE_KEYS = Object.keys(SCORE_META) as ScoreKey[];

export interface TermContribution {
  key: ScoreKey;
  label: string;
  score: number;
  weight: number;
  signed: number;
  penalty: boolean;
}

export interface ScoreResult {
  raw: number;
  normalized: number;
  minRaw: number;
  maxRaw: number;
  terms: TermContribution[];
  valid: boolean;
}

function benefitWeightSum(weights: Weights): number {
  return (
    weights.novelty +
    weights.researchNeed +
    weights.hardwareFit +
    weights.feasibility +
    weights.evidenceStrength +
    weights.publicationPotential
  );
}

function penaltyWeightSum(weights: Weights): number {
  return weights.saturationRisk + weights.hardwareDependencyRisk;
}

export function contributions(scores: TopicScores, weights: Weights): TermContribution[] {
  return SCORE_KEYS.map((key) => {
    const meta = SCORE_META[key];
    const weight = weights[key];
    const score = scores[key];
    const signed = meta.penalty ? -weight * score : weight * score;
    return {
      key,
      label: meta.label,
      score,
      weight,
      signed,
      penalty: meta.penalty,
    };
  });
}

export function decisionScore(scores: TopicScores, weights: Weights): ScoreResult {
  const terms = contributions(scores, weights);
  const raw = terms.reduce((sum, term) => sum + term.signed, 0);
  const benefits = benefitWeightSum(weights);
  const penalties = penaltyWeightSum(weights);
  const maxRaw = benefits * 5 - penalties * 1;
  const minRaw = benefits * 1 - penalties * 5;
  const span = maxRaw - minRaw;
  const valid = span !== 0 && benefits + penalties > 0;
  const normalized = valid ? ((raw - minRaw) / span) * 100 : 0;
  return { raw, normalized, minRaw, maxRaw, terms, valid };
}

export function formatScore(value: number): string {
  return (Math.round(value * 10) / 10).toFixed(1);
}

export function formatRaw(value: number): string {
  return (Math.round(value * 100) / 100).toFixed(2);
}

export function clampScore(value: number): number {
  if (!Number.isFinite(value)) return 1;
  return Math.min(5, Math.max(1, Math.round(value)));
}

export function clampWeight(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.min(1, Math.max(0, Math.round(value * 100) / 100));
}
