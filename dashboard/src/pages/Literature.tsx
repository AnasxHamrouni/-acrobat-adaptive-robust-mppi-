import { useState } from "react";
import { DataTable, ExpandableText, type Column } from "../components/table";
import { Badge, CommentBox, UncertaintyBadge, toneForStatus } from "../components/ui";
import { literature } from "../data";
import type { DashboardApi } from "../state";
import type { LiteratureRecord, ReferenceStatus } from "../types";

function authors(paper: LiteratureRecord): string {
  if (paper.authors.length === 0) return "VERIFY FROM PRIMARY RECORD";
  if (paper.authors.length > 3) return `${paper.authors[0]} et al.`;
  return paper.authors.join(", ");
}

function citationCsv(paper: LiteratureRecord): string {
  if (paper.citationCount == null) return paper.citationStatus;
  return `${paper.citationCount} (${paper.citationStatus}; ${paper.citationProvider ?? "provider not recorded"}; ${paper.retrievalDate ?? "date not recorded"})`;
}

function Citation({ paper }: { paper: LiteratureRecord }) {
  if (paper.citationCount == null) {
    return <Badge tone="amber">{paper.citationStatus}</Badge>;
  }
  return (
    <div>
      <strong>{paper.citationCount}</strong>
      <div className="fine">{paper.citationProvider}</div>
      <div className="fine">Retrieved {paper.retrievalDate}</div>
      <div className="fine">Snapshot, not a live count</div>
    </div>
  );
}

function RecordLink({ paper }: { paper: LiteratureRecord }) {
  return (
    <div className="link-stack">
      {paper.doi ? (
        <a href={`https://doi.org/${paper.doi}`} target="_blank" rel="noreferrer">
          {paper.doi}
        </a>
      ) : (
        <Badge tone="amber">{paper.doiStatus}</Badge>
      )}
      {paper.url ? (
        <a href={paper.url} target="_blank" rel="noreferrer">
          Open record
        </a>
      ) : paper.urlNote ? (
        <span className="fine">{paper.urlNote}</span>
      ) : null}
    </div>
  );
}

