# Chapter 2 design: Literature Review

Status: design v3, after the structure review, the targeted search of 1 Nov 2026, and the seven PDFs supplied after it. The first full draft of the chapter is in `thesis/chapters/chapter2.tex`, reviewed and corrected on 1 Nov 2026. Where the chapter and this design differ, the chapter is current.

Files in this folder:
- this design;
- the search record of 1 Nov: [`search_2026-11-01.md`](search_2026-11-01.md);
- five synthesis notes, one per family:
  - [`F1_swingup_limits.md`](F1_swingup_limits.md);
  - [`F2_swingup_controllers.md`](F2_swingup_controllers.md);
  - [`F3_mppi_rollout_model.md`](F3_mppi_rollout_model.md);
  - [`F4_robust_mppi_nominal_rollouts.md`](F4_robust_mppi_nominal_rollouts.md);
  - [`F5_mppi_estimate_in_rollouts.md`](F5_mppi_estimate_in_rollouts.md);
- the claim log [`claim_log.md`](claim_log.md). Claim IDs (S, N, D) below refer to it.

## 1. The question the chapter answers

Which model errors limit the swing-up of an arm with a passive joint, and how have swing-up controllers and robust or adaptive MPPI variants handled model error? Which combinations have been evaluated, in particular on a remotely driven Acrobot?

## 2. Scope and search, to be stated in Section 2.1

- **Search 1, 12 Oct 2026** (`../adaptive_robust_mppi_systematic_review.md`):
  - OpenAlex, 31 queries, 285 unique records; Crossref for the DOIs; arXiv PDFs.
  - Four query phases: parameter estimation inside MPPI; robust, tube, CVaR, and shield MPPI; sampling-based MPC with parameter estimation; MPPI and NMPC on the Acrobot and Pendubot, and MPC of belt drives.
- **Search 2, 1 Nov 2026** ([`search_2026-11-01.md`](search_2026-11-01.md)):
  - OpenAlex title-and-abstract search, 12 queries, 159 unique records; arXiv API, 4 queries, 24 unique records.
  - Two topics: sampling-based MPC on pendulum-type plants, and robust or adaptive Acrobot and Pendubot swing-up outside predictive control.
  - 44 candidates screened by abstract: 5 read and included, 1 read and excluded, 15 listed as "needs PDF". Seven of the 15 were then supplied and read in full, and all seven are included.
- **Not available:** IEEE Xplore, Scopus, Web of Science, Google Scholar. No citation snowballing from the papers added on 1 Nov.
- **Inclusion:**
  - MPPI or sampling-based MPC with a stated model-error or uncertainty mechanism and a baseline;
  - swing-up of arms with a passive joint, when the paper reports a robustness measure, a hardware result, or a mechanism for model error;
  - every paper found on the remotely driven Acrobot;
  - the direct-drive benchmark platform and its competition reports.
- **Set:** 35 entries in `thesis/ref.bib`. All their PDFs are in `docs/literature-pdfs/`, and the evidence rows were checked against them on 1 Nov 2026.
- **Time window:** MPPI 2017–2026; swing-up control 1995–2026.

## 3. How the structure changed

| Version | Organizing principle | Why it changed |
|---|---|---|
| v1 | The six taxonomy groups G0–G5, method first: MPPI, robust, adaptive, plants, gap. | "Robust" and "adaptive" in titles do not mark the split that matters, and the plant evidence came too late to judge the MPPI papers. |
| v2 | Problem first; the MPPI papers regrouped by where the model error is handled; L1-MPPI moved to the nominal-rollout group. You chose this order on 1 Nov. | The targeted search found a robust and adaptive swing-up line outside predictive control, and hardware swing-ups by sampling-based MPC, which v2 had no place for. |
| v3 | As v2, but the swing-up section has two families: what limits swing-up (F1) and how controllers have handled the error (F2). The gap is restated for predictive, sampling-based control. | Final for drafting, pending the priority-1 PDFs in Section 10. |

The number of sections stays at six. The regrouping, from the taxonomy groups to the families:

