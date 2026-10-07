import { topics } from "./data";
import { decisionScore, type ScoreResult } from "./scoring";
import type { Topic, TopicScores, Weights } from "./types";

export interface RankedTopic {
  topic: Topic;
  scores: TopicScores;
  result: ScoreResult;
  scoreRank: number;
}

export function rankTopics(
  scoreMap: Record<string, TopicScores>,
  weights: Weights,
): RankedTopic[] {
  const ordered = topics
    .map((topic) => {
      const scores = scoreMap[topic.id] ?? topic.scores;
      return { topic, scores, result: decisionScore(scores, weights) };
    })
    .sort(
      (a, b) =>
        b.result.normalized - a.result.normalized ||
        a.topic.authorRank - b.topic.authorRank,
    );
  return ordered.map((item, index) => ({ ...item, scoreRank: index + 1 }));
}