export function LiteraturePage({ api }: { api: DashboardApi }) {
  const [status, setStatus] = useState<"all" | ReferenceStatus>("all");
  const rows =
    status === "all" ? literature : literature.filter((paper) => paper.referenceStatus === status);

  const columns: Column<LiteratureRecord>[] = [
    {
      key: "id",
      header: "ID",
      sortValue: (row) => row.id,
      csv: (row) => row.id,
      render: (row) => row.id,
      className: "fit",
    },
    {
      key: "year",
      header: "Year",
      sortValue: (row) => row.year,
      csv: (row) => (row.month ? `${row.month}/${row.year}` : row.year == null ? "Unverified" : String(row.year)),
      render: (row) => {
        if (row.year == null) return <Badge tone="amber">Unverified</Badge>;
        if (row.month == null) return row.year;
        const names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
        return `${names[row.month - 1]} ${row.year}`;
      },
      className: "num",
    },
    {
      key: "authors",
      header: "Authors",
      sortValue: (row) => row.authors[0] ?? "",
      csv: (row) => (row.authors.length ? row.authors.join("; ") : "VERIFY FROM PRIMARY RECORD"),
      render: (row) => authors(row),
    },
    {
      key: "title",
      header: "Title",
      sortValue: (row) => row.title,
      csv: (row) => row.title,
      render: (row) => (
        <span>
          {row.referenceStatus.startsWith("Blocked") ? (
            <>
              <Badge tone="red">Do not cite</Badge>{" "}
            </>
          ) : null}
          {row.title}
        </span>
      ),
    },
    {
      key: "venue",
      header: "Venue",
      sortValue: (row) => row.venue,
      csv: (row) => row.venue,
      render: (row) => row.venue,
    },
    {
      key: "type",
      header: "Type",
      sortValue: (row) => row.publicationType,
      csv: (row) => row.publicationType,
      render: (row) => row.publicationType,
    },
    {
      key: "citations",
      header: "Citations",
      sortValue: (row) => row.citationCount,
      csv: citationCsv,
      render: (row) => <Citation paper={row} />,
    },
    {
      key: "evidence",
      header: "Evidence",
      sortValue: (row) => row.evidenceQuality,
      csv: (row) => row.evidenceQuality,
      render: (row) => <UncertaintyBadge label={row.evidenceQuality} />,
    },
    {
      key: "link",
      header: "DOI or URL",
      csv: (row) => row.doi ?? row.url ?? row.doiStatus,
      render: (row) => <RecordLink paper={row} />,
    },
    {
      key: "mainResult",
      header: "Main result",
      exportOnly: true,
      csv: (row) => row.mainResult,
    },
    {
      key: "method",
      header: "Method detail",
      exportOnly: true,
      csv: (row) => row.methodDetail,
    },
    {
      key: "hardware",
      header: "Hardware or model",
      exportOnly: true,
      csv: (row) => row.hardwareOrModel,
    },
    {
      key: "invalidates",
      header: "Novelty claim invalidated",
      exportOnly: true,
      csv: (row) => row.invalidates.join("; "),
    },
    {
      key: "leavesOpen",
      header: "Question left open",
      exportOnly: true,
      csv: (row) => row.leavesOpen.join("; "),
    },
    {
      key: "evidenceNote",
      header: "Evidence note",
      exportOnly: true,
      csv: (row) => row.evidenceNote,
    },
    {
      key: "notes",
      header: "Notes",
      exportOnly: true,
      csv: (row) => row.notes,
    },
    {
      key: "reference",
      header: "Reference status",
      exportOnly: true,
      csv: (row) => row.referenceStatus,
    },
  ];

  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Literature database</p>
        <h1>What each paper removes, and what it leaves standing.</h1>
        <p className="callout amber">
          Citation counts are time-dependent snapshots and must be rechecked before
          submission. An unverified count is marked VERIFY LIVE. It is never shown as zero.
        </p>
      </div>
      <DataTable
        rows={rows}
        columns={columns}
        rowKey={(row) => row.id}
        initialSort={{ key: "year", direction: "desc" }}
        searchPlaceholder="Search authors, titles, venues, and claims"
        filename="acrobot-literature.csv"
        searchText={(row) =>
          [
            row.id,
            row.title,
            row.venue,
            row.publicationType,
            row.authors.join(" "),
            row.mainResult,
            row.methodDetail,
            row.hardwareOrModel,
            row.invalidates.join(" "),
            row.leavesOpen.join(" "),
            row.notes,
            row.referenceStatus,
          ].join(" ")
        }
        toolbar={
          <label className="inline-filter">
            Reference status
            <select
              value={status}
              onChange={(event) => setStatus(event.target.value as "all" | ReferenceStatus)}
            >
              <option value="all">All records</option>
              <option value="Provisional bibliographic record">Provisional</option>
              <option value="Incomplete — verify before citing">Incomplete</option>
              <option value="Blocked — do not cite until the primary record is checked">
                Blocked
              </option>
            </select>
          </label>
        }
        expanded={(paper) => (
          <div className="record">
            <div className="badge-row">
              <Badge tone={toneForStatus(paper.referenceStatus)}>{paper.referenceStatus}</Badge>
              <UncertaintyBadge label={paper.evidenceQuality} />
            </div>
            {paper.referenceStatus.startsWith("Blocked") ? (
              <p className="callout red">
                Do not cite this row. Authors, identifier, and publication status are not
                verified from a primary record.
              </p>
            ) : null}
            <dl className="kv">
              <dt>Authors</dt>
              <dd>
                {paper.authors.length ? paper.authors.join("; ") : "None stored."} {paper.authorNote}
              </dd>
              <dt>Year</dt>
              <dd>
                {paper.year ?? "Unverified"}
                {paper.yearNote ? `. ${paper.yearNote}` : ""}
              </dd>
              <dt>Main result</dt>
              <dd>
                <ExpandableText text={paper.mainResult} />
              </dd>
              <dt>Method detail relevant to this thesis</dt>
              <dd>
                <ExpandableText text={paper.methodDetail} />
              </dd>
              <dt>Hardware or model</dt>
              <dd>{paper.hardwareOrModel}</dd>
              <dt>Novelty claim it invalidates</dt>
              <dd>
                <ul className="clean-list">
                  {paper.invalidates.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </dd>
              <dt>Question it leaves open</dt>
              <dd>
                <ul className="clean-list">
                  {paper.leavesOpen.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </dd>
              <dt>Venue quartile or metric</dt>
              <dd>
                {paper.venueQuartile
                  ? `${paper.venueQuartile}. ${paper.venueMetric}. Metric year: ${paper.metricYear}.`
                  : "Not in the supplied 2025 IEEE title-list extract. No quartile is invented here."}
              </dd>
              <dt>Citation verification</dt>
              <dd>
                {paper.citationStatus}
                {paper.citationProvider ? ` · ${paper.citationProvider}` : ""}
                {paper.retrievalDate ? ` · ${paper.retrievalDate}` : ""}
              </dd>
              <dt>Evidence note</dt>
              <dd>{paper.evidenceNote}</dd>
              <dt>Notes</dt>
              <dd>{paper.notes}</dd>
              <dt>Topics this record constrains</dt>
              <dd>{paper.constrainsTopicIds.join(", ")}</dd>
            </dl>
            <CommentBox
              label="Working note for this paper, stored in this browser"
              value={api.state.comments[`paper:${paper.id}`] ?? ""}
              onChange={(value) => api.setComment(`paper:${paper.id}`, value)}
            />
          </div>
        )}
      />
    </div>
  );
}
