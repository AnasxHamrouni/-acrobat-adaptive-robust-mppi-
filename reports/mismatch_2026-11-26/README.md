# Swing-up with a deliberately wrong model (26 Nov 2026)

N (nominal MPPI) and E (energy controller) keep the nominal identified model
(`params/acrobat_plant.yaml`); only the simulated robot is changed, one parameter at a time
(`apply_mismatch` in `src/acrobat/cli/baselines_run.py`). MuJoCo, 10 seeds per cell, 20 s,
start hanging ±5°. "Reached" = shoulder within 10° of upright and link 2 within 30° of straight.
Runner: `python -m acrobat.cli.mismatch_sweep --param <param> --levels ... [--controllers N E] [--lam L]`.
Per-run data in `results/*/runs.json`, tables in `results/*/summary.md`.

## Results (runs that reached the top, of 10)

| Motor torque s (robot gives s × command) | 1.0 | 0.5 | 0.4 | 0.35 | 0.3 | 0.25 | 0.2 |
|---|---|---|---|---|---|---|---|
| N | 10 | 10 | 9 | 1 | 2 | 0 | 0 |
| E | 10 | 10 | 10 | 10 | 10 | 10 | 10 |

| Delay (model 4 ms) | 4 | 10 | 20 | 30 | 40 | 60 | 80 | 100 ms |
|---|---|---|---|---|---|---|---|---|
| N | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 7 |
| E | 10 | 10 | 10 | 0 | 0 | 2 | 1 | 1 |

| Friction (all joints × factor) | 0 | 0.5 | 1 | 1.5 | 2 | 3 | 4 | 6 |
|---|---|---|---|---|---|---|---|---|
| N | 10 | 10 | 10 | 10 | 8 | 3 | 0 | 0 |
| E | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 0 |

| Unknown payload at 18 cm | 0 | 25 | 50 | 100 | 150 | 200 | 300 | 400 g |
|---|---|---|---|---|---|---|---|---|
| N | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 9 |
| E | 10 | 10 | 10 | 10 | 10 | 8 | 10 | 9 |

- N fails when the robot can do less than the model promises (weaker motor, more friction):
  the shoulder gets near the top but link 2 arrives bent 20–120°; the planned late
  straightening needs torque that is not there.
- E fails when timing is off (delay ≥ 30 ms): its 250 Hz link-2 loop gets out of step with the
  shoulder and the pumping stalls 11–20° short.
- Unknown payload: both reach the top; N arrives faster than planned (0.65 → 3–3.7 rad/s) and
  is catchable less often (10/10 → 4–7/10).
- Inside the measured uncertainty (torque ±8 %, friction ~0.5–1.3×, delay 2–8 ms) both always reach the top.

## MPPI temperature λ (N only)

With the tuned λ = 0.1 the effective number of samples is 1 (the best of 768 is applied).
Sweep of λ, same tests:

| λ | Effective samples | Command change rms (N·m/20 ms) | Correct robot | Motor 0.4× | Motor 0.3× | Friction 3× |
|---|---|---|---|---|---|---|
| 0.1 | 1 | 2.37 | 10/10, 6.8 s | 9/10 | 2/10 | 3/10 |
| 10 | 5 | 1.91 | 10/10, 6.9 s | 8/10 | 2/10 | 2/10 |
| 20 | 26 | 1.64 | 10/10, 7.4 s | 7/10 | 2/10 | 2/10 |
| 30 | 65 | 1.38 | 9/10, 8.9 s | 4/10 | 1/10 | 0/10 |
| 50 | 175 | 1.01 | 10/10, 10.4 s | 0/10 | 0/10 | 2/10 |

Averaging smooths the commands but makes N slower and less robust (it washes out the decisive
pumping moves); λ = 0.1 is kept. σ was held at 1.6 for all λ.

## Videos

`videos/torque_scale_0.3_vs_1.0.{mp4,gif}`: seed 0, N and E with the correct motor and with
0.3× torque (`scripts/render_panels.py`).
