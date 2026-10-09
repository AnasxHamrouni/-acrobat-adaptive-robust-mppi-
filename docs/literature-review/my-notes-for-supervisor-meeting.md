# My Notes for the Supervisor Meeting (not for sharing)

8 October 2026. Send `supervisor-report.pdf` and the reference sheet. This file is the review of my draft, the meeting script, and the things I should not claim.

## 1. Bottom line

- The draft's direction holds: model selection first, MPPI as the test vehicle. The final report keeps it.
- Three things had to change before sharing:
  - A missing 2012 paper already built a belt-driven Acrobot and swung it up on hardware [3].
  - A missing 2026 preprint already does online parameter learning inside robust MPPI [13]. That overlaps the draft's "uncertainty contraction" claim.
  - The draft's first-choice title promised "robust predictive control", which is both published and not yet built.
- Because the motor is on the chassis, the rig is a **remotely driven Acrobot**, the mechanism of [3]. That makes [3] the classical baseline. It also means the repo's planner and MuJoCo model apply the torque to the wrong coordinate. Section 3 below explains this.
- The report is shorter than the draft. About half of the experiment detail moved into this file.

## 2. What changed from the draft, and why

| Draft said | Problem | Final report |
|---|---|---|
| Footnotes 1–2 linked arXiv monthly listing pages | They are not the papers | Direct DOI or arXiv link for all 19 references |
| No Xin & Yamasaki 2012 | A belt-driven Acrobot with hardware swing-up exists (motor on the fixed base) | Added as [3]. Gap narrowed to the actuator-channel model a predictive controller needs |
| No Vahs et al. 2026 | Online parameter learning inside robust MPPI is published (Crazyflie) | Added as [13]. Adaptation moved to the paper extension |
| No Li 2026, Karydakis 2026, Spong 1995, Wiebe 2025 | These are the strongest evidence for the gap and for the baseline | Added as [7], [8], [2], [5] |
| Claim: "identifiability-aware uncertainty contraction improves scenario MPPI under a fixed real-time budget" | Overlaps [11, 13] and depends on adaptation working | Thesis claim is model selection judged by swing-up. Adaptation only for parameters that pass the identifiability test |
| Title: "Control-Oriented Identification and Robust Predictive Control of a Belt-Driven Underactuated Double Pendulum" | "Robust" commits to an occupied and unbuilt part | "Control-Oriented Model Selection of the Actuator Channel for Swing-Up of a Belt-Driven Acrobot" |
| "Potentially long command latency"; "55–110 ms provisional budget" | The 55 ms came from a 20 Hz logger, position mode, unmounted | Reported as a logger bound, not a channel measurement |
| RQ1 assumes the torque-mode channel exists | 0xA1 torque mode is unconfirmed on the MS12025 | Phase 0 keeps the torque-mode probe. The risk and the speed-loop fallback are left out of the report and kept in these notes |
| "Bring the external encoders into synchronized logging" | Encoders are on the Pi, the motor is on the Jetson, and there is no shared clock | Named explicitly as a Phase 0 gate |
| Phase 2 called "nested models" | Lag and backlash are not nested inside the friction chain | "Candidate model ladder" |
| Phase 4: seven controllers, 20–30 hardware trials each | 140–210 hardware trials plus resets | Three on hardware; the rest in simulation or the extension |
| Phase 5: 192–1536 sequences × 1–9 plants | Up to 13,824 rollouts per 20 ms is not plausible on the Jetson CPU, and the GPU kernel is not written | Paper extension |
| Energy shaping is "the mandatory baseline" | It is not implemented in the repo yet | Listed under "not done" and in Phase 2 |
| Gandhi title truncated; Pinneri "CoRL/PMLR, 2021" | Minor | Full title; "CoRL 2020, PMLR 155 (2021)" |
| "RealAIGym platform" for the Wiebe hardware | RealAIGym is the project; the hardware is the dual-purpose double pendulum | Named precisely |
| Passive friction results not mentioned | Real progress, with held-out validation | Added to the status section |
| Rig treated as a standard Acrobot, Spong as the baseline | Motor on the chassis makes it a remotely driven Acrobot; Spong's laws assume a motor at the elbow | Mechanism named; [3] is the baseline; model fix listed under "not done" and in Phase 1 |
| Phase durations in the plan | Not agreed with the supervisor yet | Removed |
| "Most of my original proposal is already published" | Adaptive robust MPPI was the supervisor's suggested topic, not mine | "Most building blocks of the initial topic are already published", plus narrowing within that topic |
| "Recommended" title | I am suggesting, not recommending, to my supervisor | "Suggested title", "Suggestion 1–3", "Suggested thesis direction" |

