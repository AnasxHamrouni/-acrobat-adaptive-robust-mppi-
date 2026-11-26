# Remote-first / remote-friendly robotics, simulation and physical-AI roles workable from Tunisia (as of 2026-11-20)

> Method note (read first). In this session the network allowlist blocked direct fetches of the ATS boards and forums (api.ashbyhq.com, jobs.ashbyhq.com via API, boards-api.greenhouse.io, apply.workable.com, discourse.openrobotics.org, and shell curl to all of them returned "host not allowed"). Every finding below comes from web-search result snippets and summaries, mostly via aggregators (builtin, startup.jobs, jobgether, remowork, dreamworkhq, hnhiring). None of the postings could be opened and checked line by line. Treat every "open" status, date and pay figure as **unverified until the applicant opens the original link**. To verify them directly, the session's network settings would need these hosts allowed: api.ashbyhq.com, boards-api.greenhouse.io, apply.workable.com, discourse.openrobotics.org, news.ycombinator.com, hnhiring.com.
>
> Candidate: Tunisian contractor (no EU work authorisation), B.Sc. student graduating Jun 2027, strengths in MuJoCo modelling, MPPI/robust control, actuator characterisation, Jetson/TensorRT, CAD (SolidWorks/NX), some Next.js.

## Which robotics/sim companies hire remotely across EMEA or worldwide, and what concrete roles are open now?

### Takeaway
Few robotics companies offer genuinely open-to-Africa remote roles at junior level. The most realistic options right now are (1) hourly simulation contracts on Alignerr (MuJoCo/Isaac/Gazebo, "Remote (Global)" on some listings), (2) worldwide-remote ROS contract posts on ROS Discourse (e.g., Shyld AI, low pay), (3) Hugging Face (LeRobot) "EMEA Remote" roles and its Summer-2027 internship cycle, which opens late Nov to Dec 2026, and (4) a Genesis AI "Paris; London; Remote" simulation role as a stretch. Most "remote" postings at Foxglove, Wandelbots, Ekumen, PickNik and Locus are restricted to the US, a single EU country or "based in the EU", so they effectively exclude a Tunisia-based contractor.

### Cited Findings

**Ranked candidate list (fit for this profile; all status unverified, see method note)**

