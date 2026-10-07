import { DataTable, type Column } from "../components/table";
import { Badge, Section, toneForStatus } from "../components/ui";
import { claimAudit, proposal } from "../data/project";
import type { ClaimElement } from "../types";

const columns: Column<ClaimElement>[] = [
  {
    key: "element",
    header: "Claim element",
    sortValue: (row) => row.element,
    csv: (row) => row.element,
    render: (row) => row.element,
  },
  {
    key: "status",
    header: "Status",
    sortValue: (row) => row.status,
    csv: (row) => row.status,
    render: (row) => <Badge tone={toneForStatus(row.status)}>{row.status}</Badge>,
  },
  {
    key: "reason",
    header: "Why it is not the contribution",
    sortValue: (row) => row.reason,
    csv: (row) => row.reason,
    render: (row) => row.reason,
  },
  {
    key: "remaining",
    header: "What can still be claimed",
    sortValue: (row) => row.remaining,
    csv: (row) => row.remaining,
    render: (row) => row.remaining,
  },
];

export function ProposalPage() {
  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Current proposal audit</p>
        <h1>The original claim is larger than the open question.</h1>
        <p>
          A saturated element can stay in the controller. It cannot be the sentence
          that the thesis defends. Status labels below are judgments about prior art,
          not experimental outcomes.
        </p>
      </div>

      <Section title="Original claim">
        <p className="lead">{proposal.originalClaim}</p>
        <p>{proposal.assessment}</p>
      </Section>

      <div className="split">
        <Section title="Strongest revised claim" kicker="Keep adaptation only if the gates pass">
          <p>{proposal.strongestRevisedClaim}</p>
        </Section>
        <Section title="Stronger pivot" kicker="Defensible if adaptation is not identifiable">
          <p>{proposal.strongerPivotClaim}</p>
        </Section>
      </div>

      <div className="callout red">
        <h2>Assumption that breaks the original claim</h2>
        <p>{proposal.assumptionThatBreaksOriginal}</p>
      </div>

      <Section title="Element-by-element audit">
        <DataTable
          rows={claimAudit}
          columns={columns}
          rowKey={(row) => row.element}
          searchText={(row) => `${row.element} ${row.status} ${row.reason} ${row.remaining}`}
          searchPlaceholder="Search claim elements"
          filename="proposal-claim-audit.csv"
        />
      </Section>

      <section className="panel danger-panel">
        <div className="panel-head">
          <h2>Claims you must not make.</h2>
        </div>
        <ul className="clean-list">
          {proposal.claimsNotToMake.map((claim) => (
            <li key={claim}>{claim}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
