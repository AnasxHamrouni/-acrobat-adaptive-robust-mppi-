# Drive characterization tests D1 and D2 (designed 19 Nov 2026)

Purpose: solid, model-independent numbers for the drive, to replace two weak points of the
simulator: the torque per current count k (today only from the dynamic identification, ±8 %)
and the torque available at low speed (today a straight-line extrapolation below 12 rad/s,
giving ~0.97 N·m at standstill).

| Test | What it measures | Setup | Time |
|---|---|---|---|
| D1 static torque calibration | k at standstill (scale), its linearity, the current the drive really delivers at standstill (measured vs commanded), direction difference | link 1 clamped, link 2 tied to the spring scale | ~15 min |
| D2 high-current spin-ups | torque-speed limit from 0 to top speed (deliverable current vs speed) | link 1 clamped, link 2 free | ~5 min |

Safety (both): link 1 clamped hanging, hands clear of link 2, e-stop in hand. Every run aborts on
shoulder motion, encoder stall, link-2 speed, bus over-voltage; D1 also aborts if link 2 turns
more than 15° (string slipped or broke). Currents stay below the 1024-count software cap.
Watch the motor temperature by hand between D1 levels above 600 counts (it is stalled).

## Before you start

- Jetson: `cd ~/Documents/Thesis/-acrobat-adaptive-robust-mppi- && source .venv/bin/activate && git pull`
- Pi encoder stream running (`orbis_stream.py --send`), can0 up, drive powered.
- Link 1 clamped firmly hanging straight down (as for the staircase test).

## D1: static torque calibration with the spring scale

What you need: the hanging scale (zero it lying horizontally), thin non-stretching string
(fishing line or kevlar), a ruler, tape.

1. Tie the string to link 2's distal hole (or wrap and tape it near the tip). Measure the
   distance **r from the elbow axis to the string's attachment point** to the millimetre
   (about 0.20 m at the distal hole).
2. Let link 2 hang straight down. Run the string **horizontally** to the scale and hook the scale
   to a fixed point (frame, table leg), so the string is taut, horizontal and at a right angle
   to link 2. Link 2 must still hang (almost) vertical.
3. Decide which way the motor must pull to tension the string: that is `--direction +1` if a
   positive command turns link 2 toward the scale, otherwise `-1`. If unsure, start with
   `--levels 50` and watch: the wrong direction slackens the string, link 2 turns away and the
   run aborts at 15° — harmless.
4. Run (replace 0.200 with your r):

```bash
acrobat-ident-run torque-cal --config configs/default.yaml --direction 1 --radius-m 0.200 --tilt-limit-deg 0 --shoulder-limit-deg 9 --speed-limit 3 --stale-ms 150 --confirm-live --confirm-ident
```

   At each level the tool prints the expected reading, holds the current for 4 s, then asks for
   the reading. **Read the scale during the last 2 s of the hold** and type it in kg (Enter
   skips a level, `q` stops; readings so far are kept). Levels: 50 → 1000 counts.
5. Move the string and scale to the other side of link 2 and run again with the other
   `--direction`.
6. Optional repeat for repeatability: add `--repeat 2` (or run both directions once more later,
   when the motor is warm).

Note the session folders it prints (`data/<date>/ident_torquecal_HHMMSS`).

## D2: high-current spin-ups (torque-speed curve down to standstill)

Remove the string; link 2 free, hanging. Link 1 still clamped.

```bash
acrobat-ident-run hold --config configs/default.yaml --levels 450 600 800 1000 --hold-s 1.0 --rest-s 4 --tilt-limit-deg 0 --shoulder-limit-deg 9 --speed-limit 40 --stale-ms 150 --confirm-live --confirm-ident
```

Link 2 spins up to top speed in each direction at each level (about 50 s). Run it twice: the
spin-up from 0 to 12 rad/s takes only tens of milliseconds, so two runs give more points.

## Analysis (no hardware; I can run it)

```bash
acrobat-characterize torque-cal data/<date>/ident_torquecal_<dir+> data/<date>/ident_torquecal_<dir-> --out data/<date>/char_torquecal
acrobat-characterize drive data/<date>/ident_hold_<D2 run> --out data/<date>/char_spinup
```

D1 reports k (all readings, and per direction with an offset), its R² and residuals, k relative
to the identified 0.00223 N·m/count, measured/commanded current per level, the highest current
and torque reached at standstill and the first command where the drive no longer delivers what
is commanded. D2 adds the deliverable current against speed. Together they give the simulator
a measured torque-speed limit over the whole speed range.