1. **Alignerr, "Robotics Simulation Engineer" / "Robotics ML Expert, MuJoCo Simulation" (hourly contract)**
   - The role asks for hands-on MuJoCo, Isaac Sim or Gazebo, Python or C++, and some ROS 2 familiarity. It is described as fully remote, flexible contract work; one listing is tagged Munich — [Alignerr job page](https://www.alignerr.com/jobs/13b3a925-19f7-43a6-a0f7-fafa74ac2855); [Alignerr job page 2](https://www.alignerr.com/jobs/c65b989d-195c-4d95-b41e-51ed13448ea2)
   - Structure: "Hourly Contract, Location: Remote, Commitment: 10–40 hours/week". Some listings are city-tagged (Toronto, Zurich, Tokyo, Seoul, Munich, London, Sydney, Bangalore); others say "Remote (Global)". No explicit list of payable countries was found — [remowork.life listing](https://remowork.life/jobs/6a1786c3846849997e8cee38/robotics-simulation-engineer); [remowork.life MuJoCo listing](https://remowork.life/jobs/6a559842ad9313340d88e5f2/robotics-ml-expert-mujoco-simulation)
   - Pay figures conflict across aggregators: $10–40/hr (Robotics Simulation Engineer), $100–150/hr (Robotics ML Expert, MuJoCo Simulation), $125/hr (another aggregator), and $180–200/hr (one search summary for the Munich listing) — [aitrainer.work MuJoCo sim envs](https://aitrainer.work/jobs/alignerr/robotics-ml-expert-mujoco-simulation-environments); [aitrainer.work MuJoCo RL](https://aitrainer.work/jobs/alignerr/robotics-ml-expert-mujoco-rl-training); [serendipath](https://www.serendipath.com/jobs/robotics-simulation-engineer-at-alignerr-0806)
   - A third-party page says applicants must pass a timed domain test before becoming eligible for paid projects — [aitrainer.work](https://aitrainer.work/jobs/alignerr/robotics-ml-expert-mujoco-rl-training)
   - Fit: **strong on skills** (MuJoCo modelling and sim-to-real are the thesis core). Level: contractor/expert, but these AI-training contracts often take students. Posting date not shown.

2. **Shyld AI, "Senior ROS2 & Python Developer" (ROS Discourse)**
   - Posted 9 Nov 2026; contract, 30+ hours/week, maximum budget $30/hr; "Location: Worldwide" — [ROS Discourse post](https://discourse.openrobotics.org/t/senior-ros2-python-developer-shyld-ai-up-to-30-hr/59662)
   - Fit: **eligibility is explicitly worldwide**, the best-confirmed Tunisia-eligible listing found. It is titled "Senior" and centred on ROS 2/Python rather than sim/control, and the rate is low. A stretch on level; worth applying if the candidate has ROS 2 experience (the Unitree A1 project may count).

3. **Hugging Face (LeRobot / Pollen Robotics), "EMEA Remote" roles and internships**
   - startup.jobs lists Hugging Face roles tagged "EMEA Remote", including an open-source ML engineer role (France, May 2026 date) and "Senior Open-Source Python Engineer, ML Developer Tools - EMEA Remote". These are full-time, not internships, and the page's dates are inconsistent — [startup.jobs Hugging Face](https://startup.jobs/company/hugging-face)
   - A third-party guide says HF runs 15+ internship tracks including embodied robotics, says most support full remote (US Remote or EMEA Remote), and expects Summer 2027 applications from late Nov to Dec 2026 on a rolling, team-by-team basis. This is a secondary source with projected dates — [extern.com guide](https://www.extern.com/post/hugging-face-internship-guide)
   - LeRobot v0.7.0 released 5 Nov 2026 (world action models, remote inference) — [growbotics news](https://robotics.growbotics.ai/news/lerobot-v0-7-0-world-action-models-remote-inference)
   - Search summary said Wikipedia reports HF agreed to an Nvidia acquisition in Aug 2026. **Unverified and possibly erroneous; do not rely on it** — [Wikipedia](https://en.wikipedia.org/wiki/Hugging_Face)
   - Fit: **strong for an internship** (LeRobot, Jetson deployment, gesture control on a quadruped). "EMEA Remote" geographically includes Tunisia, but HF's employment/contract arrangement for non-EU countries was not confirmed.

4. **Genesis AI (Genesis-World simulator), simulation roles (stretch)**
   - Official Ashby board shows a role tagged "Engineering & Research • Paris; London; Remote • Full time • Hybrid"; the "Genesis-World: Core Simulation Engine Engineer" is among the postings — [Genesis Ashby board](https://jobs.ashbyhq.com/genesis)
   - "Genesis-World: Core Physics Engineer" (Paris) asks for a strong background in physics-based simulation (RBD, FEM, MPM, SPH, IPC, XPBD, VBD, ABD); third-party pay €85K–115K — [dreamworkhq](https://www.dreamworkhq.com/job/f25beb7a-57a3-4839-9729-8a4f87ac2e52)
   - Core Simulation Engine Engineer (Paris) third-party pay €75K–95K — [dreamworkhq](https://www.dreamworkhq.com/job/6d84ecdb-7d38-44de-b3d3-87f0177bd7fa)
   - "Physical Data Agent Scientist/Engineer (Bay Area / Paris / Remote)" focuses on simulation tooling and APIs — [Northzone board](https://opportunities.northzone.com/companies/genesis-2-7f5c00d0-9dbc-4e9d-bf59-c9e223b00737/jobs/53643763-physical-data-agent-scientist-engineer-bay-area-paris-remote)
   - Aggregators count about 67–70 open roles — [hitmarker](https://hitmarker.net/companies/genesis-ai)
   - Fit: **topic fit is excellent** (physics simulation, robot modelling) but these are full-time and probably mid/senior. Whether "Remote" covers non-EU contractors is unknown. Stretch only. Good target for an OSS contribution to Genesis first.

5. **Blackcoffee Robotics, "Robotics Engineering Intern" (remote)**
   - Interns work with simulation environments such as Isaac Sim, MuJoCo or Gazebo; listing states no eligible countries — [Blackcoffee Robotics](https://www.blackcoffeerobotics.com/jobs/robotics-engineering-intern)
   - Fit: **good level and topic match**; eligibility and current status must be checked. (Blackcoffee is an India-based ROS consultancy, which makes remote interns from other countries plausible but unconfirmed.)

6. **AREO (HN "Who is hiring", 3 Nov 2026)**
   - Remote in the EU or on-site in Bremen; the Robotics Engineer role is tied to the Bremen lab and wants 2+ years with humanoids, VLAs or teleoperation; the Engineering Manager role is remote within Europe — [HN Nov 2026 thread](https://news.ycombinator.com/item?id=50338728)
   - Fit: **weak**: "remote in EU" plus 2+ yrs; likely excludes Tunisia.

7. **Underwater robotics "Computer Vision Engineer – Remote friendly" (ROS Discourse, 28 Sep 2026)**
   - Full-time in Stavanger, Norway, or full- or part-time contracting, remote or on-site — [ROS Discourse post](https://discourse.openrobotics.org/t/computer-vision-engineer-underwater-robotics-remote-friendly/58481)
   - Fit: **moderate** (CV/TensorRT experience); contracting option makes Tunisia possible. Nearly two months old; may be stale.

8. **BuildShare, "Head of Robotics (Co-Founder & Partner)", Remote (worldwide), posted 26 Oct 2026** — per a search summary of ROS Discourse jobs — [ROS Discourse Jobs](https://discourse.openrobotics.org/c/jobs/15)
   - Fit: co-founder role, not junior; likely equity-heavy. Listed only for completeness.

9. **WeRobotics paid remote internship 2027 (non-engineering)**
   - Paid six-month remote internship open to candidates based in Africa, Latin America, the Caribbean and Asia-Pacific; Flying Labs coordination and MEL role; starts Jan 2027; deadline 22 Nov 2026 (two days after this note) — [applynow.co.zw](https://applynow.co.zw/2026/11/03/werobotics-paid-remote-internship-2027/)
   - Fit: **eligibility explicitly includes Africa** but it is not an engineering role. Low technical fit.

**Companies checked with no Tunisia-eligible junior role found (or restricted)**
- **Foxglove**: remote-friendly; most positions fully remote with a home-office stipend, but some roles carry location or work-authorisation requirements. The Solutions Engineer role hires within ±4 hours of US time zones. Senior Data Engineer is remote only for highly experienced candidates. Visible roles were forward-deployed (London, Zürich), a Germany-based remote solutions engineer, and a remote Americas general application. One aggregator lists a "Robotics Engineer, Developer Relations" role. All senior — [builtin Foxglove](https://builtin.com/company/foxglove/jobs); [builtin Solutions Engineer](https://builtin.com/job/solutions-engineer-robotics/7246027); [builtin DevRel](https://builtin.com/job/robotics-engineer-developer-relations/7660418); [remoterocketship](https://www.remoterocketship.com/company/foxglove)
- **Ekumen** (Argentina-based ROS consultancy, entities in the US and Germany, team across LatAm and Europe): "Semi Senior Robotics Engineer" (Sep 2026) is telecommute but restricted to Spain applicants; another Semi Senior role requires being "based in the European Union" with 2+ years of ROS/ROS 2; Munich AGV role (Nov 2026, €51K–80K) is on-site — [Ekumen Ashby](https://jobs.ashbyhq.com/ekumenlabs/87eab685-9b5c-4961-a46f-af4629788662); [jobgether Ekumen](https://jobgether.com/offer/699dc491da7696de2f5d1fb6-semi-senior-robotics-engineer). **Flag: explicitly EU/Spain only.**
- **Wandelbots**: about 11 openings, including Senior Software Engineer (Robotics Motion Control) in Germany; some remote, some on-site or hybrid, all Germany — [startup.jobs Wandelbots](https://startup.jobs/company/wandelbots-gmbh). **Flag: Germany-bound.**
- **PickNik**: openings found are US-based, e.g., a hybrid Boulder CO Robotics Engineer requiring residence in the Boulder/Denver area — [jobright PickNik](https://jobright.ai/jobs/info/6906c22e63502c0aded82e87). **Flag: US only.** (A snippet suggested PickNik is now a Qualcomm company; unverified.)
- **Locus Robotics**: "Senior Robotics Software Engineer, Simulation" was open to US, Canada or EMEA but is **no longer accepting applications** — [g2vp board](https://jobs.g2vp.com/companies/locus-robotics/jobs/54351010-senior-robotics-software-engineer-simulation). Signal only.
- **Acceleration Robotics** remote robotics internship (Gazebo/Isaac Sim simulation) is available only from the UK, Netherlands and Germany — [jobgether](https://jobgether.com/offer/67ecb0c23b1cb2ad171ca01c-robotics-internship). **Flag: excludes Tunisia.**
- **Senior Robotics Architect (ROS 2), Remote (US), 6 Jul 2026** — [ROS Discourse](https://discourse.openrobotics.org/t/senior-robotics-architect-ros-2-remote-us-15-travel/56234). **Flag: US only.**
- **Penn State Physical AI faculty**: "Remote appointments are not permitted" — [ROS Discourse](https://discourse.openrobotics.org/t/tenure-line-faculty-positions-in-physical-ai-penn-state-college-of-ist-in-university-park-pa/58673). Not relevant.
- **Senior Mechanical Engineer – Robotics (Munich), 30 Oct 2026**: up to 50% remote; implies Munich residence — [ROS Discourse](https://discourse.openrobotics.org/t/senior-mechanical-engineer-robotics-m-f-d/59359). **Flag: Germany-bound.**
- **Agile Robots (Munich)**: "Robotics Simulation Engineer (Sim2Real focus)" tunes sim against physical experiments. Excellent topic fit, but on-site Munich — [Agile Robots Personio](https://agile-robots-se.jobs.personio.de/job/2334343).
- **Lumen Labs (HN, 4 Nov 2026)**: simulation engineer (MuJoCo, Gazebo, moving to Isaac Sim), **on-site San Francisco** — [HN Nov 2026 thread](https://news.ycombinator.com/item?id=50338728).
- **Stealth consumer home-robot startup (HN Nov 2026)**: Mechatronics and AI Engineers, ROS 2, California or **US-remote** — [hnhiring Nov 2026](https://hnhiring.com/november-2026).
- **MaxInsights "Embodied AI Real2Sim Engineer"**: real-to-sim asset pipeline (Isaac Sim, MuJoCo, URDF/MJCF), **Santa Clara, CA** — [radiancefields job board](https://radiancefields.com/job-board/embodied-ai-real2sim-engineer-maxinsights-8b2d9abc).
- **MERL** robotics internships with flexible 2027 start (learning-based manipulation, sim plus real); remote and country eligibility not stated (historically on-site Cambridge MA) — [MERL internships](https://www.merl.com/employment/internship-openings).

### Inferences
- The top two practical moves are (a) apply to Alignerr's MuJoCo simulation contracts (closest skill match, global contractor model, though pay and payable-country rules must be checked at signup), and (b) watch Hugging Face's Workable board for Summer-2027 embodied-robotics internships tagged "EMEA Remote" in late Nov to Dec 2026.
- "Remote EMEA" at EU-HQ startups (Wandelbots, Ekumen EU roles, AREO, Agile Robots) usually means "resident in the EU with work rights". The candidate should treat these as excluded unless the posting explicitly says "contractor" or "anywhere".
- Genesis AI's physics-simulation work is the strongest topical match among VC-backed sim companies. A cold application backed by a visible Genesis-World contribution (e.g., an actuator or belt-drive model, a MuJoCo-to-Genesis Acrobot port) is likely more effective than applying to a senior posting cold.
- Low-rate worldwide contracts on ROS Discourse (Shyld AI, $30/hr ceiling) are realistic entry points for a Tunisia-based contractor but are titled "senior"; they suit part-time work during the final year.

### Gaps
- Could not open any ATS board directly (Ashby/Greenhouse/Lever/Workable APIs blocked), so these companies from the brief were **not checked at all**: Formant, Viam, Rerun.io, Roboflow, Duckietown, Intrinsic/Open Robotics, Husarion, Fictionlab, Robotnik, Clearpath, K-Scale Labs, The Robot Studio, Enchanted Tools, Aldebaran, Exotec, Wandercraft, PAL Robotics, Sereact, RobCo, Neura, 1X, Humanoid (UK), Physical Intelligence, Skild, Dyna, NVIDIA Isaac EMEA.
- No posting dates were confirmed for Alignerr, Blackcoffee or Genesis listings, and no live "open" status was confirmed for any listing.
- Whether Hugging Face, Genesis AI or Alignerr can contract with or pay a Tunisia resident (Deel/Remote/Oyster) was not confirmed by any source.
- Wellfound, RemoteOK, WeWorkRemotely, EuroTechJobs and Robotics Jobs boards were not searched within the tool budget.
- A "Robotics Prototyping Engineer, Real2Sim" topic appeared in ROS Discourse search results (topic 59687), but its contents and location could not be retrieved — [ROS Discourse](https://discourse.openrobotics.org/t/robotics-prototyping-engineer-real2sim/59687).

## Remote robotics job boards: concrete listings that allow Africa/EMEA

### Takeaway
The ROS Discourse Jobs category is the most productive board for worldwide or contractor robotics posts (Shyld AI, BuildShare, the Stavanger underwater role). The HN November 2026 "Who is hiring" thread has robotics posts, but those found are on-site in the US or EU-remote only.

### Cited Findings
- ROS Discourse Jobs category: recent posts include Shyld AI (9 Nov 2026, Worldwide, contract), BuildShare (26 Oct 2026, Remote worldwide), the underwater CV role (28 Sep 2026, remote contracting possible), and Munich, Japan and US-only roles — [ROS Discourse Jobs](https://discourse.openrobotics.org/c/jobs/15)
- The Discourse also has an internship tag listing — [ROS Discourse internship tag](https://discourse.openrobotics.org/tag/internship/3)
- HN "Ask HN: Who is hiring? (November 2026)" is item 50338728; robotics posts found there were AREO (EU-remote or Bremen), Lumen Labs (SF on-site), a robotic-controls role ($270K–300K; location not shown in the excerpt) and a stealth home-robot startup (CA or US-remote) — [HN thread](https://news.ycombinator.com/item?id=50338728); [hnhiring Nov 2026](https://hnhiring.com/november-2026); [hnhiring remote filter](https://hnhiring.com/locations/remote)
- A "Paid Contract Robotics Engineer – Household Manipulation Prototype" exists, but it is Hamilton, Canada / hybrid — [ROS Discourse](https://discourse.openrobotics.org/t/paid-contract-robotics-engineer-household-manipulation-prototype-hamilton-canada-hybrid/57329)
- Japan hospital PoC "Robotics Deployment & Integration Engineer" (30 Aug 2026), full-time or contracting, combines remote preparation with on-site PoC work in Japan — [ROS Discourse](https://discourse.openrobotics.org/t/full-time-contracting-japan-robotics-deployment-integration-engineer-for-hospital-pocs-ros-2-python-welcome/57763)

### Inferences
- The candidate should subscribe to the ROS Discourse Jobs category (email or RSS) and filter for "worldwide", "contract" and "remote friendly". That is where Tunisia-eligible contracts appear most often.
- On HN, the remote filter at hnhiring.com is the fastest way to scan; robotics posts that allow remote work tend to be EU- or US-restricted.

### Gaps
- Wellfound, RemoteOK, WeWorkRemotely, EuroTechJobs and dedicated robotics boards were not searched (budget and fetch limits). No Africa-eligible listings from them are reported here.
- The robotic-controls HN post ($270K–300K, low-level multi-DOF arm control, sim-to-real, ROS 2) could not be attributed to a company or location; likely senior and US.

## Paid open-source programs relevant to robotics/sim (GSoC 2027, Outreachy, LeRobot, MuJoCo, Drake, Pinocchio, Genesis)

### Takeaway
GSoC 2027 dates are not yet announced (as of mid-Nov 2026). Based on the 2026 cycle, contributor applications would fall in mid-to-late March 2027 and coding would start in late May 2027. The candidate is eligible as a student, and GSoC pays contributors in Tunisia. Which robotics organisations will join in 2027 is unknown until the org list is published (around Feb 2027).

### Cited Findings
- As of 13 Nov 2026 the official GSoC timeline page still showed only the 2026 cycle, with no 2027 announcement — [thita.ai guide](https://thita.ai/blog/interview/google-summer-of-code-2027-guide)
- 2026 milestones, used as the planning basis: org applications 19 Jan to 3 Feb; accepted orgs announced 19 Feb; contributor applications 16 to 31 Mar; accepted contributors announced 30 Apr; coding starts 25 May — [Yocket GSoC guide](https://yocket.com/blog/google-summer-of-code); [thita.ai](https://thita.ai/blog/interview/google-summer-of-code-2027-guide)
- JdeRobot (a robotics org that has taken part in GSoC) keeps a public communications thread for GSoC activity — [JdeRobot GitHub discussion](https://github.com/JdeRobot/jderobot.github.io/discussions/233)
- MuJoCo 4.0.1 reportedly released 11 Nov 2026; Google announced a Robotics plugin for Antigravity on 17 Nov 2026 that runs MuJoCo simulations — [Google Developers Blog](https://developers.googleblog.com/gemini-hydrogen-for-robotics/); [neoteo](https://www.neoteo.com/en/googles-antigravity-robotics-plugin-lets-developers-start-in-simulation)

### Inferences
- Realistic paid-OSS path: from Dec 2026 to Feb 2027, make early contributions to likely GSoC robotics orgs (JdeRobot, ROS-related orgs, and possibly Drake/Pinocchio umbrella orgs if they apply). Then apply in the March 2027 window, with the project finishing around Aug 2027, after graduation.
- LeRobot and Genesis-World contributions are better treated as hiring signals for Hugging Face and Genesis AI than as paid programs. No paid bounty program was confirmed.

### Gaps
- No source confirmed whether MuJoCo, Drake, Pinocchio, Genesis or ROS/Open Robotics will be GSoC 2027 orgs.
- The Outreachy Dec 2026 or May 2027 cohort (dates, robotics projects, Tunisia eligibility) was not researched within the budget.
- No confirmed paid bounties for LeRobot or Genesis were found.

## Which roles explicitly reject non-EU/non-US candidates?

### Takeaway
Many "remote" robotics roles are geographically restricted. Explicit exclusions found: Ekumen (Spain-only / EU-based), Acceleration Robotics intern (UK/NL/DE only), PickNik (Boulder/Denver hybrid), Senior Robotics Architect (US only), Foxglove Solutions Engineer (±4h of US time zones), the HN stealth home-robot startup (US-remote), and AREO (remote in EU).

### Cited Findings
- Ekumen Semi Senior Robotics Engineer: applicants in Spain only / "Based in the European Union" — [Ekumen Ashby](https://jobs.ashbyhq.com/ekumenlabs/87eab685-9b5c-4961-a46f-af4629788662)
- Acceleration Robotics internship: available from the United Kingdom, Netherlands, Germany — [jobgether](https://jobgether.com/offer/67ecb0c23b1cb2ad171ca01c-robotics-internship)
- PickNik Robotics Engineer: hybrid, Boulder/Denver residence — [jobright](https://jobright.ai/jobs/info/6906c22e63502c0aded82e87)
- Senior Robotics Architect (ROS 2): 100% remote within the United States — [ROS Discourse](https://discourse.openrobotics.org/t/senior-robotics-architect-ros-2-remote-us-15-travel/56234)
- Foxglove Solutions Engineer: within ±4 hours of US time zones; some Foxglove roles carry work-authorisation requirements — [builtin](https://builtin.com/job/solutions-engineer-robotics/7246027)
- AREO: remote in the EU or Bremen on-site — [HN thread](https://news.ycombinator.com/item?id=50338728)
- Explicitly open to Africa or worldwide: Shyld AI (Worldwide) — [ROS Discourse](https://discourse.openrobotics.org/t/senior-ros2-python-developer-shyld-ai-up-to-30-hr/59662); WeRobotics internship (Africa, LatAm, Caribbean, APAC) — [applynow.co.zw](https://applynow.co.zw/2026/11/03/werobotics-paid-remote-internship-2027/); BuildShare (Remote worldwide) — [ROS Discourse Jobs](https://discourse.openrobotics.org/c/jobs/15)

### Inferences
- When a posting says "EMEA Remote" without naming countries (Hugging Face, Genesis "Remote"), the candidate should ask the recruiter early whether contractor engagement from Tunisia via Deel/Remote/Oyster is possible, before investing in a long application.

### Gaps
- Contractor-of-record policies (Deel/Remote/Oyster) for Tunisia at Hugging Face, Genesis AI and Alignerr were not found in any source.
