# Swing-up baselines N and E, and holding the top, 18 Nov 2026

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

## The controllers

- **N**: `acrobat.mppi` with `configs/sim/mppi_nominal.yaml` (swing-up cost, 768 samples,
  0.8 s horizon, 50 Hz), CPU.
- **E**: `acrobat.energy_control`, collocated energy pumping after Spong (1995): link 2 is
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
python -m acrobat.cli.baselines_run                                  # today's robot
python -m acrobat.cli.baselines_run --tip-g 200                      # + tip mass
python -m acrobat.cli.baselines_run --tip-g 300 --elbow-friction 0.7
```

Each takes about 4 minutes on 10 cores (`--backend planar` for faster checks).
