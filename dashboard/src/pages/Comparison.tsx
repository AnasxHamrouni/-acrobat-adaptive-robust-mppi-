import { useMemo, useState } from "react";
import { DataTable, type Column } from "../components/table";
import { Badge, Tip } from "../components/ui";
import { claimComparisons, meetingConclusion, paperComparisons, literatureById, citationSources, citationNotes } from "../data";
import { venueMetricFor } from "../data/project";
import type { ClaimComparison, ClaimStanding, PaperComparison } from "../data/comparison";

function formatYear(year: number | null, month?: number | null): string {
  if (year == null) return "";
  if (month == null) return String(year);
  const names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${names[month - 1]} ${year}`;
}
function standingTone(standing: ClaimStanding): "red" | "amber" | "green" {
  if (standing === "Open on this rig") return "green";
  if (standing === "Partly occupied") return "amber";
  return "red";
}

function citationCsv(id: string): string {
  const sources = citationSources[id] ?? [];
  if (sources.length === 0) return "VERIFY LIVE";
  return sources.map((source) => `${source.count} ${source.source} (${source.retrieved})`).join("; ");
}

function citationSort(id: string): number | null {
  const counts = (citationSources[id] ?? []).map((source) => source.count);
  return counts.length === 0 ? null : Math.max(...counts);
}

function CitedBy({ id }: { id: string }) {
  const sources = citationSources[id] ?? [];
  if (sources.length === 0) return <Badge tone="amber">VERIFY LIVE</Badge>;
  const hover = [
    ...sources.map((source) => `${source.source}: ${source.count}, snapshot ${source.retrieved}`),
    citationNotes[id] ?? "",
  ]
    .filter(Boolean)
    .join("\n");
  return (
    <Tip text={hover}>
      <span className="cite-stack">
        {sources.map((source) => (
          <span key={source.source}>
            <strong>{source.count}</strong> {source.source}
          </span>
        ))}
      </span>
    </Tip>
  );
}

const claimColumns: Column<ClaimComparison>[] = [
  {
    key: "standing",
    header: "Standing",
    sortValue: (row) => row.standing,
    csv: (row) => row.standing,
    render: (row) => <Badge tone={standingTone(row.standing)}>{row.standing}</Badge>,
  },
  {
    key: "claim",
    header: "Possible novelty claim",
    sortValue: (row) => row.claim,
    csv: (row) => row.claim,
    render: (row) => row.claim,
  },
  {
    key: "heldBy",
    header: "Who already holds it",
    sortValue: (row) => row.heldBy,
    csv: (row) => row.heldBy,
    render: (row) => row.heldBy,
  },
  {
    key: "consequence",
    header: "What to do with it",
    sortValue: (row) => row.consequence,
    csv: (row) => row.consequence,
    render: (row) => row.consequence,
  },
];

export function ComparisonPage() {
  const [family, setFamily] = useState("All");
  const [standing, setStanding] = useState("All");
  const families = ["All", ...Array.from(new Set(paperComparisons.map((row) => row.family)))];
  const standings = ["All", ...Array.from(new Set(claimComparisons.map((row) => row.standing)))];

  const claims = useMemo(
    () =>
      standing === "All"
        ? claimComparisons
        : claimComparisons.filter((row) => row.standing === standing),
    [standing],
  );
  const papers = useMemo(
    () =>
      family === "All" ? paperComparisons : paperComparisons.filter((row) => row.family === family),
    [family],
  );

  const paperColumns: Column<PaperComparison>[] = [
    {
      key: "id",
      header: "ID",
      sortValue: (row) => row.id,
      csv: (row) => row.id,
      render: (row) => row.id,
      className: "fit",
    },
    {
      key: "family",
      header: "Family",
      sortValue: (row) => row.family,
      csv: (row) => row.family,
      render: (row) => row.family,
    },
    {
      key: "problem",
      header: "Problem they attacked",
      sortValue: (row) => row.problem,
      csv: (row) => row.problem,
      render: (row) => row.problem,
    },
    {
      key: "method",
      header: "Method",
      sortValue: (row) => row.method,
      csv: (row) => row.method,
      render: (row) => row.method,
    },
    {
      key: "finding",
      header: "Finding",
      sortValue: (row) => row.finding,
      csv: (row) => row.finding,
      render: (row) => row.finding,
    },
    {
      key: "plant",
      header: "Plant",
      sortValue: (row) => row.plant,
      csv: (row) => row.plant,
      render: (row) => row.plant,
    },
    {
      key: "closes",
      header: "Novelty it closes",
      sortValue: (row) => row.closes,
      csv: (row) => row.closes,
      render: (row) => row.closes,
    },
    {
      key: "leaves",
      header: "What it leaves for this thesis",
      sortValue: (row) => row.leaves,
      csv: (row) => row.leaves,
      render: (row) => row.leaves,
    },
    {
      key: "year",
      header: "Year",
      sortValue: (row) => literatureById[row.id]?.year,
      csv: (row) => formatYear(literatureById[row.id]?.year ?? null, literatureById[row.id]?.month),
      render: (row) => {
        const paper = literatureById[row.id];
        const label = formatYear(paper?.year ?? null, paper?.month);
        if (!label) return <Badge tone="amber">Unverified</Badge>;
        return paper?.month ? <Tip text={paper.yearNote ?? "Month is the arXiv submission month."}>{label}</Tip> : label;
      },
      className: "num",
    },
    {
      key: "venue",
      header: "Venue",
      sortValue: (row) => literatureById[row.id]?.venue,
      csv: (row) => {
        const paper = literatureById[row.id];
        const metric = venueMetricFor(paper.venue);
        return metric ? `${paper.venue} (${metric.quartile}, JIF ${metric.jif}, 2025 IEEE list)` : paper.venue;
      },
      render: (row) => {
        const paper = literatureById[row.id];
        const metric = venueMetricFor(paper.venue);
        return (
          <div>
            {paper.venue}
            {paper.venueQuartile ? <div className="fine">{paper.venueQuartile}</div> : null}
            {metric ? (
              <div className="fine">
                JIF {metric.jif} · {metric.quartile}
              </div>
            ) : null}
          </div>
        );
      },
    },
    {
      key: "citations",
      header: "Citations",
      sortValue: (row) => citationSort(row.id),
      csv: (row) => citationCsv(row.id),
      render: (row) => <CitedBy id={row.id} />,
    },
  ];

  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Literature comparison · 6 October 2026</p>
        <h1>Which claim is still available?</h1>
        <p>
          Read the first table before the papers. A row is occupied when a stored paper already
          makes that sentence false. “Open on this rig” means no paper in this review closes it.
          That is not the same as a confirmed gap: IEEE Xplore and Scopus were not swept.
        </p>
      </div>

      <section className="panel">
        <p className="kicker">Claim to discuss</p>
        <h2>{meetingConclusion.claim}</h2>
        <p>{meetingConclusion.why}</p>
        <p>
          <Badge tone="red">Do not register</Badge> {meetingConclusion.doNotTitle}
        </p>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Claim board</h2>
          <label className="inline-filter">
            Standing
            <select value={standing} onChange={(event) => setStanding(event.target.value)}>
              {standings.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        </div>
        <DataTable
          rows={claims}
          columns={claimColumns}
          rowKey={(row) => row.id}
          searchText={(row) => `${row.claim} ${row.heldBy} ${row.consequence} ${row.standing}`}
          searchPlaceholder="Search claims"
          filename="novelty-claim-board.csv"
        />
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Paper comparison</h2>
          <label className="inline-filter">
            Family
            <select value={family} onChange={(event) => setFamily(event.target.value)}>
              {families.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p className="fine">
          Year and venue are the stored bibliographic record. Each citation line is one
          index. Hover a number to see the snapshot date. A missing source means that
          index had no verified count, so it is omitted rather than shown as zero.
        </p>
        <DataTable
          rows={papers}
          columns={paperColumns}
          rowKey={(row) => row.id}
          searchText={(row) => Object.values(row).join(" ")}
          searchPlaceholder="Search problems, methods, and findings"
          filename="literature-comparison.csv"
          wrapClassName="comparison-table"
          expanded={(row) => {
            const paper = literatureById[row.id];
            return (
              <div className="record">
                <p>
                  <strong>{paper.title}</strong> ({paper.year ?? "year unverified"})
                </p>
                <p>{paper.authors.join(", ") || "Authors unverified"}</p>
                <p>{paper.methodDetail}</p>
                <p>{citationNotes[row.id]}</p>
                {paper.doi ? (
                  <a href={`https://doi.org/${paper.doi}`} target="_blank" rel="noreferrer">
                    {paper.doi}
                  </a>
                ) : paper.url ? (
                  <a href={paper.url} target="_blank" rel="noreferrer">
                    {paper.url}
                  </a>
                ) : null}
              </div>
            );
          }}
        />
      </section>
    </div>
  );
}
