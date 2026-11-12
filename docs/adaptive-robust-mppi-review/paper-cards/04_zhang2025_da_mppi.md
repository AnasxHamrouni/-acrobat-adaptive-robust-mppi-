# Paper card: Zhang et al. (2025) — DA-MPPI

- **Cite:** Zhang, Su, Yang, Li. *DA-MPPI: Disturbance-Aware Model Predictive Path Integral via Active Disturbance Estimation and Compensation.* IROS 2025.
- **Zotero:** `GZGT28P6` · PDF: `zhang2025da.pdf` (obtained; treat as conference version)
- **Tier:** A (disturbance into MPPI dynamics)

## Problem
MPPI degrades with bad models and unknown disturbances. Feedforward DOB compensation often assumes **matched** disturbances; lumped/mismatched disturbances need to enter **prediction**.

## Method
| Axis | What they do |
|------|----------------|
| **Adapted** | Real-time **ESMO** (extended high-order sliding-mode observer) estimates states + disturbances |
| **Robust** | Disturbance estimates **injected into MPPI rolling dynamics** (disturbance-aware prediction) |
| **Uncertainty in rollouts?** | **Yes, as estimated disturbance** (point estimate / observer state), **not** a full parameter posterior |
| **Vs prior** | Claim first direct integration of disturbance estimation into MPPI rollouts (vs composite outer compensators) |

## Plant / task
- Quadrotor trajectory tracking in **AirSim**
- Crazyflie parameters in table; MPPI & ESMO noted around **200 Hz** on laptop GPU (3060) in text
- Four scenarios; RMSE mean reductions ~8–18% vs baseline MPPI (as reported)

## Findings
- ESMO-in-MPPI beats baseline MPPI statistically in sim
- Velocity and horizon effects studied

## Limits
- **Simulation only** — authors’ future work: real-world experiments + disturbance preview
- UAV tracking, not underactuated swing-up
- Observer estimate ≠ Bayesian parameter belief; no cross-day identifiability protocol
- No actuator delay / belt channel

## Overlap with your claim
| Claim | Verdict |
|-------|---------|
| “Put disturbance/uncertainty into MPPI dynamics” | **Partially occupied** by DA-MPPI |
| “Online physical parameter belief + safety backup” | Still Vahs’s territory more than Zhang’s |
| Belt Acrobot channel ID + swing-up trials | **Open** |

## Contribution wedges
1. On your plant, compare **ESMO/DOB-in-rollout** vs **scenario/particle params** for delay+friction — which uncertainty representation actually helps swing-up?
2. Hardware validation of disturbance-aware MPPI on **underactuated** system would go beyond this paper’s AirSim scope.
3. Do not claim “first disturbance-aware MPPI” — cite Zhang.

## Cite in Ch.2 as
Disturbance **observer inside MPPI predictions**. Middle ground between L1-outside and Vahs-particle-belief.
