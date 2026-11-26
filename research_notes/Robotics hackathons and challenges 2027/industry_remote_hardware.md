# Industry-sponsored robotics challenges, hackathons and programs with remote hardware, simulation or cloud compute (Dec 2026 - Dec 2027), for a Tunisian robotics bachelor student on a Mac M4

Research date: 26 Nov 2026. Method: web search (about 17 queries). Page fetches to intrinsic.ai and arm.robocup.org failed because those hosts are not allowed in this session's network settings, so most facts come from search-result summaries of the cited pages. Treat every date below as "check the official page before relying on it". No 2027 edition of any program below had been officially announced in the sources found, except where stated.

## 1. Intrinsic AI for Industry Challenge (2026 edition and 2027 plans)

### Takeaway
This is the strongest match to the profile: open worldwide, simulation-first (Gazebo), with real industrial robot workcell access for finalists and a USD 180K prize pool. The 2026 edition is finished, and no 2027 edition has been announced. Watch for one, but do not plan around it.

### Cited Findings
- Run by Intrinsic (Alphabet) and Open Robotics, built with NVIDIA and Google DeepMind. Registration closed 17 Apr 2026. — [OpenCV](https://opencv.org/calling-roboticists-vision-experts-tackle-dexterous-manipulation-and-win-big-in-the-ai-for-industry-challenge/)
- Format: a USD 180K prize pool over 4 phases. In qualification, anyone can train a model on Intrinsic's open-source platforms or any other platform, and submissions are evaluated in Gazebo. The top 30 teams got access to the Intrinsic Flowstate developer environment and one month to solve end-to-end assembly tasks. The top 10 teams deployed on real robots in Intrinsic's physical workcell in the final phase. — [OpenCV](https://opencv.org/calling-roboticists-vision-experts-tackle-dexterous-manipulation-and-win-big-in-the-ai-for-industry-challenge/)
- Task domain was dexterous manipulation and cable insertion. A public Hugging Face dataset is named "aic-cable-insertion". — [HF dataset](https://huggingface.co/datasets/shu4dev/aic-cable-insertion_sample/blob/main/README.md); [Open Robotics Discourse, Phase 1](https://discourse.openrobotics.org/t/ai-for-industry-challenge-phase-1/56227)
- Scale: over 5,000 registrations, 1,600 teams, more than 115 countries. Phase 2 results were announced by 8 Sep 2026. The top 5 teams shared the USD 180K pool. Team Flex (USA) won and TCS-PLGRM (India) came second. Only two teams reached 100% success in the final stage. — [Intrinsic blog](https://www.intrinsic.ai/blog/posts/ai-for-industry-challenge); [event page](https://www.intrinsic.ai/events/ai-for-industry-challenge)
- A qualifier write-up from a team that placed #1 in the qualifier. — [Datameister](https://datameister.ai/blog/intrinsic-ai-for-industry-challenge-qualifying-first/)
- Intrinsic open-sourced its core industrial robotics technology in Sep 2026. — [Robotics & Automation News](https://roboticsandautomationnews.com/2026/09/23/intrinsic-open-sources-core-industrial-robotics-technology/105036/)
- The Open Robotics Discourse has a "Competitions" category where the challenge was announced. — [Discourse Competitions](https://discourse.openrobotics.org/c/competitions/128.md)

### Inferences
- Fit is very high. The Gazebo/ROS 2 qualifier runs on a CPU (a Mac via Docker/Linux VM or a cloud VM is workable). The tasks reward the manipulation/control and CV skills the student has. Winning teams from India and the USA, and 115+ countries taking part, suggest there were no country limits that would exclude Tunisia. The official rules were not verified.
- Intrinsic open-sourcing its stack in Sep 2026 and the challenge's scale suggest a second edition is plausible. That is speculation, and no 2027 announcement exists.
- Action: subscribe to the Intrinsic events page and the ROS Discourse Competitions category. Reuse the open cable-insertion datasets and repos for a portfolio project now.

### Gaps
- Official rules (eligibility by country, age and students) could not be fetched. intrinsic.ai is blocked in this session.
- No 2027 dates, and no confirmation that a 2027 edition will run.

## 2. NVIDIA (hackathons, Brev credits, Physical AI learning)

### Takeaway
NVIDIA runs global virtual physical-AI hackathons (Cosmos Cookoff, Jan-Feb 2026) that pay prizes in cash, hardware and Brev credits. It does not give free Brev or Isaac Sim credits to individual contest entrants. Brev Launchables let a Mac user run Isaac Sim in the cloud, but at their own cost unless an event sponsors it.

### Cited Findings
- NVIDIA Cosmos Cookoff: a global virtual hackathon held 29 Jan-26 Feb 2026 (registration closed 19 Feb). Prizes: 1st USD 3,000 plus a DGX Spark, 2nd USD 2,000 plus an RTX 5090, 3rd USD 500 in Brev credits. Teams of 1-4. Judges came from Datature, Hugging Face, Nebius, Nexar and NVIDIA. Winners were shown live on 16 Apr 2026. — [Robotics & Automation News](https://roboticsandautomationnews.com/2026/02/08/nvidia-launches-robotics-hackathon-with-5000-top-prize-to-spur-physical-ai-development/98768/); [Luma](https://luma.com/nvidia-cosmos-cookoff); [NVIDIA forum results](https://forums.developer.nvidia.com/t/the-results-are-in-meet-the-nvidia-cosmos-cookoff-winners-see-them-live-on-april-16/366130)
- NVIDIA staff declined to set up a Brev/Isaac Sim credit program for individual GTC contest entrants. They said they "can't easily extend one-off credits without opening the door to having to do this for everyone." — [NVIDIA forum](https://forums.developer.nvidia.com/t/student-request-compute-credits-for-gtc-contest-isaac-sim-on-brev/359464)
- A Boston University student hackathon organiser asked for Brev credits for an Isaac Launchable event (8 teams, about 40 people, 40 h). The request was still open at the time. Organisers can ask for credits, but nothing is guaranteed. — [NVIDIA forum](https://forums.developer.nvidia.com/t/request-for-brev-credits-action-space-student-hackathon-using-isaac-launchable/384946)
- NVIDIA's Physical AI Learning site says Brev gives instant access to cloud development environments preconfigured for Isaac Sim, Omniverse and physical AI workflows. — [NVIDIA Physical AI Learning](https://docs.nvidia.com/learning/physical-ai/index.html)
- Other 2026 NVIDIA-linked events with sponsored compute include the NemoClaw NVIDIA x ASUS hackathon (UC Santa Cruz, May 2026, in person, 40 DGX Sparks, Brev compute) and the Nebius x NVIDIA Global AI Hackathon (online, Physical AI category). — [Devpost NemoClaw](https://nemoclaw.devpost.com/); [Tierones listing](https://tierones.io/opportunities/nebius-nvidia-ai-2026)
- An AWS & NVIDIA agentic AI hackathon was run on Devpost. — [Devpost](https://nvidia-aws.devpost.com/)
- NVIDIA ran physical-AI programming at Actuate 26. — [NVIDIA forum](https://forums.developer.nvidia.com/t/nvidia-at-actuate-26-physical-ai-robotics-and-autonomous-systems/379575)
- At NVIDIA GTC Berlin, ABB Robotics set out a blueprint for physical AI education. — [Automate.org](https://www.automate.org/robotics/news/abb-robotics-sets-out-blueprint-for-physical-ai-education-at-nvidia-gtc-berlin)

### Inferences
- The Cosmos Cookoff ran Jan-Feb. If NVIDIA repeats the pattern, a similar contest may appear around Jan-Feb 2027 (unconfirmed). Cosmos world models run on NVIDIA GPUs, so a Mac user needs Brev, Colab or another cloud GPU.
- To get credits, join events where the organiser has already secured Brev sponsorship, rather than asking NVIDIA as an individual.

### Gaps
- No 2027 NVIDIA Isaac or GTC hackathon was found. Jetson AI challenge 2027, NVIDIA Academic Grant Program terms, and which DLI courses are free were not verified in this pass.

## 3. Hugging Face LeRobot hackathons

### Takeaway
The LeRobot Worldwide Hackathon (June 2025) ran at 100+ in-person local sites with real SO-100/SO-101-class arms. Submissions were datasets and demo videos uploaded to a Hugging Face org. No 2026 or 2027 edition was confirmed.

### Cited Findings
- The 2025 LeRobot Worldwide Hackathon had over 100 locations worldwide. Local events were in person with real robots (for example Cambridge UK, 14-15 Jun 2025). Teams submitted datasets to the HF org namespace plus a demo video. — [HF org page](https://huggingface.co/LeRobot-worldwide-hackathon); [Univ. Lille news](https://cristal.univ-lille.fr/en/news/2025-06-19-982/)
- Winners are listed in an HF Space. — [all-winners Space](https://www.huggingface.co/spaces/LeRobot-worldwide-hackathon/all-winners/tree/main)
- Related company-run LeRobot events: an AMD Open Robotics Hackathon (2025), a Seeed Embodied AI Hackathon, and Aaltoes x LeRobot. — [AMD recap](https://www.amd.com/en/developer/resources/technical-articles/2025/amd-open-robotics-hackathon-recap.html); [Seeed Luma](https://luma.com/vnndgrnf); [Aalto](https://www.aalto.fi/en/events/aaltoes-x-lerobot-robotics-hackathon)

### Inferences
- With a local node in Tunis, Moscow or Kazan, the student could join in person. Hosting a node at their university with a cheap SO-101 arm is a realistic option. LeRobot training runs on Apple MPS or on free Colab.

### Gaps
- No 2026 or 2027 dates. Whether there is a free SO-100 arm grant program was not verified.

## 4. KUKA, ABB, Siemens, euRobotics (industrial OEM and CAD vendor programs)

### Takeaway
KUKA and ABB run annual competitions, but 2027 calls were not yet visible. ABB's RobotStudio Cup is school-focused and run through national rounds. The Siemens Immersive Design Challenge (Designcenter NX) is open to students worldwide and is the best CAD-skill fit. euRobotics has a 2027 deadline (17 Jan 2027), but its award targets research-to-industry transfer.

### Cited Findings
- KUKA Innovation Award 2026: the theme was "Circular Packaging", the application deadline was 31 Aug 2025, finalists presented at interpack in May 2026, and the prize was EUR 20,000. Themes change yearly (2025 medicine/healthcare, 2024 skilled trades). No 2027 call was found. — [KUKA Innovation Award 2026](https://www.kuka.com/en-de/future-production/innovation-and-research/kuka-innovation-award/kuka-innovation-award-2026); [KUKA main page](https://www.kuka.com/innovationaward)
- Inference from the cycle: if the 2027 call follows the 2026 timeline, it would have opened around mid-2026 with a deadline around Aug-Sep 2026, so it may already be closed or closing. This is unverified. Past KUKA awards provided finalists with KUKA hardware, but that was not verified in this pass.
- ABB RobotStudio Cup 2026: the global final was held in Bergamo on 13 May 2026, won by Università degli Studi dell'Aquila. All exercises used RobotStudio with an ABB IRB 1100. National rounds included Spain, where schools had until 6 Mar 2026. RobotStudio academic licences are free to qualified academic institutions. — [ABB news](https://new.abb.com/news/detail/135816/prsrl-universita-degli-studi-dellaquila-crowned-winner-of-2026-abb-robotstudior-cup); [ABB Spain](https://new.abb.com/news/es/detail/136016/la-abb-robotstudio-cup-2026-consolida-su-exito-internacional-en-educacion-en-robotica)
- ABB also runs regional contests (China ABB Cup Innovation Contest, Cobot Contest Thailand 2025). — [ABB Cup 2024](https://new.abb.com/news/detail/114394/2024-abb-cup-innovation-conest-kicks-off-today); [Cobot Contest Thailand](https://new.abb.com/news/detail/127302/empowering-the-future-of-automation-a-recap-of-cobot-contest-thailand-2025)
- Siemens Immersive Design Challenge 2026 (with Sony XR): open to bachelor's, master's and PhD students worldwide, teams of 3-8. Round 1 was an idea, round 2 a prototype in Designcenter NX plus a video with a Siemens mentor. 2,200+ learners in 220 teams from 388 universities in 54 countries entered. Finalists got hands-on time with the Sony XR HMD and NX. Winners were invited to Realize LIVE 2026. A robotics team (210 Robotics, UTSA) won. Siemens also runs the Expedite Design Challenge. — [Siemens press](https://news.siemens.com/en-us/siemens-immersive-design-challenge/); [Siemens academic blog](https://blogs.sw.siemens.com/academic/developing-sustainable-future-immersive-engineering-2026-immersive-design-challenge/); [Designcenter blog](https://blogs.sw.siemens.com/designcenter/2026-siemens-sony-immersive-design-challenge-designcenter-x/)
- euRobotics Tech Transfer Award 2027: application deadline 17 Jan 2027. — [euRobotics](https://eu-robotics.net/techtransfer-award/)

### Inferences
- Siemens challenge: the 2026 edition had its idea round around Jan-Feb 2026. A 2027 edition, if one runs, would likely open late 2026 or early 2027. This fits the student's NX skills and is fully remote for the early rounds. Teams need 3-8 students, so classmates are required. NX is Windows-only, so a Mac needs a cloud or Windows machine; that is unverified for Designcenter X.
- ABB RobotStudio is Windows-only. The Cup appears to target schools through national partners, and no Tunisian round was found, so fit is low.
- euRobotics Tech Transfer Award is aimed at research and industry teams, so a bachelor student is unlikely to fit, except as part of a lab.

### Gaps
- KUKA 2027 theme and deadline, Siemens 2027 dates, Universal Robots, FANUC, Bosch and Dassault/SOLIDWORKS student challenges were not researched (tool budget).

## 5. MathWorks-supported competitions (RoboCup ARM Challenge, Arab competitions)

### Takeaway
The RoboCup Autonomous Robot Manipulation (ARM) Challenge is co-supported by MathWorks and opens registration for the 2027 season in Dec 2026. It is one of the few items in this list with a confirmed 2027 timeline. MathWorks also lists the Amman Arab Robotics & AI Competition, which suits a regional (MENA) student.

### Cited Findings
- RoboCup ARM Challenge: "December 2026 – Registration for 2027 season is opened". Contact roboticsarena@mathworks.com for registration and MATLAB/Simulink questions. MathWorks-supported competitions typically give participating teams complimentary software. — [arm.robocup.org](https://arm.robocup.org) (search summary; fetching it was blocked); [MathWorks IEEE RAS competitions](https://de.mathworks.com/academia/student-competitions/icra.html)
- Amman Arab Robotics & AI Competition (Amman Arab University) is listed by MathWorks. The 2026 edition had about 400 participants from 10 Arab countries, robotics, ideas and research tracks, and cash prizes. No 2027 date was found. — [MathWorks page](https://au.mathworks.com/academia/student-competitions/amman-arab-robotics-and-artificial-intelligence-competition.html); [AAU news](https://aau.edu.jo/en/news/30823)
- MathWorks Robotics Arena is a hub of training material for student teams (VEX, FIRST, RoboCupJunior, European Rover Challenge and others). — [MathWorks VEX page](https://www.mathworks.com/academia/student-competitions/vex-robotics)

### Inferences
- The ARM Challenge is a manipulation challenge, probably simulation-based in MATLAB/Simulink, which runs natively on macOS. That makes it a strong, low-cost option for Dec 2026-2027. Its format, finals location and robot model could not be verified.
- The Amman competition is an in-person MENA event, so travel would be needed. Arab-country eligibility probably includes Tunisia, but that is unverified.

### Gaps
- ARM Challenge rules, robot (likely Kinova or a similar arm in simulation, unverified), prizes and finals were not retrieved.

## 6. Google / DeepMind, AWS, Viam, The Construct, other platform programs

### Takeaway
None of these runs a confirmed, recurring, remote robotics challenge for 2027. The useful free resources are the Gemini Robotics ER 2 API (free in AI Studio) and Viam's online community challenge. AWS physical-AI programs target startups.

### Cited Findings
- Gemini Robotics ER 2 is available via the Gemini API and Google AI Studio. Gemini Robotics 2 was released 30 Jul 2026. DeepMind's earlier Gemini Robotics SDK let developers test in MuJoCo. — [Google blog ER 2](https://blog.google/innovation-and-ai/models-and-research/google-deepmind/gemini-robotics-er-2/); [DeepMind GR2](https://deepmind.google/blog/gemini-robotics-2-brings-whole-body-intelligence-to-robots/); [DeepMind on-device](https://deepmind.google/discover/blog/gemini-robotics-on-device-brings-ai-to-local-robotic-devices/)
- The Launch & Fund "AI Meets Robotics" hackathon (online, 6-15 Feb 2026) used Gemini models with a simulation-first focus. — [lablab.ai](https://lablab.ai/blog/ai-meets-robotics-hackathon-summary)
- AWS: the MassRobotics x AWS x NVIDIA Physical AI Fellowship (2026 cohort of 9 startups) and the AWS Japan Physical AI support program (about 6 months from Mar 2026) both target startups or companies. AWS also released an open-source physical-AI toolchain. — [Amazon press](https://press.aboutamazon.com/aws/2026/3/massrobotics-aws-and-nvidia-announce-second-cohort-of-physical-ai-fellowship); [AWS Japan blog](https://aws.amazon.com/jp/blogs/news/kick-off-aws-japan-physical-ai-development-support-program); [Robot Report](https://www.therobotreport.com/aws-launches-open-source-physical-ai-toolchain-for-robotics/)
- Viam online community challenge "Hack an everyday device with AI": runs 6 weeks, USD 4,000 total (1st USD 2,000, 2nd USD 1,000, three USD 200), and the top 5 get a Viam Rover 2. Hosted online. Undated, so it may not be current. Viam launched free education programs (courses, hackathons) on 23 Jul 2026. A Viam NYC hackathon on 13-14 Nov 2026 (Intel OpenVINO) is past. — [Viam challenge](https://viam.com/community-challenge); [Viam press](https://www.viam.com/press-releases/viam-launches-education-programs-to-help-developers-build-robots-in-the-physical-world); [Viam 2026 hackathon](https://www.viam.com/post/2026-hackathon-build-on-viam)
- The Construct and D-Robotics run the RDK Challenge (May 2026): USD 1,000 prize, with RDK X5 hardware provided free. Remote details and deadlines are unclear. The Construct historically ran browser-based cloud simulation contests. — [The Construct](https://www.theconstruct.ai/?p=49650); [Robohub (2015 contest)](https://robohub.org/the-robot-race-to-hawaii-contest/)
- robo.innovate hackathon (TUM MIRMI, Munich, 23-28 Oct 2026) was free for challenge participants. It is past, but likely annual. — [TUM MIRMI](https://roboinnovate.mirmi.tum.de/robot-hackathon-2026/)
- AGIBOT World Challenge 2026 (at ICRA 2026) had 526 teams from 27 countries and real-world humanoid testing. — [eWeek](https://www.eweek.com/news/agibot-world-challenge-2026-apac-china/)
- The Tsinghua AIR Robotic Construction Challenge was held at IROS 2026. — [Tsinghua AIR](https://air.tsinghua.edu.cn/en/robochallenge/construction/iros2026.html)

### Inferences
- The Gemini Robotics ER API plus MuJoCo gives the student free, Mac-native "industry-level" model access and matches their MuJoCo skills. Expect Gemini-themed hackathons on lablab.ai or Devpost.
- The Viam challenge is fully online, but prizes paid as VISA gift cards or physical rovers may be hard to receive in Tunisia (unverified).

### Gaps
- AWS Educate credits, Google Cloud education credits, Foxglove hackathons and ROSCon 2027 details were not found or not searched.

## 7. Remote real-robot labs (TriFinger Real Robot Challenge, RoboArena/DROID, Duckietown)

### Takeaway
No currently running, open remote real-robot challenge was found for 2026-2027. RoboArena is an academic distributed evaluation network, not an open contest. Duckietown AI-DO and the TriFinger Real Robot Challenge show no 2026 editions.

### Cited Findings
- RoboArena (CoRL 2025) does distributed, double-blind pairwise evaluation of generalist policies on the DROID platform across seven academic institutions. It contrasts itself with fixed-task robot challenges. — [arXiv 2506.18123](https://arxiv.org/abs/2506.18123v1); [PMLR v305](https://proceedings.mlr.press/v305/atreya25a.html)
- Duckietown AI Driving Olympics ran at NeurIPS and ICRA. Real-robot rounds were run by organisers (Autolab/live events). The latest results page found (5th edition) is undated. No 2026 edition was found. — [Duckietown AI-DO 5](https://duckietown.com/ai-do-5-leaderboard-update-2-2/); [arXiv 1903.02503](https://arxiv.org/abs/1903.02503)
- No search results were found for the TriFinger Real Robot Challenge in 2026.

### Inferences
- For actual remote industrial hardware, the realistic route in 2027 is a challenge with a sim qualifier and a remote or physical real-robot final (the Intrinsic model), not a standing remote lab.
- RoboArena lets an outside policy be evaluated on real DROID Franka arms. A student could submit a policy through the RoboArena team, but this is not a public contest and access is unverified.

### Gaps
- Whether the TriFinger, ETH or Duckietown Autolab remote access still exists in 2026 was not verified.
- Feasibility notes for the Mac: Google Colab free tier and NVIDIA Academic Grant Program terms were not verified in this pass. Brev is paid unless sponsored (see section 2).
