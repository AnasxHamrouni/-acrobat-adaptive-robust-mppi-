# Swing-up baselines N, E and X, and holding the top, 18–19 Nov 2026

> **Superseded** by `reports/baselines_2026-11-19` (model updated with the measured torque per
> count and torque-speed limit). Kept for the record and for the X derivation and robot comparison.

Task (set 18 Nov): **reach the top**; holding is the secondary result. MuJoCo, identified plant
(friction, 4 ms delay, supply-voltage torque limit), 20 s per run, 10 seeds per controller and
robot version, each run starting hanging with both joints uniform in ±5°. "At the top" =
shoulder within 10° of upright and link 2 within 30° of straight. Both controllers use the
same LQR catch at the top (`acrobat.balance`).

**Correction.** A first version of this report (commit f7ff662) ran MuJoCo with a joint
limit on the shoulder at ±180°, a wall exactly at the upright. The MJCF writer had it
hard-coded; the plant file says there is no mechanical stop (the cable is protected by the
software abort). Fixed in this commit; all numbers below are after the fix.

![results](baselines_by_robot.png)

| Robot | Controller | Reached | Time to reach, median [range] (s) | Time at top before falling, median [max] (s) | At top at 20 s |
|---|---|---|---|---|---|
| Today | N | 10/10 | 9.0 [7.8–10.0] | 0.17 [0.25] | (passing over) |
| Today | E | 10/10 | 8.7 [8.6–9.6] | 0.14 [0.20] | (passing over) |
| +100 g tip | N | 10/10 | 5.2 [4.5–6.8] | 0.47 [1.92] | 2/10 |
| +100 g tip | E | 10/10 | 6.5 [5.4–7.3] | 0.16 [0.16] | 0/10 |
| +200 g tip | N | 10/10 | 6.4 [5.3–12.5] | **12.3 [14.7]** | **10/10** |
| +200 g tip | E | 10/10 | 6.1 [5.2–7.2] | 0.12 [0.20] | 0/10 |
| +300 g tip | N | 9/10 | 6.6 [5.6–13.1] | **12.3 [14.4]** | **9/10** |
| +300 g tip | E | 10/10 | 7.8 [7.3–9.3] | **6.4 [11.4]** | **10/10** |
| +300 g tip, elbow friction 70% | N | 10/10 | 6.9 [5.9–12.9] | **13.1 [14.1]** | **10/10** |
| +300 g tip, elbow friction 70% | E | 10/10 | 8.4 [7.3–10.3] | **8.9 [11.4]** | **8/10** |
| every version (today, +100, +200, +300 g) | X (Xin et al. 2012, paper rules) | 0/10 | – | – | – |
| +300 g tip | X, best settings within the method | 0/10 | – | – | – |

Tip mass = point mass on link 2 at 18 cm from the elbow. "At the top at 20 s" for today's robot
only means the arm happened to be swinging over the top at that moment.

## What this shows

1. **Reaching the top works on every version** for both controllers (N 9.0 s, E 8.7 s on
   today's robot; a tip mass makes it faster).
2. **Today's robot cannot hold the top** with either controller, nor with a dedicated
   balance MPPI or LQR from rest near upright (planar and MuJoCo agree).
3. **A tip mass of 200–300 g makes holding work**: N holds to the end in 9–10/10 runs. E holds
   with 300 g (10/10) but not with 200 g: its arrival settings were tuned on the 300 g robot.
   100 g is not enough.
4. **Lower elbow friction helps but is not required**: with 300 g, 70% elbow friction makes N
   hold a little longer and E slightly less. (The earlier conclusion that friction must drop
   came from the shoulder wall and from a too-strict success test in quick LQR checks, which
   counted a hold as a fall when link 2 ended a few degrees off straight.)

## Baseline X: the published energy method for this robot type (added 19 Nov)

E above is **my adaptation** (Spong-style pumping without the model-based terms, tuned by
sweeps), not a published method. Its results describe that adaptation only. X implements the
published energy-based swing-up for the **remotely driven acrobot**, the same drive as ours
(motor on the base, belt to link 2): Xin, Kaneda, Yamasaki, Omasa, IFAC 2005, and Xin &
Yamasaki, IEEE TCST 20(4), 2012 (`docs/literature-pdfs/xin2005ifac-rda-energy-swingup.pdf`,
`xin2012rda.pdf`). Code: `acrobat.energy_xin`.

**Fidelity checks** (`tests/test_energy_xin.py`): from the papers' parameters the code reproduces
their gain bounds (2005: kD > 1.576, kP > 7.973 vs 1.57, 7.97; 2012: 1.6479, 8.608 vs 1.6478,
8.6064; with Er = 0.5: 1.7018, 8.9273 vs 1.7021, 8.9272) and their LQR gain
(F = [−41.59, −0.163, −6.600, −2.479] vs [−41.62, −0.163, −6.604, −2.478]); its energy equals the
simulator's; and on the ideal plant (no friction, no torque limit, as the papers assume) the
Lyapunov function never increases.

**Settings from the 2012 experiment, scaled to this robot**: kD = 1.21 × bound, kP = 2.90 × bound,
kV = kP, Er = 3.3 % of the energy gap (0.245 J here), LQR on absolute angles with Q = I, R = 1,
switch to balance when xᵀWx < 0.2, W = diag(1, 1, 0.1, 0.1). Gains here: kD 0.023, kP = kV 0.737.

**Results.** X reaches the top in 0/10 MuJoCo runs on every robot version. Why, removing the
papers' assumptions one at a time (planar, 60 s, `scripts/x_assumptions.py`):

| Condition | Today's robot | +300 g tip |
|---|---|---|
| Ideal (no friction, no torque limit) | pumps very slowly: shoulder 25° from hanging after 60 s | reaches the top at 37 s, then balances |
| Torque limit only | same slow pumping | stalls at ~90° |
| Friction only | swing dies out | dies out |
| Full model | dies out | dies out |

Searching the method's own design freedom (any gains above the bounds, Er up to 150 % of the
energy gap; `scripts/x_gain_sweep.py`; a first grid of 72 settings (Er 3.3–40 %, kP 2.9–30×, kV/kP 0.3–3, kD 1.21–3×) and the 54-setting grid in the script) does not help: best peaks are 7–8° on
today's robot and ~133° with the 300 g tip (Er = 80 % of the gap, far outside the papers'
3–6.5 %).

