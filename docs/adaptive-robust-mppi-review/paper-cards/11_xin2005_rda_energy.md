# Paper card: Xin et al. (2005) — Energy swing-up for Remotely Driven Acrobot

- **Cite:** Xin, Kaneda, Yamasaki, Omasa. *Theoretical and Experimental Results of Energy Based Swinging Up Control for a Remotely Driven Acrobot.* IFAC Proceedings / 16th World Congress, 2005. DOI 10.3182/20050703-6-CZ-1902.01310
- **Zotero:** `UXE79854` (related prior; **not** identical to missing Xin & Yamasaki **2012 TCST**)
- **Tier:** A for **mechanism baseline**

## Problem
Swing-up a **remotely driven Acrobot (RDA)** — second joint driven indirectly (e.g. belt); torque applied to absolute angle of link 2, unlike DDA.

## Method
| Axis | Detail |
|------|--------|
| **Controller** | **Energy-based** Lyapunov swing-up; parameter conditions for success |
| **MPPI?** | No |
| **Adaptive/robust MPPI?** | No |

## Evidence
Theory + **simulation and hardware experiments**; quick swing-up claimed.

## Why it matters
Closest classical match to **your belt / remote-drive mechanism**. Distinguishes RDA from Spong-style DDA. 2012 TCST paper (still missing PDF) is the later journal treatment — cite 2012 in bibliography when possible; use 2005 for method reading now.

## Overlap / wedges
- **Mandatory baseline** for swing-up comparisons on your rig.
- Your contribution is predictive/robust-adaptive control **on this mechanism class**, not reinventing energy swing-up.
