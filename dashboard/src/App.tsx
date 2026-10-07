import { useState } from "react";
import { topics } from "./data";
import { ComparisonPage } from "./pages/Comparison";
import { EvidencePage } from "./pages/Evidence";
import { ExecutivePage } from "./pages/Executive";
import { ExperimentsPage } from "./pages/Experiments";
import { HardwarePage } from "./pages/Hardware";
import { LiteraturePage } from "./pages/Literature";
import { MemoPage } from "./pages/Memo";
import { ProposalPage } from "./pages/Proposal";
import { TopicsPage } from "./pages/Topics";
import { usePersistedState } from "./state";

const PAGES = [
  ["executive", "Executive"],
  ["comparison", "Comparison"],
  ["proposal", "Proposal audit"],
  ["topics", "Topics"],
  ["literature", "Literature"],
  ["experiments", "Experiments"],
  ["hardware", "Hardware"],
  ["evidence", "Evidence"],
  ["memo", "Decision memo"],
] as const;

type PageId = (typeof PAGES)[number][0];

export function App() {
  const api = usePersistedState();
  const [page, setPage] = useState<PageId>("executive");

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-row">
          <div>
            <p className="eyebrow">Bachelor thesis · September 2026</p>
            <p className="brand">Belt-driven Acrobot research-topic decision dashboard</p>
          </div>
          <label className="subject">
            Memo subject
            <select
              value={api.state.selectedTopicId}
              onChange={(event) => api.setSelectedTopicId(event.target.value)}
            >
              {topics.map((topic) => (
                <option key={topic.id} value={topic.id}>
                  {topic.id}. {topic.title}
                </option>
              ))}
            </select>
          </label>
        </div>
        <nav className="tabs" aria-label="Dashboard pages">
          {PAGES.map(([id, label]) => (
            <button
              key={id}
              type="button"
              className={page === id ? "tab is-active" : "tab"}
              aria-current={page === id ? "page" : undefined}
              onClick={() => setPage(id)}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>
      <main>
        {page === "executive" ? (
          <ExecutivePage api={api} onOpenMemo={() => setPage("memo")} />
        ) : null}
        {page === "comparison" ? <ComparisonPage /> : null}
        {page === "proposal" ? <ProposalPage /> : null}
        {page === "topics" ? <TopicsPage api={api} onOpenMemo={() => setPage("memo")} /> : null}
        {page === "literature" ? <LiteraturePage api={api} /> : null}
        {page === "experiments" ? <ExperimentsPage api={api} /> : null}
        {page === "hardware" ? <HardwarePage /> : null}
        {page === "evidence" ? <EvidencePage api={api} /> : null}
        {page === "memo" ? <MemoPage api={api} /> : null}
      </main>
      <footer className="footer">
        <p>
          Citation counts are time-dependent snapshots and must be rechecked before
          submission. Scores and weights are a decision aid stored in this browser, not a
          measurement of novelty.
        </p>
        <button
          type="button"
          className="button secondary"
          onClick={() => {
            if (
              window.confirm(
                "Clear edited scores, weights, notes, and progress stored in this browser?",
              )
            ) {
              api.resetAll();
            }
          }}
        >
          Reset local edits
        </button>
      </footer>
    </div>
  );
}
