# Swing-up baselines N and E, 18 Nov 2026

Task (set 18 Nov): **reach the top**; holding it is measured as a secondary result and
improved later. Today's robot model (`params/acrobat_plant.yaml` at 54adb13: identified
friction, 4 ms delay, supply-voltage torque limit), MuJoCo, 20 s per run, 10 seeds per
controller, each run starting hanging with both joints uniform in ±5°. "At the top" = shoulder
within 10° of upright and link 2 within 30° of straight.

| Controller | Reached the top | Time to reach (s), median [min–max] | Longest at top (s), median [max] |
|---|---|---|---|
| N: nominal MPPI | 10/10 | 9.0 [7.8–10.0] | 0.37 [0.59] |
| E: energy swing-up | 10/10 | 8.8 [8.6–9.4] | 0.08 [0.10] |

Both use the same LQR catch at the top (`acrobat.balance`, 250 Hz). Neither holds:
- **N** arrives slowly enough for the catch to engage (green in `baselines_today.png`) but loses
  it within 0.6 s.
- **E** pumps 2 J above the upright energy, so it swings over the top repeatedly and too fast
  for the catch to engage. It looks "at the top at the end" in 3/10 runs only because it is
  passing over at 20 s.

Why holding fails on this robot (link 2's centre of mass ~3 cm from the elbow, elbow friction):
`reports/simulation_balance_2026-11-18/README.md`.

## The controllers

- **N**: `acrobat.mppi` with `configs/sim/mppi_nominal.yaml` (swing-up cost, 768 samples,
  0.8 s horizon, 50 Hz), CPU.
- **E**: `acrobat.energy_control`, collocated energy pumping after Spong (1995): link 2 is driven
  to q2_ref = A·s·(2/π)·atan(q̇1/v0), s = clip(g·(E_up + m − E)/ΔE, −1, 1), with a PD loop
  (A = 2 rad, v0 = 0.3 rad/s, k_p = 3, k_d = 0.05, g = 10, m = 2 J). Pumping total energy
  (u ∝ ΔE·motor speed) does not work here: it only spins link 2 and friction eats the energy.
  The margin m is needed because link 2's own motion counts as energy; without it the shoulder
  stops ~20° short.

## Next for holding

1. E: drop the energy margin near the top (or brake) so the catch can engage.
2. Both: a catch that accounts for the elbow friction, and the robot changes in the balance
   report (tip mass, lower elbow friction).

## Files and reproduce

- `summary.md`, `runs.json` (config, per-run metrics), `baselines_today.png`,
  `runs/N_seed00.npz`, `runs/E_seed00.npz` (t, q, qd, applied torque, catch mode).
- Rerun (about 3.5 min on 10 cores):

```bash
python -m acrobat.cli.baselines_run --config configs/sim/baselines.yaml
```

Robot variants: `--tip-g 300 --elbow-friction 0.7`; faster checks: `--backend planar`.
