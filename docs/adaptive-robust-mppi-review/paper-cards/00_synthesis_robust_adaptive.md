# Synthesis: robust + adaptive MPPI (cards 01–11)

Updated: 28 Oct 2026.

> Superseded on 1 Nov 2026 by [`../lr-synthesis/`](../lr-synthesis/00_review_design.md), which was written after re-checking the PDFs. Keep this file for history only.

## Architecture figures (Ch.2)

**Prefer pairwise figures** (one paper vs nominal MPPI), not a single all-papers diagram.

- **Literature groups map:** [`literature_taxonomy_groups.jpg`](literature_taxonomy_groups.jpg) (G0–G5 over 22 bib entries)
- Pairwise template: [`_diagram_template_one_vs_nominal.md`](_diagram_template_one_vs_nominal.md)
- Legacy overview (optional): `mppi_architecture_rewired.png`
- Avoid: `mppi_nominal_with_paper_contributions.jpg` (sticky-note overlay)

## Full taxonomy (for Ch.2)

```
Nominal MPPI (Williams)
├─ Robust wrapper (no param learning)
│   ├─ Gandhi RMPPI — nominal/actual + tracker + free energy
│   ├─ Shield-MPPI — CBF shield, CPU-few samples
│   ├─ CVaR / RA-MPPI — risk measure on costs
│   └─ Tube / CCS-MPPI — covariance tubes (often linear)
├─ Adaptive OUTSIDE sampler
│   └─ L1-MPPI — nominal rollouts + L1 compensation
├─ Disturbance estimate INSIDE rollouts
│   └─ DA-MPPI — ESMO → dynamics (sim UAV)
├─ Model / parameter adaptation + MPPI
│   ├─ LLA-MPPI — select simulator from bank, then MPPI
│   └─ Vahs PRMPPI — particle belief in rollouts + robust backup
└─ Underactuated plant neighbors (not robust-adaptive claims)
    ├─ VIMPPI — variational integration MPPI on DP
    ├─ Wiebe platform — open Acrobot/Pendubot benchmark
    └─ Xin 2005 — energy swing-up on REMOTELY DRIVEN Acrobot
```

## Occupied vs open (updated)

| You might want to claim… | Status |
|--------------------------|--------|
| New robust adaptive MPPI (generic) | **Occupied (Vahs)** |
| Risk / shield / tube robust MPPI | Occupied as families |
| L1 or DOB around/inside MPPI | Occupied as patterns |
| Select-then-plan model bank + MPPI | Occupied (LLA) as pattern |
| MPPI on underactuated DP | Partially occupied (VIMPPI) |
| **RDA / belt channel uncertainty + which adaptive/robust ingredient helps swing-up** | **Open** |
| **Identifiability-gated scenario set vs full PRMPPI on Jetson** | **Open** |
| **Comparison: energy (Xin) vs nominal MPPI vs L1-out vs scenario-in on your belt rig** | **Open / strong thesis shape** |

## Recommended contribution sentence (working)
On a remotely driven belt Acrobot, determine which actuator-channel uncertainties are repeatable, then evaluate a **minimal** robust/adaptive MPPI variant (scenario or select-then-plan) against energy swing-up and nominal MPPI under real-time limits — rather than proposing another named PRMPPI.

## Human reading order (next)
1. Xin 2005 (mechanism) + Wiebe (benchmark contrast)  
2. VIMPPI (MPPI on DP)  
3. LLA-MPPI (select-then-plan)  
4. Shield + CVaR (skim for taxonomy)  
5. Re-read Vahs with this map in hand  

## Still pending cards (optional)
Williams TRO/ICRA/JGCD (foundations), Trevisan Biased-MPPI, Hou OL-MPPI, Du EKF-MPPI, NMPC swing-up trio.
