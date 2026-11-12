# Paper card: Balci et al. (2022) — Constrained Covariance Steering Tube-MPPI

- **Cite:** Balci, Bakolas, Vlahov, Theodorou. *Constrained Covariance Steering Based Tube-MPPI.* ACC 2022. DOI 10.23919/ACC53348.2022.9867864 · arXiv:2110.07744
- **Zotero:** `9P8L2YBW`
- **Tier:** B (robust tube / covariance)

## Problem
MPPI handles complex costs but weak on constraints/disturbances; CCS handles chance constraints but scales poorly / limited costs. Combine them.

## Method
| Axis | Detail |
|------|--------|
| **Robust** | **Covariance steering** shapes trajectory uncertainty tubes; chance constraints on state/input |
| **Adapted** | No online physical learning |
| **Dynamics** | Developed for **stochastic linear** systems (affine disturbance feedback) |
| **Role of MPPI** | Sampling optimizer paired with CCS for safety/performance |

## Plant / evidence
Obstacle avoidance + circular track path generation (sim-focused in paper framing).

## Limits
Linear stochastic setting ≠ nonlinear underactuated Acrobot. Not adaptive parameters. Related CC-MPPI line (Yin et al. covariance steering + MPPI) is adjacent.

## Overlap / wedges
- Cite as **tube / covariance-robust MPPI** family.
- Unlikely primary method for swing-up; useful contrast to Gandhi’s nonlinear RMPPI.
