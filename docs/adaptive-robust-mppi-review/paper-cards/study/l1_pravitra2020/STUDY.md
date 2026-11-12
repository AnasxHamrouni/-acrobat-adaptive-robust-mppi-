# Deep study: L1-MPPI (Pravitra et al., 2020)

**Cite:** Pravitra, Ackerman, Cao, Hovakimyan, Theodorou. *L1-Adaptive MPPI Architecture for Robust and Agile Control of Multirotors.* IROS 2020. arXiv:2004.00152  
**PDF:** `docs/literature-pdfs/pravitra2020l1.pdf` · Zotero `EACZ3ZX6`  
**Our figure:** [`../../compare_l1_vs_nominal.jpg`](../../compare_l1_vs_nominal.jpg)  
**Paper card:** [`../../03_pravitra2020_l1_mppi.md`](../../03_pravitra2020_l1_mppi.md)

---

## 1. How to use our compare figure first (2 minutes)

Open `compare_l1_vs_nominal.jpg`.

| Side | Meaning |
|------|---------|
| **Left (teal)** | Williams MPPI: sample → roll out \(f_{\mathrm{nom}}\) → cost → weight → apply |
| **Right** | Same planning loop; purple = **only** the add-on after \(\bar u\) is computed |
| **Equation** | \(u_k\) vs \(u_{\mathrm{base}}+u_{L1}(\hat\zeta,\hat\xi)\) |

**One-sentence interpretation:** MPPI still *believes* the nominal model in every rollout; L1 tries to make the *real* quadrotor behave like that nominal model.

If that clicks, the paper’s Fig. 1–2 are the same idea with more boxes (baseline geometric + L1).

---

## 2. What to read in the PDF (priority order)

| Priority | Where | Why |
|----------|--------|-----|
| ★★★ | **Abstract** | Whole claim in one paragraph |
| ★★★ | **§II Architecture** + **Fig. 1, Fig. 2** | Three blocks: MPPI · baseline · L1 |
| ★★☆ | **§VI L1 Adaptive Augmentation** (esp. predictor = nominal MPPI dynamics, control law + filter \(C(s)\)) | What “L1” actually does |
| ★★★ | **§VII Results** + **Fig. 6** + **Table II** | Evidence |
| ★★☆ | **§VIII Conclusion** | Their own takeaway + future flight test |
| ★☆☆ | §III–V dynamics / geometric baseline | Skim unless you need multirotor equations |

Skip deep hunting through all L1 theory refs unless you implement L1 on the arm.

---

## 3. Paper figures — what each is telling you

### Fig. 1 — Overall architecture
**Look for:** three cascaded pieces.  
**Interpretation:** MPPI = high-level nonlinear MPC (GPU, ~50 Hz) producing a feedforward plan. Baseline geometric/PD corrects attitude from position/velocity error. **L1** sits as augmentation so mismatch between *MPPI’s nominal plant* and *truth* is compensated.  
**Link to our figure:** Our purple block = L1 (+ baseline) on the **execution path**; Fig. 1 draws that stack explicitly.

### Fig. 2 — Detailed architecture
**Look for:** signal flow into L1 (state predictor, \(\hat\sigma\), filtered \(u_{L1}\)).  
**Interpretation:** They deliberately set the **L1 state predictor equal to the same nominal dynamics MPPI uses**. So L1’s job is: “make reality track the model MPPI planned with.”  
**Study question:** Is anything from L1 fed *back into* the next MPPI rollouts? **No** — that’s the key architectural choice (≠ DA / Vahs).

### Fig. 3 — FlightGoggles environment
Context only: photorealistic racing sim, known gates, perfect state (their assumption).

### Fig. 4 — Air corridor cost map
Shows MPPI’s **non-smooth / map-based** cost (corridor + gates + speed). This is why they like MPPI: complex costs without gradients. L1 is meant to protect that planner under model error.

### Fig. 5 — Ground station visualization
Qualitative “one run” picture — useful vibe, not the main evidence.

### Fig. 6 — Average lap time
**Main performance plot.** Bars only appear if **all 15 runs** of that case succeed.  
**Interpretation:** When both modes succeed, L1 tends to **reduce lap time**. When baseline fails entirely, there is no bar for “L1 off” — see Table II.

### Table II — Success / failure (read with Fig. 6)
Cases (paper §VII-B):

| Case | What they broke | L1 off | L1 on |
|------|-----------------|--------|-------|
| 1 | Known model (unmodeled drag still present) | success | success |
| 2 | Mass **+50%** | **fail** | success |
| 3 | Inertia **+100%** all axes | success | success |
| 4 | Constant nose-up moment 0.1 Nm (CG-like) | **fail** | success |
| 5 | Motor thrust authority **−40%** | **fail** | success |

**Interpretation of results:** Under several strong mismatches, **baseline MPPI+geometric alone crashes/diverges**; with L1, the race completes. So their claim “L1 is often *imperative* for mission success” is supported **in this sim**, not just “slightly faster laps.”

---

## 4. Method — compressed

1. MPPI optimizes a control sequence on **nominal** multirotor dynamics + rich cost (31).  
2. Baseline geometric control adjusts attitude commands from tracking error.  
3. L1 estimates lumped matched/unmatched uncertainties and adds \(u_{L1}\) through a low-pass filter \(C(s)\) so the closed-loop stays close to the **same** nominal model used in planning.  
4. MPPI does **not** update physical parameters inside samples.

**Contribution they claim:** First architecture that robustifies **nonlinear MPC with complex costs (MPPI)** using **L1 augmentation** (vs prior L1+simpler MPC).

---

## 5. Findings / conclusions (in their words, then yours)

**Paper conclusion (§VIII):** L1 improves performance; in many cases it is required for success; future work = **flight testing**, robustness analysis, control limits.

**Your interpretation:**
- Evidence strength: **simulation only** (FlightGoggles), 15 runs per case, clear ablation L1 on/off.  
- Does **not** prove structured ID of delay/friction; proves **lumped** uncertainty compensation outside the sampler.  
- Occupies the pattern: **certainty-equivalence MPPI + outer adaptive**.

---

## 6. For your thesis / board sticky

| Prompt | Answer |
|--------|--------|
| Taxonomy group | **G2** — adaptive outside sampler |
| Borrow? | Optional **baseline**: cheap outer compensation on Jetson |
| Do not claim | “First adaptive robust MPPI” / param belief in rollouts |
| Contrast next | **DA** ( \(\hat d\) inside \(f\) ) and **Vahs** (particles + dual plan) |
| Open for you | Belt RDA channel ladder + swing-up — not studied here |

**Sticky sentence:** *L1 keeps MPPI’s brain on \(f_{\mathrm{nom}}\) and patches the body afterward; my wedge may need the brain to see channel uncertainty.*

---

## 7. Done checklist
- [ ] Compared left/right of `compare_l1_vs_nominal.jpg`
- [ ] Traced Fig. 1 / Fig. 2 in PDF
- [ ] Understood Fig. 6 + Table II together
- [ ] Can explain in one minute: outside vs inside adaptation
- [ ] Ready for **next paper: DA-MPPI** (same question, opposite plug)
