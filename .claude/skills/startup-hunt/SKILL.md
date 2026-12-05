---
name: startup-hunt
description: Finds remote work for Anas at startups, remote-first companies and expert networks that hire from Tunisia, beyond the big job boards. Runs a script over startup job boards (Ashby, Greenhouse, Lever, Workable), Y Combinator hiring companies, Hacker News "Who is hiring", Himalayas, Remotive, Jobicy and web3.career, classifies each role by where it can be worked from, and builds a short outreach list of startups to pitch a remote contract to. Use when asked to search startups, remote-first or worldwide jobs, crypto-paying jobs, or "smarter" job-search moves. Works together with the job-scan skill (its profile and Rule 1 still apply).
---

# Startup hunt: reach employers who can hire someone in Tunisia

## What the data says (Dec 2026 run, keep in mind)

- 96 startup job boards, about 2,500 open jobs: almost no robotics role was open to someone outside the US/EU. Startups *post* on-site or "Remote (US)" roles because of payroll and visas.
- Roles open worldwide sit in three places: (1) expert/contract networks (micro1 and similar; they list Tunisia among eligible countries), (2) remote-first companies that hire across EMEA/Africa (Canonical: "Home based - EMEA/Worldwide"), (3) small startups that agree to a **contractor** when someone pitches a concrete, scoped piece of work.
- So: apply to (1) and (2) directly, and use posted startup roles mainly as *signals* for (3).

## Step 1: run the hunter

```bash
python3 .claude/skills/startup-hunt/scripts/startup_hunt.py OUT_DIR            # everything (~2 min)
python3 .claude/skills/startup-hunt/scripts/startup_hunt.py OUT_DIR --boards-only   # only Remotive/Jobicy/web3/HN/Himalayas
```

- Writes `OUT_DIR/hunt.md` (ranked) and `OUT_DIR/hunt.json`; `all_jobs.json` holds every job found on company boards, including on-site ones (useful for Step 3).
- Edit `scripts/companies.txt` to add startups (name | slug guesses | group). Unknown slugs are skipped.
- Location verdicts: `world` (worldwide/EMEA/Africa/Tunisia), `eu` (Europe-anchored: ask whether a contractor or employer-of-record contract is possible), `check` (remote, country not stated), `no` (dropped).
- Reachable from the cloud environment: Ashby/Greenhouse/Lever/Workable APIs, raw.githubusercontent.com (YC data), HN, Himalayas, Remotive, Jobicy, web3.career, micro1, Tanitjobs, Welcome to the Jungle. Not reachable or bot-walled: Wellfound, YC Work at a Startup, LinkedIn, cryptojobslist, startup.jobs, VC job boards. Tell Anas to check those himself; never work around a block or a bot wall.

## Step 2: verify before recommending (job-scan Rule 1 applies)

Open the original posting, not an aggregator copy (Himalayas copies of micro1 posts dropped the "NVIDIA RTX GPU" requirement). Check:
- country list (micro1 pages carry `applicantLocationRequirements`; Tunisia must be in it), "authorized to work in", time-zone hours;
- hardware or software requirements (RTX GPU, licences);
- degree and years. A role that requires a completed degree is listed only for a start after Aug 2027, and says so.

## Step 3: build the outreach list (Track C)

Pick at most 5 startups per scan where the evidence says they need Anas's exact skills:
- they have an open role or public project in simulation (MuJoCo/Isaac/Genesis), sim-ready assets from CAD, system identification, robot CAD, or embedded Python on Linux hardware;
- small team (under about 100) or an open-source project;
- an official channel exists: "General / Speculative / Open application" on their board, a public jobs or contact email, or their GitHub.

Pitch a **scoped, paid remote piece of work** (one to two weeks), not a job: for example "I turn your CAD into a calibrated MuJoCo model and a sim-vs-real report". Attach the Acrobot case-study PDF. Template (keep under 120 words, adapt every time):

> Subject: Remote contract: calibrated MuJoCo model of your [robot] from CAD
>
> Hi [team], I saw you are hiring for [role] and building [thing]. I build simulation models that match the real robot: on my last research platform (belt-driven two-link robot) I found the CAD masses were 21-41% low, identified a 55 ms actuation delay, and wrote the model the controller now runs on. I could take one scoped piece off your list as a paid remote contract, e.g. [concrete deliverable] in [N] days. Two-page case study attached. I am in Tunisia (UTC+1), work in English and French, and can invoice through Upwork or Deel.
> Anas Hamrouni - [portfolio link]

Rules: official channels only (never scrape or guess personal emails), at most about 5 tailored pitches per week, and never send anything without Anas's approval in the same conversation.

## Smart moves to mention when relevant

- **Productised offer** on Upwork/Contra: "CAD to calibrated MuJoCo/URDF model" with fixed tiers. Clients search for deliverables, not degrees.
- **Open source as a door**: a merged PR to Genesis-World, LeRobot (Hugging Face) or MuJoCo Menagerie (a new or improved robot model) is seen by exactly the teams that hire for simulation.
- **GPU requirement**: several $60-100/h simulation contracts require an RTX workstation. A rented cloud RTX machine, paid only while working, may satisfy this; Anas must say honestly that it is a cloud machine if asked.
- **Getting paid in Tunisia**: crypto acquisition or payment needs prior authorisation from the Banque Centrale de Tunisie, so do not steer him to crypto-paid work. Prefer Upwork, Deel or Payoneer into a foreign-currency account (the 2026 finance law eased resident foreign-currency accounts). Tell him to confirm the details with his bank.

## Present the results

Same format as job-scan Rule 3, with three tracks: A (profile match, apply), B (first-job builders), C (outreach targets: company, evidence line, suggested pitch deliverable, channel link). Then rejected roles with one-line reasons and the list of sources that were blocked.
