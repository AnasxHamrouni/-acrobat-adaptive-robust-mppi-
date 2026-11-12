# Paper card: Vahs et al. (2026) — Parameter-Robust MPPI (PRMPPI)

- **Cite:** Vahs, Choi, Schmid, Tumova, Fan. *Parameter-Robust MPPI for Safe Online Learning of Unknown Parameters.* IEEE RA-L / arXiv:2601.02948, 2026.
- **Zotero:** `NCUM7HI8` · PDF: author-MS `vahs2026prmippi.pdf`
- **Tier:** A (closest prior for “adaptive + robust MPPI”)
- **Version note:** Read from arXiv author manuscript; IEEE VoR may differ slightly.

## Problem
Keep a robot safe while **physical parameters are unknown or time-varying**, and improve performance as data arrive — instead of static domain randomization.

## Method (what is robust / what is adapted)
| Axis | What they do |
|------|----------------|
| **Adapted** | Online **particle belief** over physical parameters via **SVGD** (Stein variational gradient descent) |
| **Robust** | Parallel **nominal** + **robust backup** MPPI trajectories; safety via **conformal prediction** robustness scores over parameter samples |
| **Uncertainty in rollouts?** | **Yes** — parameter particles are sampled into dynamics evaluation / safety (`θ^(1:P)` in Alg. 1) |
| **Outside tracker?** | Safety switch: if nominal fails robustness check, apply robust backup control |

## Plant / task
- Simulation: safe-control-gym; cable-suspended payload style tasks
- Hardware: **Crazyflie 2.1** with **suspended payload of unknown length**; square trajectory tracking + collision avoidance
- Learned quantities (from abstract/intro framing): payload-related parameters (length / damping-type physical params); belief concentrates online

## Findings
- Cautious early, then improves as belief sharpens
- Higher success, lower tracking error, better parameter estimates vs baselines (as claimed)
- Parallel nominal/robust optimization works in sim + hardware

## Limits / challenges (for your thesis)
- **Fully actuated multirotor + payload**, not underactuated swing-up / Acrobot
- No belt transmission, multi-step **input delay**, or remote-drive actuator channel
- Future work they name: **belief mismatch (Remark 1)**; coupling parameter + state estimation
- Computationally heavier than nominal MPPI (particles × dual trajectories)
- Safety is chance/conformal style, not classical ISS proofs for underactuated energy pumping

## Overlap with your claim
| Claim style | Verdict |
|-------------|---------|
| “New adaptive robust MPPI with online parameter belief in planning” | **BLOCKS** as a generic title — this *is* that paper |
| “PRMPPI on belt-driven remotely driven Acrobot with delay/friction identifiability” | **OPEN** — different plant + uncertainty structure |
| “Which actuator-channel params are repeatably identifiable, then scenario/PR-style MPPI only for those” | **OPEN / complementary** — their params are payload length-like; yours are transmission/delay |

## Possible contribution wedges (inspired, not copy)
1. Replace/augment particle belief with **control-oriented actuator-channel ladder** (delay, torque scale, friction) validated cross-day on your rig.
2. Keep a **small scenario set** sized by measured cross-day spread (not a full SVGD stack) under Jetson timing budgets.
3. Target **swing-up success statistics** vs energy law + nominal MPPI, not quadrotor tracking RMSE.
4. Study **belief mismatch** they flag, but for underactuated non-minimum-phase swing-up (harder PE / excitation limits).

## Cite in Ch.2 as
Closest published “parameter belief inside robust MPPI + hardware.” Your novelty must be **plant + channel + experimental protocol**, not the name PRMPPI.
