---
name: job-scan
description: Rules for finding and recommending jobs and freelance gigs (Upwork, micro1, company boards, Tanitjobs and others) for Anas. Use whenever scanning, filtering or recommending jobs, drafting a shortlist, or deciding whether a posting is worth applying to. Requires reading each full job description and checking it against the verified profile before recommending it, and runs two tracks - profile-matched work and "first job" gigs that build an Upwork track record.
---

# Job scan: recommend only jobs Anas can realistically win

## Verified profile (the only facts to match against)

- B.Sc. Data Science & AI, Innopolis University (graduating Aug 2027). Tunisian citizen living in Tunisia (UTC+1). Arabic (native), French and English (fluent).
- Thesis: MuJoCo model of a belt-driven two-link underactuated robot, parameter identification (least squares, CAD inertia, friction fits), GPU MPPI swing-up on a Jetson, servo over CAN, encoders over SPI on a Raspberry Pi.
- CAD (SOLIDWORKS, Siemens NX): Hannibal combat robot (assembly, BOM, 3D-printed structure), 6-wheel rocker-bogie base, humanoid leg CAD (Eidos Robotics), two encoder housings with bearing seat for the thesis robot, mounting tool for a Hall sensor in an agro-drone spray tank.
- Software: Python, C++, ROS 2, YOLO pose and ST-GCN on Jetson with TensorRT (Unitree A1 gesture control), STEP parsing with OpenCascade and Bullet collision checks (internship), Next.js/TypeScript GUI.
- Upwork: new account with no reviews yet. Freelancer Plus.
- Hardware at home: an FDM 3D printer that prints rigid filament and TPU, so jobs that need printed prototypes are in scope (shipping printed parts abroad is still a cost to check).
- No direct experience in: watches, jewellery, automotive Class-A surfacing, injection mould tooling, FEA/CFD in ANSYS or Abaqus as a service, PCB layout or PCB tools (KiCad, Altium, EasyEDA, Eagle), FreeCAD as a main tool, production CNC/CAM programming, CTO-level roles. No Codeforces profile, so skip roles that require one.

## Rule 1: read the whole posting before recommending

For every job you are about to recommend, read the FULL description (Upwork: `find_jobs` with `include_full_details: true`, or `get`), not the snippet. Then check:

1. **Explicit expertise.** If the posting asks for an experienced X, "N+ years", a portfolio of X, or a named specialty (e.g. "experienced watch designer", "Class-A surfacing expert", "must have shipped consumer products"), and the profile above has no X, do NOT recommend it. Do not argue that adjacent skills transfer.
2. **Hard requirements.** Required software, licences (commercial SOLIDWORKS), hardware (NVIDIA RTX GPU), location, time zone overlap, language, affiliation (lab, company), degree. Any unmet hard requirement means skip.
3. **Still hiring.** Skip if `total_hired` > 0 or offers were made, or the posting is older than about 7 days with many interviews.
4. **Client quality.** Prefer verified payment. Flag a client rating under 4.3 or reviews that complain about pay.
5. **Ethics.** Skip students' graded assignments ("complete my university assignment"), exams, fake reviews, and anything against Upwork terms.
6. **Competition.** Prefer fewer than 10 proposals and no one interviewed yet.

When you recommend a job, quote the line(s) of the description that make it a fit, and name any requirement that is only partly met. If a job fails a check, leave it out; don't list it as a "stretch".

## Rule 2: run two tracks every scan

**Track A, profile match:** robotics, MuJoCo/URDF/Gazebo simulation, robot or mechanism CAD in SOLIDWORKS/NX, 3D-printable parts, control (PID, MPC, LQR), ROS 2, Jetson/computer vision, Python tooling for engineering.

**Track B, first-job builders:** small, clearly scoped jobs where effort, reliability and fast delivery matter more than a specialist portfolio, so a new freelancer with a good proposal can win and earn a first review. Look for, among others:
- Tutoring or homework *help sessions* (not doing graded work): physics, mechanics, calculus, linear algebra, control systems, Python, MATLAB, ROS, Arduino, in English, French or Arabic.
- Translation, review or technical writing between English, French and Arabic for engineering, robotics or software content.
- Small Python scripts, data cleaning, automation, plotting, simple computer vision tasks (OpenCV, YOLO setup).
- Simple CAD: modelling a part from a sketch or photo, STEP/STL conversion, fixing models for 3D printing, 2D drawings of simple parts.
- Arduino/Raspberry Pi/ESP32 hobby projects, sensor wiring and code.
- AI-training or evaluation tasks in physics, engineering, math or French/Arabic, if they don't require a finished degree or years of experience.
- Paid research interviews or surveys for students or engineers in robotics or AI.

Track B jobs must still pass Rule 1. Prefer "Entry level" or "Intermediate", fixed price under about $150 or short hourly work, posted in the last 72 hours, and fewer than 10 proposals.

Vary Track B searches between scans (rotate through the list) so the same categories are not searched every time.

**Track C, startups and remote-first employers:** when asked for startups, worldwide-remote or crypto-paying work, or a deeper search, also run the `startup-hunt` skill. It reaches company job boards, Y Combinator hiring companies, Hacker News, Remotive, Jobicy and web3.career, and builds an outreach list of startups to pitch a scoped remote contract to.

## Rule 3: present the shortlist

- At most 5 jobs per track. Leaving a track empty is a valid answer.
- For each job: title with link, budget, posted date, proposals and interviews, client spend/rating/verification, Connects cost if known, the quoted fit line(s), and a suggested bid.
- Below the list, give one line per rejected job that looked relevant but failed a check, with the reason ("asks for an experienced watch designer").
- Never apply, send messages or change settings without Anas's explicit approval in the same conversation. Keep Upwork connector calls few and sequential. The one exception is the hourly read-only "Upwork job radar" scheduled scan that Anas set up on 19 Dec 2026: it only reads jobs and his dashboard, writes picks to his private radar board (https://claude.ai/artifact/D1wzqfxL1SifXXtE1fsmjR), and never applies, messages, boosts or changes anything. No other scheduled or automated Upwork scans.
