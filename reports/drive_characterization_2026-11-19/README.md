# Drive characterization, 19 Nov 2026 (tests D1 and D2)

Tests from `docs/drive-characterization-tests.md`, run on the rig with link 1 clamped.

## D1: static torque calibration (spring scale)

Link 2 tied at r = 0.20 m (verified) by a horizontal string to a hanging scale (checked with
5 kg); 50 → 1000 counts, read in the last 2 s of each 4 s hold. Analysis:
`acrobat-characterize torque-cal`, with k·i_meas = s·F·r·cos φ + p5·sin φ.

| Session | Direction | k (N·m/count) | Offset | rms |
|---|---|---|---|---|
| ident_torquecal_103009 | + | 0.00283 | −0.02 N·m | 0.019 N·m |
| ident_torquecal_104723 (repeat) | − | 0.00280 | +0.03 N·m | 0.068 N·m |
| both, through the origin | | **0.00277** (R² 0.9986) | | 0.053 N·m |

`plots/torque_calibration_final.png`, `results/torque_calibration_final.json`.

- **k = 0.0028 N·m/count**, used by the plant since 19 Nov. The dynamic identification gave
  0.00223–0.00237: on this robot the motor torque reaches link 1 only through the weak coupling,
  so the identification cannot fix the absolute torque scale. Refitting the two-day data with
  k = 0.0028 is as good or better (shoulder residual 0.145 vs 0.150 N·m; link-2 residual relative
  to the torque scale 0.042 vs 0.046; `results/identification_refit_k0.0028.json`).
- **The drive delivers the full command at standstill** (measured/commanded 1.000 up to 1000
  counts, both directions). The earlier 0.97 N·m standstill limit (a straight line extrapolated
  from near top speed) was wrong.
- Static friction ~0.13 N·m (k rises with level below ~300 counts).
- The first negative-side sessions (101121, 102520) read 47 % high. The spin-ups below show the
  drive is symmetric (equal start-up acceleration per count within 0.5 % at 450 counts), so they
  had a different string geometry; excluded (`results/torque_calibration_first_negative_side.json`
  kept for the record).

## D2: high-current spin-ups

`acrobat-ident-run hold --levels 450 600 800 1000 --hold-s 1.0 --rest-s 4`, twice
(ident_hold_103532, ident_hold_103633). Link 2 reaches 29.8–30.0 rad/s (median 28.6 rad/s on
the plateau; link 2's weight makes it oscillate).

Measured current (median per speed band) for each command:

| Command | 2–5 rad/s | 5–8 | 8–12 | 12–16 | 16–20 | 20–24 | 24–27 | 27–31 |
|---|---|---|---|---|---|---|---|---|
| ±450 | 370 | 400 | 408 | 404–432 | 400 | 150–362 | 122 | 110 |
| ±600 | 475–513 | 520–528 | 536–560 | 546 | 423–531 | 191–338 | 115 | 105–123 |
| ±800 | 614–618 | 655–691 | 720 | 670 | 536–638 | 162–414 | 111–143 | 115 |
| ±1000 | 782–787 | 828–852 | 766–801 | 690–758 | 557–597 | 146–356 | 109–116 | 99–120 |

The 200 Hz current readings lag the very fast transient above ~18 rad/s, so the high-speed part
of the plant's torque-speed table was fitted to the measured speed-time curves instead
(`results/fit_torque_speed_table.py`, `torque_speed_table_fit.json`): times to 24–27 rad/s
within ~10–20 ms, top speed 29.3 vs 28.6 rad/s. In the first ~20 ms the model accelerates
~20 % faster than the rig (current-loop lag, not modelled).

Plant table (`params/acrobat_plant.yaml`, `actuator.torque_speed_limit`), counts along the motion:

| speed (rad/s) | 0 | 6.5 | 10 | 14 | 18 | 21 | 24 | 27 | 30 | 33 |
|---|---|---|---|---|---|---|---|---|---|---|
| current (counts) | 1024 | 840 | 790 | 684 | 515 | 382 | 323 | 200 | 77 | 0 |
| torque (N·m, k = 0.0028) | 2.87 | 2.35 | 2.21 | 1.92 | 1.44 | 1.07 | 0.90 | 0.56 | 0.22 | 0 |

## Files

- `raw/`: sessions and runs (gzip CSV). Torque-cal levels keep `commands.csv` (angles at every
  tick) and `summary.json`; their `encoders.csv` were dropped (the shared receiver logged the
  whole session into every level).
- `results/`, `plots/`: analysis outputs and the scripts for the refit and the table fit.
