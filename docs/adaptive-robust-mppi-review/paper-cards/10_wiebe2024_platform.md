# Paper card: Wiebe et al. (2024) — Dual-purpose Acrobot/Pendubot platform

- **Cite:** Wiebe, Kumar, Shala, Vyas, Javadi, Kirchner. *Open Source Dual-Purpose Acrobot and Pendubot Platform…* IEEE RAM, 2024. DOI 10.1109/MRA.2023.3341257
- **Zotero:** `EHXKJXU6` · Chalmers repository PDF
- **Tier:** A for **hardware/benchmark context**

## Problem
Need affordable open hardware to benchmark underactuated swing-up/balance algorithms reproducibly (RealAIGym ecosystem).

## Method / platform
- Double pendulum with two **QDD** actuators; one can be passive encoder → Acrobot **or** Pendubot without hardware change
- Controllers compared: LQR, TVLQR, PFL, iLQR variants; robustness to model inaccuracy / design variations
- Sim-to-real transfer demonstrated for swing-up

## Relation to MPPI
**Not an MPPI paper.** Provides the community benchmark VIMPPI/NMPC papers use.

## Limits for you
QDD, low-friction, **direct** joint actuation transparency — **not** chassis-mounted belt RDA. Your plant is harder in transmission/delay ways theirs is not.

## Overlap / wedges
- Cite as **canonical underactuated hardware benchmark**.
- Contribution: show methods that work on Wiebe-like plants **fail or need channel models** on belt RDA (if true experimentally).