## 3. What the chassis-mounted motor means

**Why it is a different robot.** A belt from a chassis-mounted motor can only reach the elbow if the drive pulley, or an intermediate pulley, sits on the shoulder axis. With a 1:1 belt, the motor angle then equals link 2's angle relative to the chassis, which is \(q_1 + q_2\), not the elbow angle \(q_2\). The motor's power is \(\tau(\dot q_1 + \dot q_2)\), so in the relative joint angles the input vector is \(B = [1, 1]\) instead of the directly driven \(B = [0, 1]\). The shoulder is still unpowered, and the motor's reaction torque goes into the chassis.

**Hand check, power off.** Hold the motor pulley still and swing link 1. If link 2 keeps pointing the same way relative to the chassis while the elbow angle changes, the motor drives \(q_1 + q_2\).

**What it changes in the repo** (not edited yet):

- `src/acrobat/dynamics.py` uses `B = [0, 1]`, and `sim/acrobat.xml` puts the motor on the `elbow` joint. Both model a directly driven Acrobot, so every MPPI simulation so far has been of a different robot. In MuJoCo the fix is a fixed tendon with coefficients 1 on `shoulder` and 1 on `elbow`, with the motor acting on that tendon.
- Motor rotor and pulley inertia, plus motor and belt drag, act on \(q_1 + q_2\). That adds terms to both rows of the mass matrix and of the friction model. The 26 September passive fit used separate damping on \(\dot q_1\) and \(\dot q_2\), so it cannot represent the motor-drag part. That may explain some of the elbow replay error; it is not established.
- The motor encoder reads \(q_1 + q_2\), not the elbow angle. Any belt backlash or compliance test must compare it with the sum of the two Orbis angles.
- Spong's controllers [1, 2] assume the torque acts on \(q_2\). Use [3]'s controller, which was designed for this mechanism, as the classical baseline.
- Torque limits, delay, and the identification ideas carry over unchanged.

**What it changes in the literature position.** [3] now covers the same mechanism, so "belt-driven Acrobot hardware" and "energy swing-up on it" are taken. In exchange, every MPPI, nonlinear MPC, and identification paper found [6–8, 10] uses directly driven Acrobots. Judged by title, none of the 61 works citing [3] is a predictive controller for a remotely driven Acrobot. The closest is Horibe & Sakamoto, IEEE TCST 2019: optimal feedback from the stable-manifold method on a hardware Acrobot, whose abstract does not say how it is driven. It is in the sheet as C7.

## 4. Reference errors found and fixed

These were wrong in the dashboard database too. I fixed them there as well.

- **Yin et al., ICRA 2023 (CVaR-MPPI).** Authors are Ji Yin, Zhiyuan Zhang, and Panagiotis Tsiotras (Crossref). The old list with Karl Berntorp was wrong.
- **Gautier & Khalil 1992.** M. Gautier, not "P. Gautier".
- **Sacks & Boots, CoRL 2022.** Jacob Sacks and Byron Boots, not "Hannah Sacks".
- **Williams et al., ICRA 2017.** Second author is Nolan Wagener, not Nathan. DOI 10.1109/ICRA.2017.7989202.
- **Koller et al., CDC 2018.** DOI 10.1109/CDC.2018.8619572.
- **Wiebe et al., RAM.** Print issue June 2024, vol. 31, no. 2, pp. 113–124. The 2023 in Google Scholar and OpenAlex is the early-access year. Cite as 2024.
- **Léchappé et al. 2018.** Crossref spells the second author "J. De Léon". Check the accent on the PDF before the thesis bibliography is frozen.