| Taxonomy group | Family | Section |
|---|---|---|
| G5, limits: Spong, Wiebe 2024, Burchard, and the friction findings | F1 | 2.2.1 |
| G5, controllers: Xin 2005 and 2012, the NMPC papers, VIMPPI as a swing-up result | F2 | 2.2.2 |
| New: Wiebe 2025, Franco, Moran-MacDonald | F1 and F2 | 2.2 |
| G0, with VIMPPI's integrator result and the nominal baselines | F3 | 2.3 |
| G1, G4, and L1-MPPI from G2; new: Yoon and Kim 2026 (two papers) | F4 | 2.4 |
| G3 | F5 | 2.5 |

## 4. What the synthesis found

These are the findings that decide the structure. Details and strength are in the family notes.

1. **Friction is the error swing-up tolerates least.**
   - Delay and noise come next, and the Acrobot is harder than the Pendubot. Eleven papers from at least seven groups agree, in simulation and on hardware.
   - Where the friction sits depends on the mechanism. At a passive joint it cannot be compensated directly, and compensating only where the motor acts leaves an offset.
   
   (F1; S31–S36, S39, S50–S52, S61, S63; N26)
2. **Robustness measured in simulation did not predict hardware success on the Acrobot.** The controller whose model was learned from hardware data won. (F1, F2; S48, S49; N23)
3. **Swing-up controllers have handled the error in three ways:**
   - a hand-set margin or assist;
   - an online estimate inside a compensation law, on hardware Pendubots and on an Acrobot with a belt at the elbow;
   - a model identified or learned before the run and kept fixed, which includes the predictive controllers, with an assist on the direct-drive Acrobot.
   
   The compensation laws estimate the error but do not plan. The predictive controllers plan but keep their model fixed. None found plans with an explicit, updatable representation of the error on an arm. (F2; S37, S40–S42, S51, S55, S57–S65; N21)
4. **MPPI's outcome is set by its rollout model.**
   - The optimizer accepts any forward model.
   - On hardware pendulums, both the model's accuracy and its cost per step decided the result. One controller handed balance to an LQR because of its sample budget and unmodeled effects.
   
   (F3; S1–S5, S57, S59)
5. **Robust MPPI that keeps the nominal model buys a safety margin on vehicles.** Its guarantees belong to feedback that acts through the actuators. L1 compensates only the matched part, and passive-joint friction is unmatched. "Adaptive" in these titles means adapting the optimizer. (F4; S8–S19, S53, S54; N25)
6. **MPPI with an estimate in its rollouts:**
   - the representation must fit the error;
   - an updated belief beat a fixed prior for constant parameters;
   - learning needs excitation, and the upright position is uninformative;
   - hardware trials are few, and timing is reported only on desktop GPUs.
   
   (F5; S20–S29)
7. **"Underactuated" alone is not the gap.** Robust MPPI has run on quadrotors, a legged robot, and cars. Robust swing-up exists outside predictive control. The gap is their intersection on an arm with a passive joint, and the remotely driven Acrobot in particular. (N1, N21, S46)

## 5. Structure (v3)

The order is: the problem, then what controllers for this problem do, then MPPI, then the MPPI variants sorted by where the error is handled, then the gap. Each section title is the question it answers. Each section ends with a synthesis sentence and a "so what for this thesis" sentence. The last section is the only gap section.

**2.1. How was the literature found, and how is the chapter organized?**
- **Papers:** none.
- **Must conclude:**
  - the two searches and the inclusion rule;
  - their limits: no IEEE Xplore or Scopus, no snowballing from the 1 Nov papers, abstract screening;
  - the organizing principle: problem first, then the MPPI variants by where the error is handled.
- **Claims:** S46, S56.

**2.2. What limits the swing-up of an arm with a passive joint, and how have controllers handled it?**

*2.2.1. Which errors limit swing-up?* (F1)
- **Papers:**
  - Spong; Wiebe 2024 and 2025;
  - Burchard, Karydakis, Li;
  - Xin 2005 and 2012;
  - Moran-MacDonald; Franco.
  
  VIMPPI appears only in the Acrobot-versus-Pendubot table.
