import { useMemo, useState } from "react";
import { BulletList, CommentBox, UncertaintyBadge, Badge, toneForStatus } from "../components/ui";
import { experimentById, literatureById, topics } from "../data";
import { proposal } from "../data/project";
import { formatRaw, formatScore, SCORE_META } from "../scoring";
import { rankTopics } from "../rank";
import type { DashboardApi } from "../state";
import type { Experiment } from "../types";

function summarizeExperiment(experiment: Experiment): string {
  return (
    experiment.decisionRule ??
    experiment.requirement ??
    experiment.hypothesis ??
    experiment.keyQuestion ??
    experiment.expectedFinding ??
    `Covers ${experiment.sections.map((section) => section.heading.toLowerCase()).join(", ")}.`
  );
}

export function MemoPage({ api }: { api: DashboardApi }) {
  const [copied, setCopied] = useState(false);
  const ranked = useMemo(
    () => rankTopics(api.state.scores, api.state.weights),
    [api.state.scores, api.state.weights],
  );
  const selected = ranked.find((item) => item.topic.id === api.state.selectedTopicId) ?? ranked[0];
  const topic = selected.topic;
  const papers = topic.priorArtIds.map((id) => literatureById[id]);
  const experiments = topic.experimentIds.map((id) => experimentById[id]);
  const note = api.state.comments[`topic:${topic.id}`] ?? "";
  const memoNote = api.state.comments.memo ?? "";

  const markdown = buildMarkdown(selected, note, memoNote);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(markdown);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Decision memo</p>
        <h1>One topic, written as a claim that can fail.</h1>
        <label className="inline-filter">
          Subject
          <select
            value={topic.id}
            onChange={(event) => api.setSelectedTopicId(event.target.value)}
          >
            {topics.map((item) => (
              <option key={item.id} value={item.id}>
                {item.id}. {item.title}
              </option>
            ))}
          </select>
        </label>
      </div>

      <article className="memo">
        <header>
          <p>Memorandum</p>
          <h2>{topic.title}</h2>
          <p>
            {topic.id} · author prior #{topic.authorRank} · decision-support score{" "}
            {formatScore(selected.result.normalized)} / 100
          </p>
        </header>

        <p className="callout amber">
          Decision-support score based on editable weights. This is not a scientific
          measurement. Raw total {formatRaw(selected.result.raw)} on a scale from{" "}
          {formatRaw(selected.result.minRaw)} to {formatRaw(selected.result.maxRaw)}.
        </p>

        <div className="badge-row">
          <Badge tone={toneForStatus(topic.status)}>{topic.status}</Badge>
          <UncertaintyBadge label={topic.gapStatus} />
        </div>

        <h3>Claim under test</h3>
        <p>{topic.shortClaim}</p>
        <p>{topic.gapNote}</p>

        <h3>Novelty, stated narrowly</h3>
        <ul className="clean-list">
          {topic.noveltyAssessments.map((item) => (
            <li key={item.kind}>
              <strong>{item.kind}: {item.level}. </strong>
              {item.note}
            </li>
          ))}
        </ul>
        <p>
          <strong>Overclaim risk. </strong>
          {topic.noveltyRisk}
        </p>

        <h3>Falsifying assumptions</h3>
        <p>
          <strong>Result that can change the claim and still be worth writing. </strong>
          {topic.falsifyingResult}
        </p>
        <p>
          <strong>Negative-result survival. </strong>
          {topic.negativeResultNote}
        </p>
        <p>Stop the formulation if:</p>
        <BulletList items={topic.formulationStops} />
        {topic.id === "T01" || topic.id === "T02" ? (
          <p>
            <strong>Original adaptive claim. </strong>
            {proposal.assumptionThatBreaksOriginal}
          </p>
        ) : null}

        <h3>Required experiments</h3>
        <ul className="clean-list">
          {experiments.map((experiment) => (
            <li key={experiment.id}>
              <strong>
                {experiment.id}. {experiment.title}.{" "}
              </strong>
              {summarizeExperiment(experiment)}
            </li>
          ))}
        </ul>

        <h3>Baselines</h3>
        <p>
          Energy shaping plus a local stabilizer is the mandatory classical baseline.
          Nominal MPPI with a fixed delay and static scenario MPPI are the sampling
          baselines. Adaptive variants are included only when identifiability survives
          E03. Fairness requires the same torque, current, torque-rate, and wrap limits,
          the same sensing, the same success definition, and the same reset distribution.
        </p>

        <h3>Closest prior art in this database</h3>
        <ul className="clean-list">
          {papers.map((paper) => (
            <li key={paper.id}>
              <strong>
                {paper.id}. {paper.authors[0] ?? "Unverified authors"}, {paper.year ?? "year unverified"}.{" "}
              </strong>
              {paper.title}. {paper.referenceStatus}. Invalidates: {paper.invalidates.join("; ")}.
              Leaves open: {paper.leavesOpen.join("; ")}.
              {paper.doi ? (
                <>
                  {" "}
                  <a href={`https://doi.org/${paper.doi}`} target="_blank" rel="noreferrer">
                    {paper.doi}
                  </a>
                </>
              ) : paper.url ? (
                <>
                  {" "}
                  <a href={paper.url} target="_blank" rel="noreferrer">
                    Record
                  </a>
                </>
              ) : (
                " No verified link is stored."
              )}
            </li>
          ))}
        </ul>

        <h3>Hardware dependencies</h3>
        <p>
          {topic.requiresExternalEncoders ? "External encoders are required. " : "External encoders are not required. "}
          {topic.encoderNote}
        </p>
        <p>
          {topic.requiresGpuKernel ? "The Jetson GPU kernel is required. " : "The Jetson GPU kernel is not required. "}
          {topic.gpuNote}
        </p>

        <h3>Claims that remain off limits</h3>
        <BulletList items={proposal.claimsNotToMake} />

        <h3>Score terms</h3>
        <ul className="clean-list">
          {selected.result.terms.map((term) => (
            <li key={term.key}>
              {term.label}: score {term.score}, weight {term.weight.toFixed(2)}, signed{" "}
              {formatRaw(term.signed)}. {SCORE_META[term.key].help}
            </li>
          ))}
        </ul>

        <h3>Working notes</h3>
        {note ? <p>{note}</p> : <p className="fine">No topic note yet.</p>}
        <CommentBox
          label="Memo note, stored in this browser"
          value={memoNote}
          onChange={(value) => api.setComment("memo", value)}
        />
        <div className="button-row">
          <button type="button" className="button" onClick={() => void copy()}>
            {copied ? "Copied" : "Copy memo as Markdown"}
          </button>
        </div>
      </article>
    </div>
  );
}

function buildMarkdown(
  selected: ReturnType<typeof rankTopics>[number],
  topicNote: string,
  memoNote: string,
): string {
  const topic = selected.topic;
  const lines = [
    `# Decision memo: ${topic.id}. ${topic.title}`,
    "",
    `Decision-support score based on editable weights: ${formatScore(selected.result.normalized)} / 100.`,
    "This is not a scientific measurement.",
    "",
    `Gap status: ${topic.gapStatus}.`,
    "",
    topic.shortClaim,
    "",
    "## Falsifying result",
    topic.falsifyingResult,
    "",
    "## Required experiments",
    ...topic.experimentIds.map((id) => `- ${id}. ${experimentById[id].title}`),
    "",
    "## Closest prior art",
    ...topic.priorArtIds.map((id) => {
      const paper = literatureById[id];
      return `- ${id}. ${paper.title} (${paper.year ?? "year unverified"}). ${paper.referenceStatus}.`;
    }),
    "",
    "## Claims not to make",
    ...proposal.claimsNotToMake.map((claim) => `- ${claim}`),
    "",
    "## Notes",
    topicNote || "(none)",
    memoNote || "",
  ];
  return lines.join("\n");
}
