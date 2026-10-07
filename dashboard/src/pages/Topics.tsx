import { useMemo } from "react";
import { BulletList, CommentBox, UncertaintyBadge, toneForStatus, Badge } from "../components/ui";
import { literatureById } from "../data";
import { rankTopics } from "../rank";
import { formatScore } from "../scoring";
import type { DashboardApi } from "../state";

export function TopicsPage({
  api,
  onOpenMemo,
}: {
  api: DashboardApi;
  onOpenMemo: () => void;
}) {
  const ranked = useMemo(
    () => rankTopics(api.state.scores, api.state.weights),
    [api.state.scores, api.state.weights],
  );
  const selected = ranked.find((item) => item.topic.id === api.state.selectedTopicId) ?? ranked[0];
  const topic = selected.topic;

  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Alternative topics</p>
        <h1>Nine formulations, not nine confirmed gaps.</h1>
        <p>
          Author prior rank is the order supplied in September 2026. The decision-support
          score can reorder them. Gap status stays plausible or worse until a recorded
          search or experiment says otherwise.
        </p>
      </div>
      <div className="split topics-split">
        <div className="stack">
          {ranked
            .slice()
            .sort((a, b) => a.topic.authorRank - b.topic.authorRank)
            .map((item) => (
              <button
                key={item.topic.id}
                type="button"
                className={item.topic.id === topic.id ? "topic-link is-active" : "topic-link"}
                onClick={() => api.setSelectedTopicId(item.topic.id)}
              >
                <span>
                  <strong>
                    {item.topic.id}. {item.topic.title}
                  </strong>
                  <span className="fine">
                    Author prior #{item.topic.authorRank} · score rank {item.scoreRank} ·{" "}
                    {formatScore(item.result.normalized)}
                  </span>
                </span>
                <UncertaintyBadge label={item.topic.gapStatus} />
              </button>
            ))}
        </div>
        <article className="panel">
          <div className="badge-row">
            <Badge tone={toneForStatus(topic.status)}>{topic.status}</Badge>
            <UncertaintyBadge label={topic.gapStatus} />
          </div>
          <h2>{topic.title}</h2>
          <p className="lead">{topic.shortClaim}</p>
          <p>{topic.gapNote}</p>
          <p>
            <strong>Novelty risk. </strong>
            {topic.noveltyRisk}
          </p>
          <p>
            <strong>Falsifying result that can still be useful. </strong>
            {topic.falsifyingResult}
          </p>
          <h3>Stop this formulation if</h3>
          <BulletList items={topic.formulationStops} />
          <h3>Hardware gates</h3>
          <dl className="kv">
            <dt>External encoders</dt>
            <dd>
              {topic.requiresExternalEncoders ? "Required. " : "Not required. "}
              {topic.encoderNote}
            </dd>
            <dt>Jetson GPU kernel</dt>
            <dd>
              {topic.requiresGpuKernel ? "Required. " : "Not required. "}
              {topic.gpuNote}
            </dd>
            <dt>Negative result</dt>
            <dd>
              {topic.survivesNegativeResult ? "The thesis can survive it. " : "The thesis cannot use it as the result. "}
              {topic.negativeResultNote}
            </dd>
          </dl>
          {topic.sections.map((section) => (
            <section key={section.heading}>
              <h3>{section.heading}</h3>
              {section.paragraphs?.map((paragraph) => (
                <p key={paragraph}>{paragraph}</p>
              ))}
              {section.items ? <BulletList items={section.items} /> : null}
            </section>
          ))}
          <h3>Closest stored prior art</h3>
          <ul className="clean-list">
            {topic.priorArtIds.map((id) => {
              const paper = literatureById[id];
              return (
                <li key={id}>
                  <strong>{id}.</strong> {paper.title} ({paper.year ?? "year unverified"}).{" "}
                  {paper.referenceStatus ===
                  "Blocked — do not cite until the primary record is checked"
                    ? "Blocked until the primary record is checked."
                    : `Rules out: ${paper.invalidates[0]}`}
                </li>
              );
            })}
          </ul>
          {topic.suggestedVenues.length > 0 ? (
            <>
              <h3>Venues named in the notes</h3>
              <p className="fine">
                Names only. A matching quartile is shown on the evidence page when the venue
                is in the supplied 2025 IEEE extract. A name here is not an acceptance estimate.
              </p>
              <BulletList items={topic.suggestedVenues} />
            </>
          ) : null}
          <div className="button-row">
            <button type="button" className="button" onClick={onOpenMemo}>
              Open decision memo
            </button>
          </div>
          <CommentBox
            label="Working note for this topic, stored in this browser"
            value={api.state.comments[`topic:${topic.id}`] ?? ""}
            onChange={(value) => api.setComment(`topic:${topic.id}`, value)}
          />
        </article>
      </div>
    </div>
  );
}
