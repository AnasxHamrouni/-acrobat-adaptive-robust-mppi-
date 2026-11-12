# Paper card: Yin, Zhang, Tsiotras (2023) — RA-MPPI / CVaR-MPPI

- **Cite:** Yin, Zhang, Tsiotras. *Risk-Aware MPPI Using Conditional Value-at-Risk.* ICRA 2023. DOI 10.1109/ICRA48891.2023.10161100 · arXiv:2209.12842
- **Zotero:** `CZI6P3VK`
- **Tier:** B (risk-sensitive robust)

## Problem
Handle arbitrary uncertainty without linearizing dynamics or forcing convex programs; trade lap time vs collisions.

## Method
| Axis | Detail |
|------|--------|
| **Robust / risk** | Optimize using **CVaR** of trajectory costs (tail risk), not only expected cost |
| **Adapted** | No physical-parameter ID |
| **Rollouts** | Monte-Carlo trajectories + CVaR evaluation on GPU, up to **~80 Hz** |
| **Noise form** | Claims fewer assumptions than many SMPCs |

## Plant / evidence
Autonomous vehicle aggressive driving in clutter — sim + experiments; similar lap time, fewer collisions vs MPPI.

## Limits
Risk measure over trajectories ≠ online learning of delay/friction. Vehicle platform.

## Overlap / wedges
- Taxonomy node: **risk-sensitive MPPI**.
- Optional experiment: CVaR costs for swing-up failure modes — secondary to channel ID.