- **Must conclude:**
  - the Acrobot is the harder configuration;
  - passive-joint friction is the least tolerated error, then delay and noise;
  - robustness in simulation did not predict hardware success;
  - this community has its own robustness protocol.
- **Claims:** S30–S36, S39, S43, S48–S52.

*2.2.2. How have swing-up controllers handled the error?* (F2)
- **Papers:**
  - Xin 2005 and 2012, Moran-MacDonald, Spong;
  - Franco;
  - Li, Wiebe 2024;
  - Wiebe 2025 (MC-PILCO, HistorySAC);
  - Karydakis, Burchard, VIMPPI.
  
  The abstract-only papers are mentioned only as search results (D14).
- **Must conclude:**
  - the three ways of handling the error;
  - robust and adaptive designs exist outside predictive control;
  - predictive controllers swung up the direct-drive Acrobot with a fixed model and an assist;
  - the remotely driven Acrobot has an energy law with a tuned excess, and nothing found estimates the error online.
- **Claims:** S37, S38, S40–S42, S44, S45, S51, S55, S56.

**2.3. How does MPPI depend on its rollout model?** (F3)
- **Papers:** Williams 2017 (JGCD), 2017 (ICRA), and 2018 (T-RO); VIMPPI; the nominal baselines of Vahs and Jung.
- **Must conclude:** the model, including its integrator, decides success. MPPI has swung up the double pendulum in simulation only.
- **Claims:** S1–S7, S41.

**2.4. What do robust MPPI variants achieve while keeping the nominal model?** (F4)
- **Papers:**
  - 2.4.1, cost and sampler: Yin CVaR, Yoon 2023, Yoon and Kim 2026 (both), Trevisan;
  - 2.4.2, feedback and filters on the command: Gandhi, Balci, Yin Shield, Pravitra.
- **Must conclude:**
  - fewer collisions on vehicles, at some cost in speed;
  - the guarantees are tied to feedback that acts through the actuators;
  - L1 compensates only matched error, and passive-joint friction is unmatched;
  - "adaptive" here means the optimizer, not the model;
  - none of these methods was tested on an arm with a passive joint.
- **Claims:** S8–S19, S53, S54.

**2.5. What changes when an estimate of the error enters the rollouts?** (F5)
- **Papers:** Zhang; Hou; Du, with Williams ICRA as precursor; Jung; Vahs. Ordered from disturbance, to learned or identified model, to selected model, to parameter belief.
- **Must conclude:**
  - the representation must fit the error;
  - an updated belief beat a fixed prior for constant parameters;
  - learning needs excitation, and the upright position is uninformative;
  - hardware evidence is thin, and timing comes from desktop GPUs only;
  - none of these methods was tested on an arm with a passive joint.
- **Claims:** S20–S29.

**2.6. What has been tested where, and what remains open?**
- **Papers:** all.
- **Must conclude:** the two comparison tables (Section 6), the gap (Section 7), and the bridge to the research questions (Section 8).
- **Claims:** S46, S47, S56.

## 6. The two comparison tables of Section 2.6

- **Table 2.1, MPPI variants.** Columns:
  - method and key;
  - where the change acts: cost or sampler, command, or rollouts;
  - error represented;
  - plant and task, and whether the plant has a passive joint;
  - platform and number of trials;
  - baseline;
  - result with its conditions.
- **Table 2.2, swing-up evidence.** Columns:
  - paper and controller;
  - configuration (Acrobot or Pendubot; direct, servo, or belt drive);
  - how the error is handled: margin, compensation law, fitted model, learned model, or fixed-model predictive control;
  - platform and number of trials;
  - robustness categories tested;
  - compensation used on hardware.
- **Optional figure:** a redraw of `literature_taxonomy_groups.jpg` sorted by the v3 families.

## 7. Gap sentence (v3)

**Chapter 2 version (precise):** To the author's knowledge, the searches described in Section 2.1 found no evaluation of a robust or adaptive MPPI variant on the swing-up of an arm with a passive joint. Such variants have been evaluated on vehicles, multirotors, and legged robots. For swing-up, robust and adaptive designs exist outside predictive control, and predictive controllers have swung up the direct-drive Acrobot with a fixed model and a hand-set torque at the passive joint. For the remotely driven Acrobot, the searches found no predictive swing-up controller and none that estimates the model error online; its hardware swing-up used an energy law with a hand-tuned energy excess.

