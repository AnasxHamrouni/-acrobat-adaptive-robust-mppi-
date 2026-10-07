import { BulletList, CommentBox, Section } from "../components/ui";
import { experiments } from "../data";
import { evaluationProtocol, gates } from "../data/project";
import type { DashboardApi } from "../state";
import type { ExperimentProgress } from "../types";

const PROGRESS: ExperimentProgress[] = ["Not started", "Ready", "Blocked", "Done"];

export function ExperimentsPage({ api }: { api: DashboardApi }) {
  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Experiment planner</p>
        <h1>Run the gates before comparing controllers.</h1>
        <p>
          A later bake-off does not repair an unidentified input channel. E09 is a
          prerequisite for any hardware trial. It is not a novelty claim. Progress marks
          are stored only in this browser.
        </p>
      </div>

      <Section title="Immediate experiments that decide the thesis direction.">
        <div className="gate-grid">
          <article>
            <h3>{gates.gate1.id}. Synchronization</h3>
            <p>{gates.gate1.question}</p>
            <p>
              <strong>If no. </strong>
              {gates.gate1.ifNo}
            </p>
            <p>
              <strong>If yes. </strong>
              {gates.gate1.ifYes}
            </p>
          </article>
          <article>
            <h3>{gates.gate2.id}. Channel shape</h3>
            <p>{gates.gate2.question}</p>
            <ul className="clean-list">
              {gates.gate2.outcomes.map((outcome) => (
                <li key={outcome.name}>
                  <strong>{outcome.name}. </strong>
                  {outcome.recommendation}
                </li>
              ))}
            </ul>
          </article>
          <article>
            <h3>{gates.gate3.id}. Repeatable parameters</h3>
            <p>{gates.gate3.question}</p>
            <p>
              <strong>If yes. </strong>
              {gates.gate3.ifYes}
            </p>
            <p>
              <strong>If no. </strong>
              {gates.gate3.ifNo}
            </p>
          </article>
        </div>
      </Section>

      <div className="stack">
        {experiments.map((experiment) => (
          <article key={experiment.id} className="panel">
            <div className="panel-head">
              <h2>
                {experiment.id}. {experiment.title}
              </h2>
              <label className="inline-filter">
                Progress
                <select
                  value={api.state.experimentStatus[experiment.id] ?? "Not started"}
                  onChange={(event) =>
                    api.setExperimentStatus(experiment.id, event.target.value as ExperimentProgress)
                  }
                >
                  {PROGRESS.map((status) => (
                    <option key={status} value={status}>
                      {status}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            {experiment.hypothesis ? (
              <p>
                <strong>Hypothesis. </strong>
                {experiment.hypothesis}
              </p>
            ) : null}
            {experiment.expectedFinding ? (
              <p>
                <strong>Expected finding, still unconfirmed. </strong>
                {experiment.expectedFinding}
              </p>
            ) : null}
            {experiment.keyQuestion ? (
              <p>
                <strong>Key question. </strong>
                {experiment.keyQuestion}
              </p>
            ) : null}
            {experiment.decisionRule ? (
              <p>
                <strong>Decision rule. </strong>
                {experiment.decisionRule}
              </p>
            ) : null}
            {experiment.stopCondition ? (
              <p className="callout red">
                <strong>Stop condition. </strong>
                {experiment.stopCondition}
              </p>
            ) : null}
            {experiment.negativeResultValue ? (
              <p>
                <strong>Value of a negative result. </strong>
                {experiment.negativeResultValue}
              </p>
            ) : null}
            {experiment.failureRisk ? (
              <p>
                <strong>Failure risk. </strong>
                {experiment.failureRisk}
              </p>
            ) : null}
            {experiment.requirement ? (
              <p className="callout amber">
                <strong>Requirement. </strong>
                {experiment.requirement}
              </p>
            ) : null}
            {experiment.broadGridLocation ? (
              <p className="fine">
                Broad grid: {experiment.broadGridLocation}. Selected validation:{" "}
                {experiment.selectedValidationLocation}.
              </p>
            ) : null}
            {experiment.sections.map((section) => (
              <section key={section.heading}>
                <h3>{section.heading}</h3>
                {section.items ? <BulletList items={section.items} /> : null}
              </section>
            ))}
            <CommentBox
              label="Note for this experiment"
              value={api.state.comments[`experiment:${experiment.id}`] ?? ""}
              onChange={(value) => api.setComment(`experiment:${experiment.id}`, value)}
            />
          </article>
        ))}
      </div>

      <Section title="Evaluation protocol" kicker="Declare this before the final comparison">
        <dl className="kv">
          <dt>Trials per principal controller</dt>
          <dd>
            {evaluationProtocol.preferredTrials} preferred. {evaluationProtocol.minimumTrials} is
            the minimum if time is short. {evaluationProtocol.trialNote}
          </dd>
          <dt>Success definition</dt>
          <dd>
            Example only, not yet the definition: {evaluationProtocol.successExample}{" "}
            {evaluationProtocol.successRequirement} The exact region is unconfirmed until it is
            written down.
          </dd>
        </dl>
        <h3>Randomization and retention</h3>
        <BulletList items={evaluationProtocol.randomization} />
        <h3>Plots to pre-commit</h3>
        <BulletList items={evaluationProtocol.plots} />
        <h3>Failure categories</h3>
        <p className="fine">Keep every category, including unclassified mechanical faults. Do not drop stops.</p>
        <BulletList items={evaluationProtocol.failureCategories} />
      </Section>
    </div>
  );
}
