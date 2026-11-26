# Worldwide online / simulation / remote-real-robot robotics competitions, Dec 2026 – Dec 2027

Status as of 26 Nov 2026. Method note: this session's network blocked direct page fetches for most official sites (2027.ieee-icra.org, behavior.stanford.edu, emprise.cs.cornell.edu, devpost.com all failed DNS). Only github.com could be fetched. Most findings below therefore come from search-engine result snippets and summaries of official pages, not full-page reads. Treat dates as "reported, re-verify on the official page before acting". Items the brief proposed (LeHome 2027 sim window Jan 3 – Apr 15 2027; VRX 2027 kickoff Apr 22 2027) could NOT be confirmed by any source found.

Participant constraint used throughout: MacBook Pro M4 only, no NVIDIA GPU. Anything built on Isaac Sim / Isaac Lab / OmniGibson needs a Linux x86-64 machine with an NVIDIA RTX GPU, so it needs a rented cloud GPU (RTX-class, e.g. via a cloud provider or NVIDIA Brev). MuJoCo, Gazebo (VRX), the RoboCup simulators and AutoDRIVE are the most Mac-friendly options, though Gazebo and ROS 2 run best in a Linux VM or container.

## Q1. Which ICRA / IROS / CoRL / NeurIPS / RSS 2027 competition tracks are announced or expected?

### Takeaway
ICRA 2027 is reportedly in Seoul (COEX, 24–28 May 2027), not Vienna. Vienna hosted ICRA 2026. At least five official ICRA 2027 competitions and a "4th Robotic Sim2Real Challenges" event are listed. The most concrete one for an online participant is PhyRC 2027, but its simulation phase ends on 15 Dec 2026 and registration closed on 15 Oct 2026. Nothing was found for IROS 2027, CoRL 2027, NeurIPS 2027 or RSS 2027. Expect those calls around Q1–Q2 2027, going by 2026 patterns (an inference).

