import type { ReactNode } from "react";
import type { UncertaintyLabel } from "../types";

export function cx(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

export function toneForStatus(status: string): "red" | "amber" | "green" | "blue" | "navy" {
  const value = status.toLowerCase();
  if (
    value.includes("dead end") ||
    value.includes("saturated") ||
    value.includes("not novel") ||
    value.includes("incorrect") ||
    value.includes("blocked")
  ) {
    return "red";
  }
  if (
    value.includes("drift") ||
    value.includes("occupied") ||
    value.includes("weak") ||
    value.includes("unconfirmed") ||
    value.includes("plausible") ||
    value.includes("verify") ||
    value.includes("incomplete") ||
    value.includes("provisional") ||
    value.includes("ablation") ||
    value.includes("too large")
  ) {
    return "amber";
  }
  if (value.includes("recommended") || value.includes("strongly") || value.includes("mandatory")) {
    return "green";
  }
  if (value.includes("confirmed")) return "blue";
  return "navy";
}

export function toneForUncertainty(
  label: UncertaintyLabel,
): "red" | "amber" | "green" | "blue" | "navy" {
  if (label === "Confirmed") return "blue";
  if (label === "Strongly supported") return "green";
  if (label === "Plausible" || label === "Unconfirmed") return "amber";
  return "red";
}

export function Badge({
  tone,
  children,
}: {
  tone: "red" | "amber" | "green" | "blue" | "navy";
  children: ReactNode;
}) {
  return <span className={cx("badge", `badge-${tone}`)}>{children}</span>;
}

export function UncertaintyBadge({ label }: { label: UncertaintyLabel }) {
  return <Badge tone={toneForUncertainty(label)}>{label}</Badge>;
}

const UNCERTAINTY_HELP: Record<UncertaintyLabel, string> = {
  Confirmed:
    "Checked against a primary source or a completed experiment. This database almost never uses this label.",
  "Strongly supported":
    "Identified by a supplied DOI, venue, or project fact, but not re-fetched in this session, or not yet the final experimental claim.",
  Plausible:
    "Consistent with the recorded literature and hardware, but not established by a search or experiment stored here.",
  Unconfirmed: "An identifier, author list, citation count, or required fact is missing or explicitly marked for checking.",
  Saturated: "The method family or claim is already established. Repeating it is not a contribution.",
  "Dead end as formulated":
    "The claim cannot be identified or defended in the stated form. Reformulate it before spending experiments.",
};

export function UncertaintyLegend() {
  const labels = Object.keys(UNCERTAINTY_HELP) as UncertaintyLabel[];
  return (
    <div className="legend-grid">
      {labels.map((label) => (
        <div key={label} className="legend-item">
          <UncertaintyBadge label={label} />
          <p>{UNCERTAINTY_HELP[label]}</p>
        </div>
      ))}
    </div>
  );
}

export function Tip({ text, children }: { text: string; children: ReactNode }) {
  return (
    <span className="tip">
      <span className="tip-target" tabIndex={0}>
        {children}
      </span>
      <span className="tip-bubble" role="tooltip">
        {text}
      </span>
    </span>
  );
}

export function Section({
  title,
  kicker,
  children,
  action,
}: {
  title: string;
  kicker?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          {kicker ? <p className="kicker">{kicker}</p> : null}
          <h2>{title}</h2>
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

export function ScoreInput({
  value,
  label,
  help,
  onChange,
}: {
  value: number;
  label: string;
  help: string;
  onChange: (value: number) => void;
}) {
  return (
    <Tip text={help}>
      <label className="score-field">
        <span>{label}</span>
        <input
          type="number"
          min={1}
          max={5}
          step={1}
          value={value}
          aria-label={label}
          onChange={(event) => onChange(Number(event.target.value))}
        />
      </label>
    </Tip>
  );
}

export function CommentBox({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="comment">
      <span>{label}</span>
      <textarea value={value} onChange={(event) => onChange(event.target.value)} rows={4} />
    </label>
  );
}

export function BulletList({ items }: { items: string[] }) {
  return (
    <ul className="clean-list">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}
