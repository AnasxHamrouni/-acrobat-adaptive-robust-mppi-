# Paper card: Pravitra et al. (2020) — L1-Adaptive MPPI

- **Cite:** Pravitra, Ackerman, Cao, Hovakimyan, Theodorou. *L1-Adaptive MPPI Architecture for Robust and Agile Control of Multirotors.* IROS 2020. DOI 10.1109/IROS45743.2020.9341154 · arXiv:2004.00152
- **Zotero:** `EACZ3ZX6` · PDF: author-MS
- **Tier:** A (adaptive *outside* MPPI)

## Problem
MPPI plans on **nominal** dynamics; model mismatch makes warm-start controls bad. Need agile planning **and** robust tracking without requiring smooth costs like iLQG trackers.

## Method
| Axis | What they do |
|------|----------------|
| **Adapted** | **L1 adaptive control** estimates/compensates lumped force/moment uncertainties (`ζ`, `ξ`) incl. parametric error |
| **Robust** | Via L1 + geometric baseline attitude correction so plant tracks the **MPPI nominal** behavior |
| **Uncertainty in rollouts?** | **No** — MPPI still rolls out **nominal** model; L1 corrects on the real plant |
| **Architecture** | MPPI (GPU, ~50 Hz) → baseline geometric/PD → **L1 augmentation** |

## Plant / task
- Multirotor racing in **simulation** (FlightGoggles-style)
- Explicit future work: **flight testing** (no hardware validation in this paper)

## Findings
- L1 makes closed-loop behave closer to MPPI’s simulated nominal system
- Claims first nonlinear-MPC + complex-cost robustified by L1 augmentation

## Limits
- Adaptation is **reactive lumped disturbance**, not structured delay/friction/belt ID
- MPPI does **not** replan with updated physical parameters inside samples
- Simulation only
- Multirotor, not underactuated swing-up

## Overlap with your claim
| Claim | Verdict |
|-------|---------|
| “MPPI + adaptive robustification” | Occupied as an **architecture pattern**, but **different mechanism** (L1 outside vs belief inside) |
| “Online physical params inside MPPI rollouts” | **Not** this paper — still open relative to L1 |
| On Acrobot with transmission ID | Open |

## Contribution wedges
1. Contrast clearly in Ch.2: **certainty-equivalence MPPI + outer adaptive** (L1) vs **uncertainty-aware rollouts** (Vahs / scenarios).
2. On your arm, L1-style torque compensation is a **baseline**, not the thesis core — unless you prove structured channel ID beats lumped L1 for swing-up.
3. Real-time story: outer adaptive is cheap; particle-in-rollout is expensive — your Jetson budget is a real differentiator.

## Cite in Ch.2 as
Adaptive **augmentation** of MPPI (robustify tracking, keep nominal planner). Taxonomy: adaptation ≠ inside the sampler.
