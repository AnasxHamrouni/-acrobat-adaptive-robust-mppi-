import { useMemo, useState } from "react";
import { RadarChart, ScatterPlot } from "../components/charts";
import { FilterGroup } from "../components/table";
import {
  Badge,
  BulletList,
  ScoreInput,
  Section,
  Tip,
  UncertaintyBadge,
  UncertaintyLegend,
  toneForStatus,
} from "../components/ui";
import { experimentById } from "../data";
import {
  conclusions,
  gates,
  preferredPackage,
  project,
  proposal,
} from "../data/project";
import { formatRaw, formatScore, SCORE_KEYS, SCORE_META } from "../scoring";
import { rankTopics } from "../rank";
import type { DashboardApi } from "../state";
import type { Topic } from "../types";

type Tri = "all" | "yes" | "no";

function matches(topic: Topic, encoders: Tri, gpu: Tri, negative: Tri): boolean {
  if (encoders === "yes" && !topic.requiresExternalEncoders) return false;
  if (encoders === "no" && topic.requiresExternalEncoders) return false;
  if (gpu === "yes" && !topic.requiresGpuKernel) return false;
  if (gpu === "no" && topic.requiresGpuKernel) return false;
  if (negative === "yes" && !topic.survivesNegativeResult) return false;
  if (negative === "no" && topic.survivesNegativeResult) return false;
  return true;
}