## How this robot differs from the papers' robot

Parameters in the papers' notation (α1..α3, β = c·g); "yours" from the identified model.

| | Xin et al. robot | Yours today | +200 g | +300 g |
|---|---|---|---|---|
| m1 / m2 (kg) | 0.72 / 1.30 | 1.32 / 0.50 | 1.32 / 0.70 | 1.32 / 0.80 |
| l1 / l2 (m) | 0.30 / 0.50 | 0.335 / 0.20 | | |
| link-2 gravity leverage β2/β1 | 0.64 (2012), 0.80 (2005) | 0.043 | 0.12 | 0.15 |
| coupling α3/α1 | 0.68 (2012), 0.62 (2005) | 0.048 | 0.13 | 0.16 |
| link-2 inertia α2/α1 | 0.80 (2012) | 0.022 | 0.068 | 0.085 |
| peak torque / gravity torque | motor 24.4 N·m max; ~10 N·m used ≈ 1.3 | 0.26 (voltage-limited) | 0.20 | 0.18 |
| friction in the design | none (experiment: friction, fixed by Er > 0) | identified, large relative to the drive | | |

Interpretation: the energy law moves energy into link 1 only through link 2's weight (β2) and
the coupling (α3). On this robot both are about 14–19× weaker relative to link 1, and the drive is
~5× weaker relative to gravity. The law still works in principle (ideal plant), but so slowly
that friction removes the energy faster than it adds it. N (MPPI) does reach the top because it
uses the full model, including the elbow friction, which on this robot can drag link 1 along.

**What the results support.** X is a faithful, checked implementation of the published method,
so "the published energy-based swing-up for the RDA does not swing up this robot (friction,
torque limit, weak coupling)" is a valid simulation result, with the assumption analysis above
as its explanation. E's numbers are only "an adapted energy controller tuned for this robot".
Comparisons of N against an energy method should use X for the literature claim and may show E
as a tuned, robot-specific variant. Not covered: the papers' 1 ms loop and velocity filter (here
250 Hz on the true state), and a hardware check.

## The controllers

- **N**: `acrobat.mppi` with `configs/sim/mppi_nominal.yaml` (swing-up cost, 768 samples,
  0.8 s horizon, 50 Hz), CPU.
- **E** (adapted, not a published method): `acrobat.energy_control`, energy pumping in the spirit of Spong (1995) without his model-based inner loop: link 2 is
  driven to q2_ref = A·s·(2/π)·atan(q̇1/v0), s = clip(g·(E_up + m − E)/ΔE, −1, 1), PD loop.
  A = 2 rad, v0 = 0.3 rad/s, k_p = 3, k_d = 0.05, g = 10, m = 0.7 J; the link-2 swing fades
  out over the last 90° so link 2 arrives straight. Pumping total energy (u ∝ ΔE·motor speed)
  fails on this robot: it only spins link 2.
- **Catch** (`acrobat.balance`): LQR on the frictionless upright linearization, Q = diag(10,
  10, 1, 1), R = 3, 250 Hz, motor-friction feed-forward; takes over within 8° of upright at
  shoulder speed < 2 rad/s with link 2 within 25°, hands back if the shoulder leaves ±15°.

## Next

- Hardware: a tip mass of ~200–300 g at the end of link 2 (then re-identify link 2).
- E: retune its arrival for the chosen tip mass (it misses the catch with 200 g).
- Robust evaluation on sampled plants (R/A comparison).

## Files and reproduce

- `variants/<robot>/runs.json` (config, per-run metrics), `summary.md`, example runs `*.npz`.
- `baselines_by_robot.png`.

```bash
python -m acrobat.cli.baselines_run                                  # today's robot, N E X
python -m acrobat.cli.baselines_run --tip-g 200                      # + tip mass
python -m acrobat.cli.baselines_run --tip-g 300 --elbow-friction 0.7
```

Each takes about 4 minutes on 10 cores (`--backend planar` for faster checks).
