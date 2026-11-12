# Paper card: Yin et al. (2023) — Shield-MPPI

- **Cite:** Yin, Dawson, Fan, Tsiotras. *Shield Model Predictive Path Integral… Using Control Barrier Functions.* IEEE RA-L, 2023. DOI 10.1109/LRA.2023.3315211 · arXiv:2302.11719
- **Zotero:** `7MN3YK9H`
- **Tier:** B→A for robust MPPI taxonomy

## Problem
MPPI is fragile under unmodeled disturbances and usually needs a GPU + many samples. Need **safety** and **CPU-feasible** sampling budgets.

## Method
| Axis | Detail |
|------|--------|
| **Robust** | **Control Barrier Function (CBF) shield** filters/repairs unsafe controls; reduces constraint violations |
| **Adapted** | No online physical-parameter learning |
| **Uncertainty in rollouts?** | Not a parameter belief; robustness via shield vs disturbances |
| **Compute** | Far fewer samples; claims real-time on **CPU** (~0.5% of MPPI sample count in experiments) |

## Plant / evidence
Aggressive autonomous racing — sim + hardware. Fewer crashes, ~10–15% speed gain vs baselines in their report.

## Limits
Not parameter-adaptive; not underactuated Acrobot; shield design needs a CBF for the task.

## Overlap / wedges
- Cite as **efficient robust MPPI** (safety filter, low sample count).
- On Jetson CPU/GPU budgets, Shield-style sample thrift is relevant; your wedge is still **channel uncertainty on RDA**, not a new CBF-MPPI.
