import { DataTable, type Column } from "../components/table";
import { Badge, CommentBox, Section, UncertaintyBadge } from "../components/ui";
import { literature, openSearches, literatureSearch } from "../data";
import { venueMetricSource, venueMetrics } from "../data/project";
import type { DashboardApi } from "../state";
import type { LiteratureRecord, OpenSearch, SearchProgress, VenueMetric } from "../types";

const SEARCH_PROGRESS: SearchProgress[] = ["Not checked", "Checked — still open", "Resolved"];

export function EvidencePage({ api }: { api: DashboardApi }) {
  const verifyRows = literature.filter(
    (paper) =>
      paper.citationCount == null ||
      paper.doi == null ||
      paper.authors.length === 0 ||
      paper.referenceStatus !== "Provisional bibliographic record",
  );

  const columns: Column<LiteratureRecord>[] = [
    {
      key: "id",
      header: "ID",
      sortValue: (row) => row.id,
      csv: (row) => row.id,
      render: (row) => row.id,
    },
    {
      key: "title",
      header: "Title",
      sortValue: (row) => row.title,
      csv: (row) => row.title,
      render: (row) => row.title,
    },
    {
      key: "reference",
      header: "Reference status",
      sortValue: (row) => row.referenceStatus,
      csv: (row) => row.referenceStatus,
      render: (row) => <Badge tone={row.referenceStatus.startsWith("Blocked") ? "red" : "amber"}>{row.referenceStatus}</Badge>,
    },
    {
      key: "citation",
      header: "Citation status",
      sortValue: (row) => row.citationStatus,
      csv: (row) => (row.citationCount == null ? row.citationStatus : `${row.citationCount} snapshot`),
      render: (row) =>
        row.citationCount == null ? (
          <Badge tone="amber">{row.citationStatus}</Badge>
        ) : (
          <span>{row.citationCount} snapshot</span>
        ),
    },
    {
      key: "doi",
      header: "DOI status",
      sortValue: (row) => row.doiStatus,
      csv: (row) => row.doi ?? row.doiStatus,
      render: (row) => (row.doi ? row.doi : <Badge tone="amber">{row.doiStatus}</Badge>),
    },
    {
      key: "evidence",
      header: "Evidence quality",
      sortValue: (row) => row.evidenceQuality,
      csv: (row) => row.evidenceQuality,
      render: (row) => <UncertaintyBadge label={row.evidenceQuality} />,
    },
  ];

  const venueColumns: Column<VenueMetric>[] = [
    {
      key: "venue",
      header: "Venue",
      sortValue: (row) => row.venue,
      csv: (row) => row.venue,
      render: (row) => row.venue,
    },
    {
      key: "jif",
      header: "JIF",
      sortValue: (row) => row.jif,
      csv: (row) => String(row.jif),
      render: (row) => row.jif.toFixed(1),
      className: "num",
    },
    {
      key: "five",
      header: "Five-year JIF",
      sortValue: (row) => row.fiveYearJif,
      csv: (row) => (row.fiveYearJif == null ? "Not in extract" : String(row.fiveYearJif)),
      render: (row) => (row.fiveYearJif == null ? "Not in extract" : row.fiveYearJif.toFixed(1)),
      className: "num",
    },
    {
      key: "quartile",
      header: "Quartile",
      sortValue: (row) => row.quartile,
      csv: (row) => row.quartile,
      render: (row) => row.quartile,
    },
    {
      key: "citescore",
      header: "CiteScore",
      sortValue: (row) => row.citeScore,
      csv: (row) => String(row.citeScore),
      render: (row) => row.citeScore.toFixed(1),
      className: "num",
    },
  ];

  const searchColumns: Column<OpenSearch>[] = [
    {
      key: "id",
      header: "ID",
      sortValue: (row) => row.id,
      csv: (row) => row.id,
      render: (row) => row.id,
    },
    {
      key: "question",
      header: "Open question",
      sortValue: (row) => row.question,
      csv: (row) => row.question,
      render: (row) => row.question,
    },
    {
      key: "blocks",
      header: "What it blocks",
      sortValue: (row) => row.blocks,
      csv: (row) => row.blocks,
      render: (row) => row.blocks,
    },
    {
      key: "query",
      header: "Where to look",
      sortValue: (row) => row.suggestedQuery,
      csv: (row) => row.suggestedQuery,
      render: (row) => row.suggestedQuery,
    },
    {
      key: "status",
      header: "Check",
      csv: (row) => api.state.searchStatus[row.id] ?? "Not checked",
      render: (row) => (
        <select
          value={api.state.searchStatus[row.id] ?? "Not checked"}
          onChange={(event) => api.setSearchStatus(row.id, event.target.value as SearchProgress)}
        >
          {SEARCH_PROGRESS.map((status) => (
            <option key={status} value={status}>
              {status}
            </option>
          ))}
        </select>
      ),
    },
  ];

  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Evidence quality and open searches</p>
        <h1>Nothing unverified is shown as confirmed.</h1>
        <p className="callout amber">
          Citation counts are time-dependent snapshots and must be rechecked before
          submission. This page does not query Crossref, IEEE, or Google Scholar.
        </p>
      </div>

      <div className="callout amber">
        <h2>Search on 30 September 2026</h2>
        <p>{literatureSearch.method}</p>
        <p>Added: {literatureSearch.added.join("; ")}.</p>
        <p>Updated: {literatureSearch.updated.join("; ")}.</p>
        <p>
          L15 is no longer a blocked placeholder. It is arXiv:2601.02948. L16, VIMPPI, is the
          closest sampling controller: MPPI on an Acrobot, with a variational integrator and a
          0.02 s rollout step. Citation counts for the new rows are still VERIFY LIVE.
        </p>
      </div>

      <Section title="Records that still need a live check">
        <DataTable
          rows={verifyRows}
          columns={columns}
          rowKey={(row) => row.id}
          searchText={(row) => `${row.id} ${row.title} ${row.referenceStatus} ${row.citationStatus} ${row.doiStatus}`}
          searchPlaceholder="Search records that need verification"
          filename="literature-verification-queue.csv"
        />
      </Section>

      <Section
        title="Venue metrics in the supplied extract"
        kicker={`${venueMetricSource.source} · metric year ${venueMetricSource.metricYear} · retrieved ${venueMetricSource.retrievalDate}`}
      >
        <p>{venueMetricSource.note}</p>
        <DataTable
          rows={venueMetrics}
          columns={venueColumns}
          rowKey={(row) => row.venue}
          searchText={(row) => row.venue}
          searchPlaceholder="Search venues"
          filename="ieee-venue-metrics-2025.csv"
        />
      </Section>

      <Section title="Searches that have not been run in this dashboard">
        <p>
          Each row is an unconfirmed question. Marking one resolved stores your judgment
          locally. It does not import a search result.
        </p>
        <DataTable
          rows={openSearches}
          columns={searchColumns}
          rowKey={(row) => row.id}
          searchText={(row) => `${row.id} ${row.question} ${row.why} ${row.suggestedQuery} ${row.blocks}`}
          searchPlaceholder="Search open questions"
          filename="open-literature-searches.csv"
          expanded={(row) => (
            <div className="record">
              <p>{row.why}</p>
              <CommentBox
                label="What you found, stored in this browser"
                value={api.state.comments[`search:${row.id}`] ?? ""}
                onChange={(value) => api.setComment(`search:${row.id}`, value)}
              />
            </div>
          )}
        />
      </Section>
    </div>
  );
}
