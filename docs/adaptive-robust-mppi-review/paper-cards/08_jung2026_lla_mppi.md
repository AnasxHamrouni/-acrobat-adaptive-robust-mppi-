# Paper card: Jung et al. (2026) — LLA-MPPI

- **Cite:** Jung, AL-Sunni, Alvarez-Padilla, Manchester, Liu, Dolan. *LLA-MPPI: Rapidly Adaptive Whole-body Control…* arXiv:2610.10465 (preprint).
- **Zotero:** `Z3PCM5BZ` · tag `pdf:preprint-only`
- **Tier:** A (model-adaptive MPPI)

## Problem
Whole-body control degrades when dynamics change (payload, friction, actuator failure). Classical adaptive needs structure contact doesn’t give; RL needs offline training per condition.

## Method
| Axis | Detail |
|------|--------|
| **Adapted** | **Look-back** windowed prediction error selects among a **bank of GPU contact simulators** with different physical/structural params |
| **Planning** | **Look-ahead** whole-body **MPPI on the single selected model** (after selection: certainty equivalence) |
| **Uncertainty in rollouts?** | Only the **chosen** model is used for planning — not a full posterior inside every sample (authors flag multi-candidate planning as future work) |
| **Training** | No offline policy training; hypotheses physically interpretable |

## Plant / evidence
- Sim: 97.5% success vs 74% strongest baseline; oracle 98.5%
- Hardware: **Unitree Go2** — added mass mid-run, disabled leg, box push with increasing mass

## Limits
Finite design-time **hypothesis bank**; models must be distinguishable from recent motion; legged contact, not RDA Acrobot; after selection, **one** model.

## Overlap / wedges
| Claim | Verdict |
|-------|---------|
| Online model adaptation + MPPI | Occupied as a **pattern** (select-then-plan) |
| Continuous particle belief inside safety/robust backup | Still more **Vahs** than LLA |
| **Actuator-channel model ladder** on belt Acrobot with cross-day scoring | **Open** — same *family* as look-back selection, different plant/params |
| Uncertainty-aware planning over multiple candidates | Explicitly **future work** for them — possible wedge if you keep scenarios in rollouts |

## Cite as
Closest “adaptive MPPI via model selection.” Your channel ladder is a specialized, smaller bank with identifiability protocol.
