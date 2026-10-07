import { useEffect, useState } from "react";
import { topics } from "./data";
import { clampScore, clampWeight, DEFAULT_WEIGHTS } from "./scoring";
import type {
  ExperimentProgress,
  ScoreKey,
  SearchProgress,
  TopicScores,
  Weights,
} from "./types";

const STORAGE_KEY = "acrobot-research-dashboard-v1";

export interface PersistedState {
  version: 2;
  weights: Weights;
  scores: Record<string, TopicScores>;
  comments: Record<string, string>;
  selectedTopicId: string;
  experimentStatus: Record<string, ExperimentProgress>;
  searchStatus: Record<string, SearchProgress>;
}

function defaultScores(): Record<string, TopicScores> {
  return Object.fromEntries(topics.map((topic) => [topic.id, { ...topic.scores }]));
}

export function defaultState(): PersistedState {
  return {
    version: 2,
    weights: { ...DEFAULT_WEIGHTS },
    scores: defaultScores(),
    comments: {},
    selectedTopicId: "T01",
    experimentStatus: {},
    searchStatus: {},
  };
}

function isScoreBlock(value: unknown): value is TopicScores {
  if (!value || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  const keys: ScoreKey[] = [
    "novelty",
    "researchNeed",
    "hardwareFit",
    "feasibility",
    "evidenceStrength",
    "publicationPotential",
    "saturationRisk",
    "hardwareDependencyRisk",
  ];
  return keys.every((key) => typeof record[key] === "number");
}

function sameScores(left: TopicScores, right: TopicScores): boolean {
  return (Object.keys(left) as ScoreKey[]).every((key) => left[key] === right[key]);
}

const SCORES_BEFORE_30_SEP_SEARCH: Record<string, TopicScores> = {
  T01: {
    novelty: 4,
    researchNeed: 5,
    hardwareFit: 5,
    feasibility: 4,
    evidenceStrength: 5,
    publicationPotential: 4,
    saturationRisk: 2,
    hardwareDependencyRisk: 3,
  },
  T02: {
    novelty: 4,
    researchNeed: 5,
    hardwareFit: 5,
    feasibility: 4,
    evidenceStrength: 4,
    publicationPotential: 4,
    saturationRisk: 2,
    hardwareDependencyRisk: 3,
  },
};

function sanitize(raw: unknown): PersistedState {
  const base = defaultState();
  if (!raw || typeof raw !== "object") return base;
  const parsed = raw as Omit<Partial<PersistedState>, "version"> & { version?: number };
  if (parsed.version !== 1 && parsed.version !== 2) return base;

  const weights = { ...base.weights };
  if (parsed.weights && typeof parsed.weights === "object") {
    (Object.keys(weights) as (keyof Weights)[]).forEach((key) => {
      const value = parsed.weights?.[key];
      if (typeof value === "number") weights[key] = clampWeight(value);
    });
  }

  const scores = { ...base.scores };
  if (parsed.scores && typeof parsed.scores === "object") {
    for (const topic of topics) {
      const stored = parsed.scores[topic.id];
      if (!isScoreBlock(stored)) continue;
      scores[topic.id] = {
        novelty: clampScore(stored.novelty),
        researchNeed: clampScore(stored.researchNeed),
        hardwareFit: clampScore(stored.hardwareFit),
        feasibility: clampScore(stored.feasibility),
        evidenceStrength: clampScore(stored.evidenceStrength),
        publicationPotential: clampScore(stored.publicationPotential),
        saturationRisk: clampScore(stored.saturationRisk),
        hardwareDependencyRisk: clampScore(stored.hardwareDependencyRisk),
      };
      if (
        parsed.version === 1 &&
        SCORES_BEFORE_30_SEP_SEARCH[topic.id] &&
        sameScores(scores[topic.id], SCORES_BEFORE_30_SEP_SEARCH[topic.id])
      ) {
        scores[topic.id] = {
          ...scores[topic.id],
          saturationRisk: base.scores[topic.id].saturationRisk,
        };
      }
    }
  }

  const comments: Record<string, string> = {};
  if (parsed.comments && typeof parsed.comments === "object") {
    for (const [key, value] of Object.entries(parsed.comments)) {
      if (typeof value === "string") comments[key] = value;
    }
  }

  const selectedTopicId = topics.some((topic) => topic.id === parsed.selectedTopicId)
    ? parsed.selectedTopicId!
    : base.selectedTopicId;

  const experimentStatus: Record<string, ExperimentProgress> = {};
  const allowedExperiment: ExperimentProgress[] = ["Not started", "Ready", "Blocked", "Done"];
  if (parsed.experimentStatus && typeof parsed.experimentStatus === "object") {
    for (const [key, value] of Object.entries(parsed.experimentStatus)) {
      if (allowedExperiment.includes(value)) experimentStatus[key] = value;
    }
  }

  const searchStatus: Record<string, SearchProgress> = {};
  const allowedSearch: SearchProgress[] = ["Not checked", "Checked — still open", "Resolved"];
  if (parsed.searchStatus && typeof parsed.searchStatus === "object") {
    for (const [key, value] of Object.entries(parsed.searchStatus)) {
      if (allowedSearch.includes(value)) searchStatus[key] = value;
    }
  }

  return {
    version: 2,
    weights,
    scores,
    comments,
    selectedTopicId,
    experimentStatus,
    searchStatus,
  };
}

function loadState(): PersistedState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaultState();
    return sanitize(JSON.parse(raw));
  } catch {
    return defaultState();
  }
}

export function usePersistedState() {
  const [state, setState] = useState<PersistedState>(loadState);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  }, [state]);

  const setWeight = (key: keyof Weights, value: number) => {
    setState((current) => ({
      ...current,
      weights: { ...current.weights, [key]: clampWeight(value) },
    }));
  };

  const setScore = (topicId: string, key: ScoreKey, value: number) => {
    setState((current) => ({
      ...current,
      scores: {
        ...current.scores,
        [topicId]: { ...current.scores[topicId], [key]: clampScore(value) },
      },
    }));
  };

  const setComment = (key: string, value: string) => {
    setState((current) => ({
      ...current,
      comments: { ...current.comments, [key]: value },
    }));
  };

  const setSelectedTopicId = (selectedTopicId: string) => {
    setState((current) => ({ ...current, selectedTopicId }));
  };

  const setExperimentStatus = (id: string, status: ExperimentProgress) => {
    setState((current) => ({
      ...current,
      experimentStatus: { ...current.experimentStatus, [id]: status },
    }));
  };

  const setSearchStatus = (id: string, status: SearchProgress) => {
    setState((current) => ({
      ...current,
      searchStatus: { ...current.searchStatus, [id]: status },
    }));
  };

  const resetWeights = () => {
    setState((current) => ({ ...current, weights: { ...DEFAULT_WEIGHTS } }));
  };

  const resetScores = () => {
    setState((current) => ({ ...current, scores: defaultScores() }));
  };

  const resetAll = () => {
    localStorage.removeItem(STORAGE_KEY);
    setState(defaultState());
  };

  return {
    state,
    setWeight,
    setScore,
    setComment,
    setSelectedTopicId,
    setExperimentStatus,
    setSearchStatus,
    resetWeights,
    resetScores,
    resetAll,
  };
}

export type DashboardApi = ReturnType<typeof usePersistedState>;
