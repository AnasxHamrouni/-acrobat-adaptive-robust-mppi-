---
description: Evidence protocol for literature review and research-proposal claims about adaptive robust MPPI
paths:
  - "docs/adaptive-robust-mppi-review/**"
  - "docs/research-proposal.md"
  - "docs/research-proposal.tex"
  - "thesis/chapters/chapter2.tex"
---

# Literature review evidence

When searching, screening, or writing claims about papers, use Paper Search MCP, the lit-review snowball server, and Zotero MCP. Do not treat web snippets or abstracts as sufficient for a controller claim.

1. Search OpenAlex, Semantic Scholar, arXiv, and dblp. Bound the query by year. Deduplicate on DOI.
2. Snowball with `run_snowball_pipeline`: one reference round and at most two citation rounds from seed DOIs. Screen the ranked list. Include a paper only if it is sampled MPC, states an uncertainty or adaptation mechanism, and reports a baseline.
3. Read the open-access PDF, the PDF in `docs/literature-pdfs/`, or the PDF already in Zotero, before writing a method claim. For paywalled IEEE papers, use the Zotero copy downloaded through university access. Extract text with `pdftotext -layout <file> -`.
4. If a paper passes the inclusion screen and the PDF cannot be downloaded, keep it. Do not drop it. Add a "needs PDF" row with title, year, DOI, and why it matters, and ask the user to fetch it. Leave method claims out until the PDF is in Zotero.
5. Write the snowball result into `docs/adaptive-robust-mppi-review/` as a markdown table. The lit-review server returns that list only in the chat.
6. Add one evidence row before any prose conclusion: method, plant, uncertainty model, adaptation law, baseline, metric, platform (simulation or hardware), and the limitation the authors state.
7. Check Scite tallies before treating a highly cited paper as established.
8. Attach every non-obvious sentence to a paper and a section. If the PDF was not read, say so and leave the claim out.

Example row:

`| RA-MPPI | quadrotor | additive disturbance | none | MPPI | tracking RMSE | simulation only | no actuator limits |`
