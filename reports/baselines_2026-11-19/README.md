# Baselines N, E, X on the updated model, 19 Nov 2026

Same protocol as `reports/baselines_2026-11-18` (MuJoCo, 20 s, 10 seeds per controller and
robot version, start hanging ±5°, "at the top" = shoulder within 10° and link 2 within 30°,
shared LQR catch for N and E, X with its paper's own LQR and switch), on the model updated with
the 19 Nov drive measurements (commit 9e54424, `reports/drive_characterization_2026-11-19`):
torque per count 0.0028 N·m (was 0.00223), identification refitted at that k, and the measured
torque-speed table (full command at standstill, 2.87 N·m; was a line giving 0.97 N·m).
This report supersedes the 18 Nov numbers.

![results](baselines_by_robot.png)

| Robot | Controller | Reached | Time to reach, median [range] (s) | Time at top before falling, median [max] (s) | At top at 20 s |
|---|---|---|---|---|---|
| Today | N | 10/10 | 6.7 [6.0–8.6] | 0.20 [0.29] | (passing over) |
| Today | E | 10/10 | 8.1 [7.3–8.8] | 0.13 [0.16] | (passing over) |
| Today | X | 0/10 | – | – | – |
| +100 g tip | N | 10/10 | 3.5 [3.4–5.1] | 0.38 [1.13] | 1/10 |
| +100 g tip | E | 10/10 | 5.8 [5.3–7.3] | 0.15 [0.15] | 0/10 |
| +200 g tip | N | 10/10 | 2.9 [2.4–5.8] | 0.97 [4.13] | 5/10 |
| +200 g tip | E | 10/10 | 5.2 [4.3–6.7] | 0.14 [0.48] | 2/10 |
| **+300 g tip** | **N** | **10/10** | **2.8 [2.3–4.1]** | **15.2 [16.4]** | **10/10** |
| +300 g tip | E | 10/10 | 6.2 [4.7–7.7] | 0.08 [14.8] | 2/10 |
| every version | X | 0/10 | – | – | – |

Tip mass = point mass on link 2 at 18 cm from the elbow. X has no points in the plot (it never
reaches the top).

## What changed with the measured drive

- **Reaching the top is faster**: N 6.7 s on today's robot (was 9.0 s), 2.8–3.5 s with a tip
  mass; E 8.1 s (was 8.7 s).
- **Today's robot still cannot hold the top** with any controller. The stronger drive does not
  help: the limit is the geometry (link 2's centre of mass 3.3 cm from the elbow) and the elbow
  friction, which is ~20 % larger in absolute terms now.
- **A 300 g tip mass is needed for a reliable hold** (N 10/10 to the end). 200 g now holds in
  5/10 (was 10/10 with the old model), so 200 g is marginal.
- **E** (my adapted energy controller) reaches the top on every version but rarely holds: its
  arrival settings were tuned on the old model and the 300 g robot. **X** (the published method)
  still never reaches the top.

## Open items

- GPU kernel parity for the new torque-speed table not yet run on the Jetson (offline).
- E's arrival (energy margin, link-2 fade) should be retuned on the updated model before the
  final comparison; X stays as published.
- The model accelerates ~20 % faster than the rig in the first ~20 ms of a current step (the
  drive's current loop lags; not modelled).

## Reproduce

```bash
python -m acrobat.cli.baselines_run --tip-g 0     # and --tip-g 100 / 200 / 300
```
