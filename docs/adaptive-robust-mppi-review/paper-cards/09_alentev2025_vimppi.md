# Paper card: Alentev et al. (2025) — VIMPPI

- **Cite:** Alentev, Kozlov, Domrachev, Nedelchev, Ryu. *VIMPPI: Enhancing MPPI with Variational Integration for Underactuated Systems.* arXiv:2505.05507 (preprint).
- **Zotero:** `YPEPNU3W` · `pdf:preprint-only`
- **Tier:** A for **plant match** (Acrobot/Pendubot), not for robust-adaptive novelty

## Problem
AI Olympics / RealAIGym: stabilize underactuated double pendulum (pendubot & acrobot). Standard MPPI horizons are compute-limited.

## Method
| Axis | Detail |
|------|--------|
| **Core idea** | MPPI rollouts with **variational integrator** → longer horizon at same compute |
| **Rate** | ~**500–700 Hz** with control interpolation + disturbance detection |
| **Robust/adaptive?** | Disturbance detection mechanism mentioned; **not** online parameter belief / robust dual trajectory like Vahs |
| **Learning** | Sampling-based, no RL pretraining |

## Plant / evidence
Underactuated double pendulum (acrobot & pendubot) for competition; claims large gains vs baselines and other MPPI variants. Coauthors include **Innopolis**.

## Limits
Preprint; competition-focused; not belt remotely driven channel ID; not PRMPPI-style adaptation.

## Overlap / wedges
- Strong **plant/benchmark** neighbor (same underactuated DP family as Wiebe/RealAIGym).
- Your belt **RDA** differs from their (likely more standard) actuation assumptions — make that explicit.
- Variational integration is an **implementation** idea you can reuse; it is **not** your robust-adaptive contribution.

## Cite as
MPPI on underactuated DP with better integration; plant-adjacent prior.