**Chapter 1 version (no method or parameter named):** Robust and adaptive variants of MPPI have been demonstrated on vehicles, multirotors, and legged robots, and robust swing-up controllers exist for underactuated arms. To the author's knowledge, the two have not been combined: no robust sampling-based predictive controller has been evaluated on the swing-up of an arm with a passive joint. This thesis tests robust MPPI on a belt-driven Acrobot.

## 8. Bridge to the research questions in the proposal

| Research question in the proposal | What the literature answers | What it leaves open |
|---|---|---|
| 1. Does the controller fit the 20 ms period on the Jetson? | Desktop and laptop GPU timings (S29). One embedded board: a dSPACE DS1104 sampled 40 trajectories every 75 ms, enough for a Furuta swing-up, but balance needed an LQR (S57). On an RTX 5090, rollout models slower than the 1/60 s step failed (S59). | Any timing on a Jetson, and on an Acrobot. |
| 2. Does scoring with the parameter uncertainty beat one fixed model? | Nominal MPPI degrades under parameter mismatch (S4). Nominal-rollout robust variants trade speed for safety on vehicles (S9–S13, S53). | Any arm with a passive joint, and which error to represent. |
| 3. Does updating the uncertainty beat keeping it fixed? | For a constant payload length on a quadrotor, updating won (S22, S23). Outside MPC, online friction estimation helped an Acrobot in simulation (S51). | Swing-up with MPPI, and the excitation problem at the upright (S25). |

The review suggests, without deciding, that questions 2 and 3 may be better phrased by where the error is represented than by "parameter uncertainty": nominal rollouts with a margin, or an estimate inside the rollouts. Revisit after Chapter 2 is drafted.

## 9. What the review suggests for choosing benchmarks

This is not literature-review text, and Chapter 3 decides. It is written here so that the decision starts from the evidence.

1. **Measure before choosing:** on the rig, measure friction at the passive shoulder, the delay from command to joint, and the torque scale (S32–S39, S51; D6, D7).
2. **Baselines the literature makes necessary:**
   - nominal MPPI with one remote-drive model (S1–S5);
   - Xin's energy law with a tuned energy excess, the hardware result on this mechanism (S45).
3. **One representative per place where the error is handled:** a variant that keeps the nominal model (Section 2.4) and a variant that carries an estimate in its rollouts (Section 2.5). The form of the estimate should follow the measured error (S21, S22).
4. **Evaluation:**
   - Wiebe's robustness categories in simulation, as screening only (S43, N23);
   - then hardware trials with a fixed count, at least the 10 per controller of the competition, with every failure kept (S47, S48).
5. **Model check:** compare the rollout model with recorded hardware trajectories before the comparison (S49, S55).
6. **Excitation:** check it before trusting an online update during the balance phase (S25, S26).

## 10. PDFs

The seven priority PDFs were supplied on 1 Nov 2026 and read in full. Their evidence blocks are in `evidence_rows.md`, under these keys:

- `homburger2022furuta`;
- `eom2015pendubot`, `wei2022pendubot`;
- `horibe2019acrobot`;
- `nambu2026msdpinn`;
- `nakatani2019mcmpc`;
- `xin2001robust`.

The remaining "needs PDF" rows of [`search_2026-11-01.md`](search_2026-11-01.md) are optional. Until read, they may be mentioned only as search results (D14).

## Superseded files

- `G0_…`, `G1_G4_…`, `G2_G3_…`, `G5_…` in this folder (first pass, 1 Nov): replaced by the five F notes, which contain their content.
- `paper-cards/00_synthesis_robust_adaptive.md` (28 Oct): the taxonomy and the "occupied vs open" table.
- `research_decision_memo.md` and Sections 12–21 of `adaptive_robust_mppi_systematic_review.md` (12 Oct): an earlier thesis decision (Option B), not the conclusion of the review.
- `robust_adaptive_mppi_for_hardware.md` (12 Oct): written from abstracts. It contains N3.
