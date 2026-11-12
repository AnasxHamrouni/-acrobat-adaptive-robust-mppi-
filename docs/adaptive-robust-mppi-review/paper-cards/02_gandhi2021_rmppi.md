# Paper card: Gandhi et al. (2021) — Robust MPPI (RMPPI)

- **Cite:** Gandhi, Vlahov, Gibson, Williams, Theodorou. *Robust Model Predictive Path Integral Control: Analysis and Performance Guarantees.* IEEE RA-L, 2021. DOI 10.1109/LRA.2021.3057563 · arXiv:2102.09027
- **Zotero:** `ULRJ7HB2` · PDF: author-MS
- **Tier:** A (robust MPPI foundation)

## Problem
MPPI fails under severe disturbances because the importance-sampling trajectory becomes invalid; Tube-MPPI is often too conservative / nominal state can diverge. Need agility **and** robustness.

## Method
| Axis | What they do |
|------|----------------|
| **Adapted** | **No** online physical-parameter learning |
| **Robust** | Augmented state: **nominal + actual** dynamics; ancillary **tracking controller** (iLQG or CCM); safety logic for nominal propagation; IS that accounts for tracker capability |
| **Uncertainty in rollouts?** | Disturbance/robustness via nominal–actual split and tracker, **not** a posterior over friction/delay |
| **Theory** | Bound on **free energy growth** (dynamic limit / task failure proximity) |

## Plant / task
- Simulation: tracking controllers iLQG vs contraction-metric
- Hardware: **GT AutoRally** off-road vehicle
- Comparison: MPPI vs Tube-MPPI vs RMPPI

## Findings
- RMPPI outperforms MPPI and Tube-MPPI on disturbance handling
- Free-energy bound validated in sim and hardware
- Positions RMPPI between brittle MPPI and over-conservative tubes

## Limits
- Robustness to **disturbances / IS failure**, not online **parameter belief**
- Ground vehicle racing — not underactuated Acrobot
- Needs a good ancillary tracker; design effort moves there
- Does not identify belt/delay parameters

## Overlap with your claim
| Claim | Verdict |
|-------|---------|
| “Robust MPPI architecture” | **BLOCKS** as novelty |
| “RMPPI + online parameter adaptation” | Partially open — Vahs already combines learning+robust; Gandhi alone does not adapt parameters |
| Use as **baseline / taxonomy node** | Yes — cite as robust-without-adaptation |

## Contribution wedges
1. Use RMPPI (or simpler nominal/actual) as a **baseline** on your Acrobot, not as your contribution.
2. Ask whether free-energy / IS validity fails differently under **actuator delay** than under AutoRally disturbances.
3. Do **not** claim RMPPI itself.

## Cite in Ch.2 as
Canonical **robust MPPI** (information-theoretic free energy + nominal/actual). Separates “robust wrapper” from “adaptive parameters.”
