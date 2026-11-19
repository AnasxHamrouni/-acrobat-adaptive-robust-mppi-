# Baselines N, E, X on the updated model, 19 Nov 2026

Same protocol as `reports/baselines_2026-11-18` (MuJoCo, 20 s, 10 seeds per controller and
robot version, start hanging ±5°, "at the top" = shoulder within 10° and link 2 within 30°,
shared LQR catch for N and E, X with its paper's own LQR and switch), on the model updated with
the 19 Nov drive measurements (commit 9e54424, `reports/drive_characterization_2026-11-19`):
torque per count 0.0028 N·m (was 0.00223), identification refitted at that k, and the measured
torque-speed table (full command at standstill, 2.87 N·m; was a line giving 0.97 N·m).
This report supersedes the 18 Nov numbers.

![results](baselines_by_robot.png)

Videos (MuJoCo, seed 0, 20 s): one per robot version with N (tuned), E (retuned) and X side by side,
`videos/sim_today.gif`, `sim_tip100.gif`, `sim_tip200.gif`, `sim_tip300.gif`; and
`mujoco_N_E_today_vs_300g.gif` (N before tuning and retuned E, today and +300 g).

The robot versions differ only by a point mass on link 2 at 18 cm from the elbow; link 1, the
belt drive and its measured torque limit, all friction values, the delay and the encoders are
the same in every version.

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
| **Today** | **E retuned** | **10/10** | **7.2 [6.9–8.6]** | 0.16 [0.16] | – |
| +100 g tip | E retuned | 10/10 | 4.8 [4.6–5.7] | 0.08 [0.20] | 3/10 (passing) |
| +200 g tip | E retuned | 10/10 | 4.4 [3.4–6.0] | 0.09 [1.12] | 1/10 |
| **+300 g tip** | **E retuned** | **10/10** | **4.4 [3.7–6.1]** | **14.9 [16.1]** | **10/10** |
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
- **E** (my adapted energy controller), with its old settings, reached the top but rarely held.
  **Retuned on this model** (below) it reaches the top on today's robot in 7.2 s and holds the
  +300 g robot to the end in 10/10, like N. **X** (the published method) still never reaches the top.

## Retuning E (19 Nov)

Only E's own settings were tuned; the shared LQR catch and N are unchanged. Planar sweeps
(288 + 216 settings × 3–4 seeds), then a MuJoCo sweep around the best (54 settings × 6 seeds,
`e_sweep_mujoco_results.json`), judged on reaching the top on today's robot first and holding the
+300 g robot second. New defaults (`acrobat.energy_control.EnergyConfig`): energy margin 0.55 J
faded out over the last 90° of the shoulder's approach, link-2 swing faded over the last 45°,
k_d 0.15, command clip 2.87 N·m (the drive's cap; was 1 N·m). Trade-off: tuned for 300 g, the
200 g robot now holds only 1/10 (6/10 with the intermediate setting). The planar model held
4/4 where MuJoCo held 5/10 for the intermediate setting: the two treat friction near zero speed
differently (MuJoCo's is sticking dry friction), so the final choice was made in MuJoCo.
Tuning effort: E got a dedicated sweep on this model; N was not retuned (same settings as 18 Nov).

## Tuning N (19 Nov)

Same goal as for E (reach the top on today's robot first, hold the +300 g robot second). MPPI's
samples (768) and horizon (40 × 20 ms) stay fixed: that is the Jetson's real-time budget. Planar
sweep of temperature λ, sampling noise σ and the swing-up energy weight (27 settings × 2 robots
× 3 seeds, `n_sweep_planar_results.json`): every setting reached and held 3/3; the old settings
were the slowest there. The three fastest were run with the full protocol in MuJoCo
(`n_candidates_mujoco.txt`):

| Robot | Old (λ 0.045, σ 1.0) | **A (λ 0.1, σ 1.6), adopted** | B (λ 0.02, σ 1.6, w_energy 0.4) | C (λ 0.02, σ 0.6, w_energy 1.6) |
|---|---|---|---|---|
| Today: time to reach, median | 6.7 s | **6.8 s** | 7.9 s | 6.7 s |
| +200 g: held to the end | 5/10 | **6/10** | 8/10 | 5/10 |
| +300 g: time to reach | 2.8 s | **2.6 s** | 4.4 s | 3.8 s |
| +300 g: held to the end (median time at top) | 10/10 (15.2 s) | **10/10 (16.3 s)** | 10/10 (12.9 s) | 10/10 (16.0 s) |

All reach the top 10/10 on every version. In MuJoCo the old settings were already close to the
best; A is slightly better with 300 g and no worse elsewhere. Saved as
`configs/sim/mppi_swingup_tuned.yaml` (used by `configs/sim/baselines.yaml`; `mppi_nominal.yaml`
is unchanged for the regulate and pump tasks). Tuning effort: E had more settings (it is cheap
to simulate), N fewer but the same criteria and the same MuJoCo confirmation.

## Final comparison (MuJoCo, 10 seeds, tuned N and retuned E)

| Robot | N reach (time) | N held to end | E reach (time) | E held to end | X reach |
|---|---|---|---|---|---|
| Today | 10/10 (6.8 s) | – | 10/10 (7.2 s) | – | 0/10 |
| +100 g | 10/10 (3.6 s) | 1/10 | 10/10 (4.8 s) | 3/10* | 0/10 |
| +200 g | 10/10 (4.3 s) | 6/10 | 10/10 (4.4 s) | 1/10 | 0/10 |
| +300 g | 10/10 (2.6 s) | **10/10** | 10/10 (4.4 s) | **10/10** | 0/10 |

\* passing over the top at 20 s rather than held (time at top 0.08 s median).

## Is X reliable?

Verified in `x_verification/README.md`: the code reproduces the paper's simulation and its
experimental finding (switch at 13.7 s vs 13.8 s with Er = 0.5 J). On the paper's robot, adding our
friction or delay can be fixed with the paper's remedy (larger Er); adding our torque limit or our
link-2 geometry cannot. X fails here because of the robot, not the implementation.

## Open items

- GPU kernel parity for the new torque-speed table not yet run on the Jetson (offline).
- X stays as published (no tuning beyond the paper's rules and the in-method search on 18-19 Nov).
- The model accelerates ~20 % faster than the rig in the first ~20 ms of a current step (the
  drive's current loop lags; not modelled).

## Reproduce

```bash
python -m acrobat.cli.baselines_run --tip-g 0     # and --tip-g 100 / 200 / 300
```