## 5. Meeting script (about 15 minutes)

1. **Opening, 30 s.** "I finished the literature review on the topic you suggested. Short version: the building blocks, robust and adaptive MPPI and MPPI on the Acrobot, are already published. I'd like to suggest narrowing it to what our rig has that the benchmarks don't, which is the belt-driven actuator channel." The topic was his, so frame this as narrowing it, not replacing it.
2. **Section 2 table, 2 min.** Let him react to the "Published" rows.
3. **The gap, 2 min.** Use [7] and [8]: strong NMPC, and the Acrobot still fails on friction, parameters, and safety stops. Then [3]: it has our mechanism, a remotely driven Acrobot, but uses classical energy control and never characterizes the channel. All the predictive-control work is on directly driven Acrobots.
4. **Claim, three RQs, title, 3 min.**
5. **Status, 2 min.** Say plainly that the simulation model applies the torque at the elbow and has to be corrected for the chassis-mounted motor. Torque mode is not in the report. If he asks, it is the Phase 0 probe, and the fallback is in Section 6 below.
6. **Section 7 points, 5 min.** Write his answers down.
7. **Close.** Agree the exact title wording for registration and a date for the Phase 0 check-in.

## 6. Likely pushback and short answers

- **"Is model selection enough for a bachelor thesis?"** It includes hardware measurement, an identified model with held-out validation, two MPPI variants and a classical baseline on hardware, and trial statistics. The novelty is empirical, about what matters on this kind of drive, not a new algorithm. Ask him directly whether that meets the bar.
- **"System identification is routine."** The method is [15, 16]; the question is not. [7] did careful identification on a quasi-direct drive and still had Acrobot failures. Here the test is closed-loop swing-up, not fit error.
- **"Why MPPI and not NMPC?"** MPPI is already implemented. It takes a delay buffer and non-smooth friction or backlash without gradients. The NMPC papers [6–8] are the comparison context.
- **"Why not adaptive robust MPPI, as in the proposal?"** [11–13] occupy it. Adaptation only makes sense for parameters that RQ2 shows are identifiable, so it comes after RQ2.
- **"What if the delay is tiny?"** Then a fixed delay buffer is enough and the result centres on torque scale and friction. It is still a model-selection answer.
- **"What if torque mode doesn't work?"** That is Gate 0. Fallback: the motor's speed loop becomes the channel.
- **"Are 20 trials enough?"** With 18 of 20 successes the 95% Wilson interval is about 70–97%, so only large differences will show. Go to 30 if reset time allows.
- **"Isn't your robot just Xin's remotely driven Acrobot?"** Yes, the same mechanism class, and that is why [3] is the baseline. The difference is the question. [3] is classical energy control with no actuator-channel study. Every MPPI, NMPC, and identification paper found uses directly driven Acrobots.
- **"Why did your MPPI simulations assume a motor at the elbow?"** The model was written for a standard Acrobot. Correcting it is part of Phase 1: the input vector, plus motor inertia and drag on \(q_1 + q_2\).
- **"What is the paper?"** The prediction-error budget plus the open dataset, with adaptation only if identifiability holds. The venue is his call.

## 7. Every draft title, assessed