export function ExecutivePage({
  api,
  onOpenMemo,
}: {
  api: DashboardApi;
  onOpenMemo: () => void;
}) {
  const [encoders, setEncoders] = useState<Tri>("all");
  const [gpu, setGpu] = useState<Tri>("all");
  const [negative, setNegative] = useState<Tri>("all");
  const [authorOrder, setAuthorOrder] = useState(false);

  const ranked = useMemo(
    () => rankTopics(api.state.scores, api.state.weights),
    [api.state.scores, api.state.weights],
  );
  const visible = ranked.filter((item) => matches(item.topic, encoders, gpu, negative));
  const ordered = authorOrder
    ? visible.slice().sort((a, b) => a.topic.authorRank - b.topic.authorRank)
    : visible;
  const selected =
    ranked.find((item) => item.topic.id === api.state.selectedTopicId) ?? ranked[0];
  const leader = ranked[0];
  const priorPrimary = ranked.find((item) => item.topic.id === "T01");

  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Decision support · {project.systemStatusDate}</p>
        <h1>Which question is still worth a thesis?</h1>
        <p>
          The number on each topic is a decision-support score based on editable weights.
          It is not a scientific measurement. A topic is not novel because no identical
          title is stored here. Method, empirical, application, benchmark, negative-result,
          and engineering novelty are scored separately.
        </p>
        <p className="callout amber">
          A literature pass on 30 September 2026 added VIMPPI (L16) and four neighboring
          Acrobot papers, and replaced the blocked L15 placeholder with arXiv:2601.02948.
          Default saturation risk for T01 and T02 is now 3. If this browser still shows 2
          and the other scores are untouched, reload once; edited score vectors are left
          alone. Reset scores to load every revised default.
        </p>
      </div>

      <UncertaintyLegend />

      <div className="filter-bar">
        <FilterGroup
          label="External encoders"
          value={encoders}
          onChange={(value) => setEncoders(value as Tri)}
          options={[
            { id: "all", label: "All" },
            { id: "yes", label: "Required" },
            { id: "no", label: "Not required" },
          ]}
        />
        <FilterGroup
          label="Jetson GPU kernel"
          value={gpu}
          onChange={(value) => setGpu(value as Tri)}
          options={[
            { id: "all", label: "All" },
            { id: "yes", label: "Required" },
            { id: "no", label: "Not required" },
          ]}
        />
        <FilterGroup
          label="Negative experimental result"
          value={negative}
          onChange={(value) => setNegative(value as Tri)}
          options={[
            { id: "all", label: "All" },
            { id: "yes", label: "Thesis can survive" },
            { id: "no", label: "Does not survive" },
          ]}
        />
        <FilterGroup
          label="Order"
          value={authorOrder ? "author" : "score"}
          onChange={(value) => setAuthorOrder(value === "author")}
          options={[
            { id: "score", label: "Decision-support score" },
            { id: "author", label: "Author prior" },
          ]}
        />
      </div>

      {visible.length === 0 ? (
        <div className="callout amber">
          {gpu === "yes" ? (
            <p>
              No topic matches these filters. None of the nine topics requires the unfinished
              Jetson GPU kernel as a precondition. T03 still uses the 20 ms control deadline as
              its budget, and that budget can be studied as a propagation count without a new
              CUDA kernel. Implementing MPPI on the GPU is a weak engineering contribution in
              the proposal audit, not a research topic.
            </p>
          ) : (
            <p>No topic matches the current filters.</p>
          )}
        </div>
      ) : null}

      {leader && priorPrimary && leader.topic.id !== "T01" ? (
        <div className="callout amber">
          <p>
            Under the current weights, {leader.topic.id} leads with a decision-support score
            of {formatScore(leader.result.normalized)}. The supplied notes still name T01 as
            the strongest opportunity (score {formatScore(priorPrimary.result.normalized)}).
            The gap is a weighting result. The largest signed difference is{" "}
            {largestGap(leader, priorPrimary)}. Changing a weight changes the score. It does
            not change the literature.
          </p>
        </div>
      ) : null}

      <div className="split">
        <Section title="Ranked topics" kicker="Visible after filters">
          <ol className="rank-list">
            {ordered.map((item) => (
              <li key={item.topic.id}>
                <button
                  type="button"
                  className={item.topic.id === selected.topic.id ? "rank-item is-active" : "rank-item"}
                  onClick={() => api.setSelectedTopicId(item.topic.id)}
                >
                  <span className="rank-num">{authorOrder ? item.topic.authorRank : item.scoreRank}</span>
                  <span>
                    <strong>
                      {item.topic.id}. {item.topic.title}
                    </strong>
                    <span className="rank-meta">
                      <Badge tone={toneForStatus(item.topic.status)}>{item.topic.status}</Badge>
                      <UncertaintyBadge label={item.topic.gapStatus} />
                      <span>Author prior #{item.topic.authorRank}</span>
                    </span>
                  </span>
                  <span className="score-lockup">
                    <Tip text="Decision-support score based on editable weights. Not a scientific measurement.">
                      <span className="score-value">{formatScore(item.result.normalized)}</span>
                    </Tip>
                    <span className="fine">score / 100</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </Section>

        <Section
          title={selected.topic.title}
          kicker={`${selected.topic.id} · score rank ${selected.scoreRank} · author prior #${selected.topic.authorRank}`}
          action={
            <button type="button" className="button" onClick={onOpenMemo}>
              Decision memo
            </button>
          }
        >
          <div className="badge-row">
            <Badge tone={toneForStatus(selected.topic.status)}>{selected.topic.status}</Badge>
            <UncertaintyBadge label={selected.topic.gapStatus} />
            <Badge tone={selected.topic.survivesNegativeResult ? "green" : "red"}>
              {selected.topic.survivesNegativeResult
                ? "Survives a negative result"
                : "Does not survive a negative result"}
            </Badge>
            <Badge tone={selected.topic.requiresExternalEncoders ? "amber" : "navy"}>
              {selected.topic.requiresExternalEncoders
                ? "External encoders required"
                : "External encoders not required"}
            </Badge>
            <Badge tone={selected.topic.requiresGpuKernel ? "amber" : "navy"}>
              {selected.topic.requiresGpuKernel
                ? "Jetson GPU kernel required"
                : "GPU kernel not required"}
            </Badge>
          </div>
          <p className="lead">{selected.topic.shortClaim}</p>
          <p className="score-caption">
            Decision-support score based on editable weights:{" "}
            <strong>{formatScore(selected.result.normalized)}</strong> / 100. Raw weighted
            total {formatRaw(selected.result.raw)}, on a scale from {formatRaw(selected.result.minRaw)}{" "}
            to {formatRaw(selected.result.maxRaw)} at the current weights. This is not a
            scientific measurement. {project.scoreProvenance}
          </p>
          <p>{selected.topic.gapNote}</p>
          <h3>Novelty, by kind</h3>
          <div className="table-wrap chart-table">
            <table>
              <thead>
                <tr>
                  <th>Kind</th>
                  <th>Level</th>
                  <th>Reading</th>
                </tr>
              </thead>
              <tbody>
                {selected.topic.noveltyAssessments.map((item) => (
                  <tr key={item.kind}>
                    <td>{item.kind}</td>
                    <td>{item.level}</td>
                    <td>{item.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>How this score is built</h3>
          <div className="table-wrap chart-table">
            <table>
              <thead>
                <tr>
                  <th>Term</th>
                  <th>Score</th>
                  <th>Weight</th>
                  <th>Signed contribution</th>
                </tr>
              </thead>
              <tbody>
                {selected.result.terms.map((term) => (
                  <tr key={term.key}>
                    <td>
                      <Tip text={SCORE_META[term.key].help}>{term.label}</Tip>
                    </td>
                    <td className="num">{term.score}</td>
                    <td className="num">{term.penalty ? `−${term.weight.toFixed(2)}` : term.weight.toFixed(2)}</td>
                    <td className="num">{formatRaw(term.signed)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="edit-grid">
            {SCORE_KEYS.map((key) => (
              <ScoreInput
                key={key}
                label={SCORE_META[key].label}
                help={SCORE_META[key].help}
                value={selected.scores[key]}
                onChange={(value) => api.setScore(selected.topic.id, key, value)}
              />
            ))}
          </div>
        </Section>
      </div>

      {visible.length > 0 ? (
        <div className="split charts">
          <RadarChart topics={visible} />
          <ScatterPlot topics={visible} onSelect={api.setSelectedTopicId} />
        </div>
      ) : null}

      <Section title="Weights" kicker="Editable">
        <p>
          Default formula: 0.22 novelty + 0.20 research significance + 0.18 hardware fit +
          0.18 feasibility + 0.12 evidence strength + 0.10 publication potential − 0.15
          saturation risk − 0.10 hardware-dependency risk. The displayed 0–100 value rescales
          that raw total between the worst and best integer scores the current weights allow.
          Benefit weights do not need to sum to 1.
        </p>
        <div className="edit-grid">
          {SCORE_KEYS.map((key) => (
            <Tip key={key} text={SCORE_META[key].help}>
              <label className="score-field">
                <span>
                  {SCORE_META[key].penalty ? "Penalty · " : "Benefit · "}
                  {SCORE_META[key].label}
                </span>
                <input
                  type="number"
                  min={0}
                  max={1}
                  step={0.01}
                  value={api.state.weights[key]}
                  aria-label={`${SCORE_META[key].label} weight`}
                  onChange={(event) => api.setWeight(key, Number(event.target.value))}
                />
              </label>
            </Tip>
          ))}
        </div>
        <div className="button-row">
          <button type="button" className="button secondary" onClick={api.resetWeights}>
            Reset weights
          </button>
          <button type="button" className="button secondary" onClick={api.resetScores}>
            Reset scores
          </button>
        </div>
      </Section>

      <div className="split">
        <section className="panel danger-panel">
          <div className="panel-head">
            <h2>Claims you must not make.</h2>
          </div>
          <p>
            These claims are already occupied or false as formulated. Keeping the technique
            in the controller does not make the sentence true.
          </p>
          <BulletList items={proposal.claimsNotToMake} />
          <p>
            Also dead as formulated: estimating motor gain and belt efficiency as two
            parameters. Both multiply the same input path.
          </p>
        </section>
        <section className="panel">
          <div className="panel-head">
            <h2>Immediate experiments that decide the thesis direction.</h2>
          </div>
          <ol className="gate-list">
            <li>
              <strong>{gates.gate1.question}</strong>
              <p>If no: {gates.gate1.ifNo}</p>
              <p>If yes: {gates.gate1.ifYes}</p>
              <p className="fine">Resolved by {gates.gate1.experimentId}. {experimentById[gates.gate1.experimentId].stopCondition}</p>
            </li>
            <li>
              <strong>{gates.gate2.question}</strong>
              <p className="fine">Resolved by {gates.gate2.experimentId}, nested model comparison.</p>
            </li>
            <li>
              <strong>{gates.gate3.question}</strong>
              <p>If yes: {gates.gate3.ifYes}</p>
              <p>If no: {gates.gate3.ifNo}</p>
            </li>
          </ol>
        </section>
      </div>

      <Section title="Supplied working conclusions" kicker="September 2026 notes, not a new literature result">
        <p>
          These sentences came with the source notes. They can disagree with the score
          ranking above. Revisit them after the timing, model-selection, and identifiability
          experiments.
        </p>
        <dl className="kv">
          <dt>Strongest opportunity</dt>
          <dd>{conclusions.strongestOpportunity}</dd>
          <dt>Conditional opportunity</dt>
          <dd>{conclusions.conditionalOpportunity}</dd>
          <dt>Strongest compute topic</dt>
          <dd>{conclusions.strongestCompute}</dd>
          <dt>Strongest measurement topic</dt>
          <dd>{conclusions.strongestMeasurement}</dd>
          <dt>Strongest sim-to-real topic</dt>
          <dd>{conclusions.strongestSimToReal}</dd>
        </dl>
        <h3>Preferred package if the gates stay open</h3>
        <dl className="kv">
          <dt>Primary</dt>
          <dd>{preferredPackage.primary}</dd>
          <dt>Secondary</dt>
          <dd>{preferredPackage.secondary}</dd>
          <dt>Controller validation</dt>
          <dd>{preferredPackage.controllerValidation}</dd>
          <dt>Compute component</dt>
          <dd>{preferredPackage.computeComponent}</dd>
          <dt>Required baseline</dt>
          <dd>{preferredPackage.requiredBaseline}</dd>
          <dt>Safety</dt>
          <dd>{preferredPackage.safetyComponent}</dd>
        </dl>
        <p>{preferredPackage.reason}</p>
        <h3>Mandatory supporting work</h3>
        <BulletList items={conclusions.mandatorySupporting} />
        <h3>Do not use as the primary topic</h3>
        <BulletList items={conclusions.avoidAsPrimary} />
      </Section>
    </div>
  );
}

function largestGap(
  leader: ReturnType<typeof rankTopics>[number],
  other: ReturnType<typeof rankTopics>[number],
): string {
  const deltas = leader.result.terms
    .map((term, index) => ({
      label: term.label,
      delta: term.signed - other.result.terms[index].signed,
    }))
    .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta));
  const top = deltas[0];
  const sign = top.delta >= 0 ? "+" : "−";
  return `${top.label} (${sign}${formatRaw(Math.abs(top.delta))} for ${leader.topic.id} relative to ${other.topic.id})`;
}
