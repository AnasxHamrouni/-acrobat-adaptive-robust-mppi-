# Upright balance in simulation, 18 Nov 2026

Why the swing-up reaches the top but cannot hold it, and which robot changes would fix that
(keeping the belt drive). Simulation only; no hardware was changed. Plant:
`params/acrobat_plant.yaml` at commit 54adb13 (identified friction, 4 ms delay, supply-voltage
torque limit).

> **Correction (later on 18 Nov).** Two errors affected the hold results in this report:
> (1) the MuJoCo model had a shoulder joint limit at ±180°, a wall exactly at the upright
> (fixed: `joints.shoulder.limit_rad: null`); (2) the quick LQR checks counted a run as failed
> unless link 2 also ended within ~6° of straight, so holds with a small link-2 offset were
> counted as falls. With both fixed, **a 200–300 g tip mass alone lets N hold the top in 9–10
> of 10 MuJoCo runs**; lower elbow friction helps but is not required. Today's robot still
> cannot hold. Current results: `reports/baselines_2026-11-18/README.md`. The rest of this
> report is kept as it was for the record.

## Result in one picture

`swingup_comparison.gif` (MuJoCo, 15 s, real delay and drive limits; red ball = tip mass) and
`shoulder_angle.png` (shoulder angle from upright; green = LQR catch active):

| Robot | Reaches the top | Holds the top |
|---|---|---|
| Today | 8.1 s | no (longest 0.8 s) |
| +300 g tip at 18 cm, elbow Coulomb friction 70% | 5.8 s | catches it, longest ~3 s, then falls |
| +300 g tip, no friction (ideal) | 6.4 s | yes, to the end |

Controller: nominal MPPI (`configs/sim/mppi_nominal.yaml`, swing-up task) and, where named,
an LQR catch near the top (entry: shoulder within 4°, link 2 within 25°; hand back to MPPI only
if the shoulder leaves ±15°). The LQR uses the frictionless linearization at upright
(Q = diag(10, 10, 1, 1), R = 3–300), runs at 250 Hz and feeds forward the modelled motor-shaft
friction. MPPI alone held the top on no variant. One seed per case; all 36 runs are in
`mujoco_runs.json`.

## Why holding is hard

1. **Geometry.** The motor turns link 2 from the chassis, so link 1 gets no reaction torque. The
   shoulder is corrected only by moving link 2's weight sideways, and link 2's centre of mass is
   ~3 cm from the elbow (m₂·l_c2 ≈ 0.016 kg·m against m₁·l_c1 + m₂·l₁ ≈ 0.37 kg·m). Static limit:
   the shoulder can lean only about ±2.5° and still be held. A tip mass raises this
   (100 g: ±4.8°, 200 g: ±6.9°, 300 g: ±8.6° at 18 cm).
2. **Elbow friction.** Coulomb friction in the elbow bearing drags link 1 with every link-2
   correction (±0.02–0.07 N·m, as large as the gravity torque of a 1° lean). The motor cannot
   cancel it: it acts between the links, the motor acts from the chassis.

Linear-feedback (LQR) check from rest at upright, planar model with delay and torque limit:

| | no friction | identified friction | elbow Coulomb 75% | elbow Coulomb 50% |
|---|---|---|---|---|
| no tip mass | 1° | fails at 0.5° | fails | fails |
| +300 g tip | 3° | fails at 0.5° | 2° | 2° |

Every other friction term (shoulder, elbow viscous, motor) is harmless on its own; elbow Coulomb
friction alone breaks the hold. The voltage limit is not the bottleneck (the frictionless model
with 3.5 N·m also fails at 3° without a tip mass).

## How certain is the elbow friction?

`friction_split_refits.json` (`scripts/split.py`): refit of the velocity-strengthening model on
both days (14 Nov 173733 + 174315, 18 Nov 092947 + 093306) with the elbow Coulomb terms fixed at
100/75/50/25/0% and everything else refitted.

| Elbow Coulomb kept | Link-2 residual (N·m) | Held-out link 2 at 0.8 s (093121 / 180323) | Motor viscous |
|---|---|---|---|
| 100% (free) | 0.0456 | 9.5° / 14.7° | 0.0001 |
| 75% | 0.0457 | 10.4° / 16.2° | −0.0008 |
| 50% | 0.0473 | 12.3° / 17.1° | −0.0018 |
| 0% | 0.0541 | 14.5° / 17.8° | −0.0037 |

The split is well identified (correlation elbow–motor Coulomb −0.22: only the motor friction
enters the shoulder equation). Shifting friction to the motor worsens the fit and prediction and
drives the motor viscous term negative. Plausible range: 75–100% of the fitted elbow friction.

## What would make it work (keeping the belt drive)

1. Lower elbow friction to about 70% or less: belt tension as low as works without slipping (the
   belt loads the elbow bearing sideways), good aligned low-friction bearings. Measure the effect
   with the clamped staircase test before and after.
2. Add 200–300 g near the end of link 2 (more leverage for balance; also a faster swing-up).
3. Use an LQR (or other balance controller) catch at the top; MPPI alone does not hold.
4. Optional: a lighter link 1, especially away from the shoulder.

## Files

- `swingup_comparison.gif`, `shoulder_angle.png`: the three runs above.
- `runs/*.npz`: their time series (t, q, qd, applied torque, controller mode).
- `mujoco_runs.json`: all MuJoCo runs (variants, controllers, catch settings, metrics).
- `friction_split_refits.json`: the friction-split refits.
- `scripts/mj_runs.py`: MuJoCo runs, `mj_runs.py OUT < cases.jsonl`; a case is
  `{"name", "tip_g", "elbow_frac", "controller": "mppi" | "mppi+lqr", "frictionless", "entry_deg", "entry_qd1", "R", "seed", "duration"}`.
- `scripts/render.py`: `render.py RUNS_DIR OUT_DIR` (side-by-side GIF and angle plot).
- `scripts/split.py`: friction-split refits; run from a folder whose `data/2026-11-14` and
  `data/2026-11-18` point at the local identification runs (`data/rig_2026-11-14`,
  `data/rig_2026-11-18`, git-ignored).