| Title | Verdict |
|---|---|
| Control-Oriented Identification and Robust Predictive Control of a Belt-Driven Underactuated Double Pendulum (draft's first choice) | Drop "robust". "Acrobot" is more precise than "double pendulum"; keep "underactuated double pendulum" in the abstract and keywords so benchmark readers find it |
| Identification-Aware Scenario MPPI for a Delayed Belt-Driven Acrobot | Presumes that delay matters and that scenario MPPI works. Only after Phase 1 |
| Model Selection and Adaptive Sampling-Based Control of an Underactuated Belt-Driven Mechanism | "Adaptive" commits to adaptation |
| Experimental Analysis of Actuator Delay, Friction and Transmission Uncertainty in Acrobot Swing-Up | Safe fallback, but reads as measurement-only |
| Fixed-Budget Robust MPPI for an Underactuated Mechanism with Uncertain Actuator Dynamics | Occupied, and needs the GPU kernel |
| From Rigid-Body Model to Hardware: Mismatch Attribution and Predictive Control of a Belt-Driven Acrobot | Good later paper title; it matches the error budget |
| **Control-Oriented Model Selection of the Actuator Channel for Swing-Up of a Belt-Driven Acrobot** | Suggestion 1 in the report. True for any outcome |
| …of a Remotely Driven Acrobot (same titles, Xin's term) | Links the work to [3] and the established name. "Belt-driven" is clearer to readers outside that line of work. Let the supervisor choose |

## 8. Things not to say

- "First MPPI Acrobot", "first belt-driven Acrobot", or "first open platform".
- "Our motor has a 55 ms delay."
- "Robust" or "adaptive" as if achieved.
- "GPU MPPI on the Jetson." MPPI runs in simulation on the CPU. Real-time timing on the Jetson is not measured, and the GPU kernel is not written.
- "Nobody has studied this." Say "In the papers I reviewed, I did not find…".
- "MPPI swings it up in simulation." Those simulations put the torque on the elbow joint, which is not this robot.

## 9. Gates and what each outcome means

| Gate | If it passes | If it fails |
|---|---|---|
| Hand check: link 2 holds its direction when the motor pulley is held and link 1 swings | Remotely driven input, \(B = [1, 1]\) | Belt layout differs from what I assumed; re-derive the input map before modelling |
| Torque probe returns `iq_feedback_present` | Torque-mode channel; plan as written | Speed loop becomes the channel; discuss an actuator change |
| Encoder log at ≥500 Hz with per-sample timestamps | Delay measurable to about 2 ms | Delay resolution limited by the logger; RQ1 weakens |
| Pi–Jetson time alignment | Command and joint data on one clock | Read the encoders from the Jetson, or add a hardware sync pulse |
| Held-out prediction | Selected model beats the rigid model | Result: the rigid model suffices; shift weight to the error budget |
| Identifiability across days | Parameters repeat | Use a static robust set instead of adaptation; still a result |
| Hardware trials | ≥20 per controller | If resets are slow, drop to two controllers and keep 20 trials each |

## 10. Reading the citation numbers

- Most snapshots are from 6 October 2026. Xin & Yamasaki and the context papers are OpenAlex-only, from 8 October.
- Sources disagree. IEEE Xplore and Google Scholar count more; OpenAlex lags on new work.
- Wiebe 2024 has Google Scholar 30, Semantic Scholar 27, OpenAlex 16, IEEE Xplore 41. It is cited as infrastructure. Four of the 15 citing works OpenAlex lists are from the same group.
- The 2025–26 preprints show 0–6. Low counts there mean "new", not "irrelevant".
- Counts are in the sheet, not in the supervisor report.

## 11. Before the thesis bibliography is frozen

- Check the Léchappé second-author accent on the PDF.
- Watch for journal versions of the preprints [5–8, 10, 13] and cite those once they exist.
- Re-pull citation counts on submission day if I quote any.
- Read [3] in full now, not just the abstract: it is the baseline controller and the same mechanism. Its companions are in the sheet by title only: Xin & Liu's 2014 book, which has separate "Directly Driven Acrobot" and "Remotely Driven Acrobot" chapters, and Liu & Xin 2015. Read them before citing.

## 12. Files

- `supervisor-report.pdf` is the one to send. `supervisor-report.html` makes a Google Doc: open it in a browser, select all, and paste into a new Google Doc. Tables and links survive.
- `literature-references.xlsx`: upload to Google Drive and choose *Open with Google Sheets*. It has three tabs: References, Novelty map, About. The `.csv` is a single-tab fallback for *File → Import*.
- `build.py` regenerates the PDF, HTML, and sheet after edits to the Markdown or the reference rows.
- None of this is committed. If the GitHub repo is public, keep this notes file out of commits.