### Cited Findings
**ICRA 2027 (official competitions page, seen only via search snippet)**
- ICRA 2027 competitions are reportedly on 24–28 May 2027 at COEX, Seoul, South Korea. The official competitions page lists COMP 1 Humanoid Manufacturing Challenge, COMP 2 IEEE-RAS Legged Robot Challenges & Wearable Robot Systems (5 tracks: Pick-in-Clutter, Human-to-Robot, Cloud, Mobile Manipulation, Simulation-Sorting; plus a new 3D RoboRacer race on a non-planar off-road track on the RoboRacer-Max platform), COMP 3 Robotic Grasping and Manipulation Competition, COMP 4 RoboRacer Autonomous Racing (32nd edition) and COMP 5 PhyRC 2027. — [ICRA 2027 Competitions](https://2027.ieee-icra.org/program/competitions/). A third-party listing ([botsnbeans](https://botsnbeans.com/events/icra-2027-competitions/)) says the lineup is not yet published, which conflicts with the official page. Deadlines were not visible in the snippet.
  - Note: COMP 2 has "Cloud" and "Simulation-Sorting" tracks. These are the most likely remote-friendly options, but no details were found.
- The "4th Robotic Sim2Real Challenges" event is listed on the ICRA 2027 site. Earlier editions (three so far, with ICRA) had mobile-manipulation and flying-robot tracks. The page text was partly garbled, so the 2027 tracks and dates are unknown. — [ICRA 2027 event listing](https://2027.ieee-icra.org/event/the-4th-robotic-sim2real-challenges/?ical=1)
- The ICRA 2027 workshop "Robust Robot Learning for Real-World Deployment" reportedly hosts two challenges. No details were retrieved. — [icra27rrl.github.io](https://icra27rrl.github.io/)

**PhyRC 2027: Physical Robotic Caregiving Challenge (ICRA 2027 COMP 5; Cornell EmPRISE × KAIST RIRO lab)**
- Task: bimanual mobile manipulation for robot-assisted dressing (closed-geometry garments), with two coordinated Hello Robot Stretch-4 robots. — [ICRA 2027 Competitions](https://2027.ieee-icra.org/program/competitions/)
- Phase 1 is simulation in Isaac Sim, run via Codabench; registered teams can submit unlimited times until 15 Dec. Registration closed 15 Oct 2026. The Phase 2 (real robot) roster is due 15 Jan 2027, with in-person evaluation in Seoul at ICRA 2027. — [PhyRC 2027 page (search snippet)](https://emprise.cs.cornell.edu/phyrc/challenge-2027/); the [ML-news announcement](https://groups.google.com/g/ml-news/c/HiYoptSFKX8) gives sim Oct 15 – Dec 15 2026 and real robots Jan – May 2027.
- Compute (fetched from GitHub): Linux x86-64, NVIDIA RTX GPU, Docker + NVIDIA Container Toolkit, Isaac Sim 6.0.1 in a container. Action is (2,9): 9 commands per robot. Leaderboard checkpoint 2 is on 1 Dec, with shirt–manikin friction raised to 0.35. Final seeds are TBA. Eligibility, team size and prizes are not stated in the guide. — [GitHub rirolab/PhyRC_2027_Challenge](https://github.com/rirolab/PhyRC_2027_Challenge); evaluation at [Codabench #18366](https://www.codabench.org/competitions/18366/)

**ICRA 2026 precedents (useful for predicting 2027 timelines)**
- LeHome Challenge 2026 (ICRA 2026, Vienna): garment manipulation. There was a simulation round (about Feb – Apr 2026, Isaac Sim), then the top 8 sim teams went to a real-world round at ICRA in June. One participant reports 230+ teams. — [LeHome Challenge 2026](https://lehome-challenge.github.io/); [team write-up](https://saifahmadgit.github.io/projects/lehome-challenge/); [participant page](https://kjyothiswaroop.github.io/project/lehome-challenge/)
- No source was found for a LeHome Challenge 2027. All results cover 2026 or the LeHome simulator ([arXiv 2604.22363](https://arxiv.org/pdf/2604.22363), [lehome-web](https://lehome-web.github.io/)).
- AgiBot World Challenge @ ICRA 2026 (marketed as a "$530,000 global robotics event"): online server registration from 28 Feb 2026, final submissions 20 Apr 2026, offline finals from 1 Jun 2026 in Vienna. The Reasoning-to-Action track had online sim plus an offline real-robot stage; the World Model track was online-only. Winner: vivo's PrismBot (43.47), with Russia's GreenVLA third. AgiBot plans an online simulation leaderboard with more tasks. — [AgiBot launch](https://www.agibot.com/article/231/detail/42.html); [AgiBot results](https://agibot.com/article/231/detail/73.html); [The Robot Report](https://www.therobotreport.com/agibot-holds-world-challenge-2026-see-how-ai-models-perform-real-tasks/). An IROS 2025 edition also existed ([Google group](https://groups.google.com/g/ai-robotics/c/T2txJ18Dyv0)).
- REAL-I Challenge at ICRA 2026: a simulation stage that checked teams could use the released software and data, then real-robot evaluation of VLAs. — [arXiv 2609.13679](https://arxiv.org/pdf/2609.13679)
- RoboRacer Sim Racing League @ ICRA 2026: fully virtual (AutoDRIVE Simulator + Devkit), free registration separate from the conference, no physical car needed. Final submission 16 May 2026, results 18 May 2026. Organizers say it will continue at major robotics, driving and controls conferences. — [AutoDRIVE ICRA 2026 page](https://autodrive-ecosystem.github.io/competitions/roboracer-sim-racing-icra-2026); [Autoware blog](https://autoware.org/how-sim-racing-is-expanding-access-to-autonomy/); also run at CDC 2025 / Techfest 2025 ([page](https://autodrive-ecosystem.github.io/competitions/roboracer-sim-racing-cdc-tf-2025))

**IROS 2026 precedents (Pittsburgh, 27 Sep – 1 Oct 2026)**
- Humanoid IKEA Assembly Challenge: Unitree G1, with a shared sim environment and dataset; team size up to 6. — [humanoid-ikea-assembly-challenge.github.io](https://humanoid-ikea-assembly-challenge.github.io/)
- Earth Rover Challenge: AI navigation vs human teleoperators. — [earth-rover-challenge.github.io](https://earth-rover-challenge.github.io/)
- No IROS 2027 call was found. — search returned only 2026 or earlier.

**NeurIPS – BEHAVIOR Challenge**
- 2025 edition (NeurIPS 2025, part of "Foundation Models Meet Embodied Agents"): 50 tasks, 10,000 teleoperated trajectories (1,200+ hours), Standard and Privileged-info tracks, prizes $1,000 / $500 / $300 per track. — [BEHAVIOR 2025 archive](https://behavior.stanford.edu/challenge/archive/2025/index.html); [FMEA workshop](https://foundation-models-meet-embodied-agents.github.io/behavior_challenge)
- A 2026 edition exists: 100 activities, 200 demos each, OmniGibson on Isaac Sim. — [arXiv 2611.14432 (team solution)](https://arxiv.org/pdf/2611.14432). Whether it is formally a NeurIPS 2026 competition was not confirmed. — [behavior.stanford.edu/challenge](https://behavior.stanford.edu/challenge) (could not be fetched)

### Inferences
- Going by the ICRA 2026 pattern (LeHome, AgiBot: registration about late Feb, sim submissions close about mid/late April, onsite finals in late May/June), ICRA 2027 sim-to-real challenges will likely open sim phases Jan – Mar 2027 and close about April 2027. The brief's "LeHome 2027 sim Jan 3 – Apr 15 2027" fits this pattern but is unverified.
- IROS 2027 calls usually appear around spring. NeurIPS 2027 competitions are typically announced around May – June, with activity Jul – Nov. CoRL and RSS challenges are workshop-attached and announced 2–4 months before the conference.
- The real-robot finals at ICRA are onsite in Seoul. A Tunisian participant would need a Korean visa or K-ETA plus travel funding, so the sim/online stages are the realistic target.

### Gaps
- Official deadlines, eligibility and prizes for ICRA 2027 COMP 1–4 and the Sim2Real Challenges (page not fetchable).
- Any IROS 2027, CoRL 2027, RSS 2027 or NeurIPS 2027 robotics competition announcement: none found.
- LeHome 2027, BEHAVIOR 2027 and AgiBot 2027: no confirmation found.
- ManiSkill-ViTac 2027, RoboDojo: nothing found.

## Q2. Which offer remote real-hardware evaluation (submit a policy, it runs on real robots)?

### Takeaway
No 2027 competition with confirmed remote real-robot evaluation was found. The closest standing options are public real-robot benchmarks and leaderboards: RoboArena (distributed pairwise real-robot evaluation at about seven universities) and UMI-Bench 1.0 (real-world tabletop benchmark with leaderboard submission). Most challenges with real robots (PhyRC, LeHome, AgiBot) run the real-robot stage onsite or by organizers for top teams only.

### Cited Findings
- RoboArena: distributed real-world evaluation of generalist policies, run as pairwise comparisons across seven universities, with 600+ episodes behind the rankings. — [arXiv 2506.18123](https://arxiv.org/pdf/2506.18123); [EmbodiedIndex snapshot 2026-10-28](https://embodiedindex.ai/models/policy) (lists Spirit v1.6 #1 at 1,788). An editorial gives different scores (Spirit AI 1,924, NVIDIA Cosmos 3 1,881), probably from different snapshots. — [The Frontrunners](https://thefrontrunners.io/article/roboarena-benchmark-spirit-ai-beats-nvidia)
- UMI-Bench 1.0: open real-world tabletop benchmark with a 10-task suite, baseline policies, real-world evaluation and leaderboard submission. It cites RoboArena and RoboChallenge as related real-machine evaluation efforts. — [arXiv 2606.10382](https://arxiv.org/html/2606.10382v1)
- AutoEval: autonomous real-world evaluation of generalist manipulation policies (24/7 remote evaluation concept). — [arXiv 2503.24278](https://arxiv.org/html/2503.24278v1)
- TOTO ("Train Offline, Test Online"): users submit policies and the organizers run them on real robots. Older, submission via Google Forms. — [arXiv 2306.00942](https://arxiv.org/pdf/2306.00942v2)
- Real Robot Challenge (TriFinger, MPI-IS): the historical model for fully remote real-robot competitions. — [arXiv 2109.15233](https://arxiv.org/pdf/2109.15233). No 2027 successor was found.
- AgiBot World Challenge 2026: an online stage, then an offline real-robot final for top teams only. — [AgiBot](https://agibot.com/article/231/detail/73.html)
- ManiSkill leaderboards are simulation-only. — [ManiSkill2 leaderboard](https://awesomepapers.io/robotics/leaderboards/ManiSkill2/maniskill2)

### Inferences
- For hiring visibility without hardware, two routes look most practical: (a) submit to RoboArena or UMI-Bench-style real-robot leaderboards if they accept external submissions, or (b) place top-8 in a sim stage (LeHome-style), which usually promotes the team to a real-robot round.
- ICRA 2027 COMP 2's "Cloud" track may involve remote execution, but this is unverified.

### Gaps
- Whether RoboArena or UMI-Bench accept external student submissions in 2027, and on what terms.
- No confirmed Real Robot Challenge successor and no 2027 remote-hardware competition.

## Q3. Other worldwide online challenges and hackathons (RoboCup virtual, VRX, RoboRacer sim, LeRobot, NVIDIA, AI for Good, NASA/ESA, Kaggle)

### Takeaway
Confirmed or near-confirmed dates in the window:
- Nebius × NVIDIA Global AI Hackathon (online, Physical AI track, $50k cash, dated 25 Jan 2027).
- RoboCup 2027 sim league qualifications (by pattern, about Feb – Mar 2027).
- AI for Good Robotics for Good Youth Challenge (online deadline 1 Apr 2027). Ages 10–18 only, so the participant is NOT eligible.
- NASA Space Apps: the 2026 event is over; the 2027 date is unannounced (expected about Oct 2027).

VRX 2027, LeRobot Worldwide Hackathon 2027 and RoboRacer Sim 2027 are unconfirmed.

### Cited Findings
- **Nebius × NVIDIA Global AI Hackathon (Devpost)**: Online, Public, $50,000 cash, dated 25 Jan 2027. Its Physical AI track covers embodied and edge agents and names NVIDIA GR00T and Cosmos. Registration status, eligibility and compute credits were not verified (page not fetchable). — [Devpost](https://nebiusglobalaihackathon.devpost.com/)
- NVIDIA robotics hackathon with a $5,000 top prize (Feb 2026, past). — [Robotics & Automation News](https://roboticsandautomationnews.com/2026/02/08/nvidia-launches-robotics-hackathon-with-5000-top-prize-to-spur-physical-ai-development/98768/)
- A student hackathon requested NVIDIA Brev credits to use Isaac Launchable, a cloud Isaac route usable from a Mac. — [NVIDIA forum](https://forums.developer.nvidia.com/t/request-for-brev-credits-action-space-student-hackathon-using-isaac-launchable/384946)
- NVIDIA GTC 2027: San Jose, 15–18 Mar 2027. This is a conference, not a hackathon. — [nvidia.com/gtc](https://www.nvidia.com/gtc/)
- Seeed Studio × Hugging Face Embodied AI Hackathon (past, 2025). — [NVIDIA forum](https://forums.developer.nvidia.com/t/join-the-seeed-studio-hugging-face-embodied-ai-hackathon/344162); [Hackster](https://www.hackster.io/contests/embodiedAI)
- **LeRobot Worldwide Hackathon**: the 2025 edition ran 14–15 Jun 2025 with local nodes (NYC, Tokyo, ...). No 2026 or 2027 worldwide dates were found; only a local "Hackathon LeRobot 2026" in Vitoria-Gasteiz (23–25 Oct 2026). — [HF org](https://huggingface.co/spaces/LeRobot-worldwide-hackathon/README/tree/main); [Betaworks NYC](https://www.betaworks.com/event/nyc-lerobot-hackathon); [EHU](https://www.ehu.eus/en/web/vitoria-gasteizko-ingeniaritza-eskola/-/hackaton)
- **RoboCup Soccer Simulation 2D (2026 cycle, as a template for 2027)**: RoboCup 2026 was 30 Jun – 6 Jul 2026 in Incheon. The qualification deadline was 8 Mar 2026 and required a Team Description Paper plus logs vs two top-4 teams. A qualified team that cancels late faces a ban from RoboCup 2027. — [rcsoccersim blog](https://rcsoccersim.github.io/blog); [ssim.robocup.org CfP](https://ssim.robocup.org/?p=1249); [qualification results](https://lists.robocup.org/archives/list/robocup-sim@lists.robocup.org/thread/UYWT4CQQGRYBMM3HNERIOK2YVVWES7DN/). No 2027 call was found. RoboCup 2D and Rescue Simulation finals are normally onsite; the qualification stage is online.
- **VRX (Virtual RobotX)**: Gazebo plus ROS 2 USV simulator. The latest competition named in the official wiki is 2023; a possible Jazzy branch exists (mirror only). No 2027 edition was found; the claimed 22 Apr 2027 kickoff is unverified. — [osrf/vrx](https://www.github.com/osrf/vrx); [setup wiki](https://github.com/osrf/vrx/wiki/tutorials-SystemSetupInstall). The physical Maritime RobotX 2026 ran 8–14 Nov 2026 in Singapore. — [robotx.org](https://robotx.org/2026)
- **Berkeley ROAR Simulation Racing Series** (Spring 2026 edition): a sim racing series. — [roar.berkeley.edu](https://roar.berkeley.edu/spring-2026-roar-simulation-racing-series-competition/)
- **AI for Good – Robotics for Good Youth Challenge 2026–27**: an online route with video submission, deadline 1 Apr 2027, theme health emergencies (with WHO). Ages 10–18 only. Grand Finale in Geneva, June 2027 (sources say 21–24 or 22–25 Jun). — [AI for Good](https://aiforgood.itu.int/robotics-for-good-challenge); [ITU hub](https://www.itu.int/hub/2026/06/ai-for-good-young-robotics-innovators-gear-up-for-finals/); [FAO Africa call](https://www.fao.org/e-agriculture/ar/node/45161)
- **NASA Space Apps**: the 2026 event was 14–15 Nov 2026, with global winners announced Jan 2027. The 2027 date is not announced. It is open to all ages, worldwide, free; local events exist in Tunisia in past years (not verified here). — [Space Apps FAQ](https://www.spaceappschallenge.org/resources/participant-faqs/); [2026 page](https://www.spaceappschallenge.org/2026/); [NASA](https://science.nasa.gov/universe/nasa-welcomes-all-ages-experience-levels-for-space-apps-challenge/)
- **ESA student robotics challenges 2027**: no source found.

### Inferences
- Most Mac-friendly options: RoboCup Soccer Sim 2D (C++, CPU-only; qualification likely needs a TDP by about Mar 2027), RoboRacer/AutoDRIVE Sim Racing (if offered at ICRA 2027, about May 2027; free), NASA Space Apps (Oct 2027, software-only) and the Nebius × NVIDIA online hackathon (cloud-based).
- The MuJoCo, MPPI/MPC and sysID skill set maps best to RoboRacer sim racing (MPC/MPPI racing), the legged/Sim2Real tracks, and any MuJoCo-based challenge. Isaac-based events (PhyRC, LeHome, BEHAVIOR, AgiBot) need a rented RTX cloud GPU.

### Gaps
- Urgent Dec 2026 – Mar 2027 deadlines were verified only for:
  - PhyRC Phase 1 submissions: 15 Dec 2026 (registration already closed).
  - PhyRC Phase 2 roster: 15 Jan 2027.
  - Nebius × NVIDIA hackathon: 25 Jan 2027.
  - RoboCup sim qualification: about early Mar 2027, by pattern only.
  - AI for Good Youth: 1 Apr 2027 (ineligible).
- No data was found on Duckietown AI Driving Olympics 2027, Kaggle/AIcrowd/EvalAI robotics competitions 2027, XPRIZE student-accessible tracks, MIT/Stanford/ETH online challenges, or ManiSkill-ViTac/RoboDojo.
- Eligibility of Tunisian residents for prize payouts (US-sanctions screening is common on Devpost/Kaggle; Tunisia is generally not sanctioned) was not verified for any event.
