# Hardware characterization, 18 Nov 2026

Drive, friction and base-vibration tests on the Acrobot rig, run after the two-day identification
(`params/identified_model_2026-11-14.yaml`, plant `params/acrobat_plant.yaml`). Extra evidence for
the thesis: how far the identified friction holds at high speed, where the drive runs out of torque,
and whether base motion explains the model error.

Parameters used in the analysis: p2 = 0.00244 kg·m², p5 = 0.118 N·m, k = 0.00223 N·m/count
(two-day fit). Friction is reported at link 2 and includes the motor and belt.

## Tests

| Test | Setup | Run | Data |
|---|---|---|---|
| A. Friction staircase | link 1 clamped hanging; current 300 → 50 counts in 3 s steps, then coast; both directions (89 s) | `acrobat-ident-run stairs` | `raw/ident_stairs_120300` |
| B1. Powered coast-down | link 1 clamped; ±300 counts for 8 s, then zero current | `acrobat-ident-run hold --levels 300 --hold-s 8 --rest-s 2` | `raw/ident_hold_120532` |
| B2. Unpowered coast-down (×2) | as B1, operator presses the e-stop at top speed | same command | Pi encoder log, `raw/pi_estop_samples.csv.gz` (12:07:07 and 12:09:24 MSK) |
| C. Base vibration | link 1 free; phone (phyphox, "Acceleration without g", 100 Hz) taped flat on the base; fit excitation 150 counts, 0.7/0.85/0.95/1.1 Hz, 60 s | `acrobat-ident-run profile` | `raw/phone_122032`, `raw/ident_profile_122039` |

The e-stop runs left no Jetson log (a bug fixed in commit c79f52c: the CAN timeout after the e-stop
escaped before the logs were written). The Pi's own encoder log covers them; the slice in `raw/` is
the two 30 s windows around the e-stops.

Shoulder motion during the clamped tests: 1.2° (A) and 0.6° (B1), so the clamp held.

## Results

**Friction against speed (A, `plots/stairs_friction_vs_speed.png`).** Steady speed per current level,
friction = k·i (measured current) averaged over whole turns so gravity cancels.

| Speed (rad/s) | Friction (N·m) |
|---|---|
| ±16–18 | 0.18 |
| ±23–26 | 0.20 |
| ±27.4–28.7 | 0.21–0.24 |

Line fit: viscous 0.004 N·m·s/rad, Coulomb 0.11 N·m (rms 0.009 N·m). The identified
velocity-strengthening model (b = 0.005, fc = 0.123) is about 15% high at speed; the constant model
(b = 0.0094, fc = 0.079) is 30–50% high. Commands of 70 counts and below stall link 2 (gravity plus
static friction exceed k·i), so the low-speed end comes only from the identification.

**Top speed and torque-speed limit (A, B1, `plots/hold_torque_speed.png`).** Link 2 reaches
28.7 rad/s (positive) and 27.4 rad/s (negative) for every command from 100 to 300 counts; there the
drive delivers only about 100 counts, which balances friction. The limit is the supply voltage
(back-EMF), not the command. The 14 Nov limit line i ≈ 230 − 4.4|ω| gives 104 counts at 28.7 rad/s,
consistent with this end point; the slope below about 25 rad/s is not pinned by these runs
(spin-up fit from B1: i ≈ 436 − 11.6|ω|).

**Coast-downs (B1, B2, `results/coast_averages.json`).** Mean friction over the whole coast from
25 rad/s to rest:

| Coast | Time | Angle | Mean friction |
|---|---|---|---|
| Powered, zero current | 0.41 s | 6.4 rad | 0.12 N·m (+ about 0.05 N·m of residual drive current) |
| E-stop 12:07 | 0.19 s | 2.6 rad | 0.39 N·m |
| E-stop 12:09 | 0.26 s | 2.4 rad | 0.23 N·m |

With the drive off the motor brakes harder than when powered at zero current (probably the drive
shorting the windings; not confirmed). Control always runs powered, so this matters only for safety:
an e-stop stops link 2 within about 0.3 s and half a turn. Single coasts are short, so these numbers
are rough; the per-band friction from one coast is too noisy to use.

**Base vibration (C, `results/phone_vibration.json`).** Horizontal acceleration RMS during the
excitation (idle in brackets), and the equivalent shoulder torque (p4/g)·a:

| Band | Acceleration (m/s²) | Shoulder torque (N·m) | Share of the 0.15 N·m shoulder residual |
|---|---|---|---|
| 0.3–3 Hz | 0.007 (0.002) | 0.003 | 2% |
| 3–15 Hz | 0.027 (0.004) | 0.010 | 7% |
| 15–50 Hz | 0.050 (0.007) | 0.018 | 12% |

Base motion is ruled out as a cause of the model error: in the band where the arm moves it is 2% of
the residual, and the higher bands lie above the 6 Hz fit filter. Limits: the phone measures
translation, not base tilt; the idle baseline is 4 s (the run started about 5 s after recording).

## Consequences for the simulator (implemented 18 Nov)

- The plant uses the identified velocity-strengthening friction. Scaling it down to the staircase
  made the day-2 held-out prediction worse (link 2 at 0.8 s: 8.7° → 14.8° median), so it is kept
  as identified; it is about 15% high above 16 rad/s and the friction ranges cover that.
- Supply-voltage limit on the motor torque (simulators and GPU kernel):
  τ_m ∈ [−0.972 − 0.0259·ω_m, 0.972 − 0.0259·ω_m] N·m, from the spin-up line above. With the
  identified friction the clamped model reaches 27.5 rad/s (rig 27.4–28.7). Below 12 rad/s the
  line is extrapolated (stall ≈ 0.97 N·m, about 1.5 A from 24 V for a DC motor).

## Reproduce

The CSV files are gzip-compressed. Unpack a run before using `acrobat-characterize`:

```bash
R=reports/hardware_characterization_2026-11-18; W=/tmp/char; mkdir -p $W
for r in ident_stairs_120300 ident_hold_120532; do mkdir -p $W/$r; cp $R/raw/$r/summary.json $W/$r/; for f in commands encoders; do gunzip -c $R/raw/$r/$f.csv.gz > $W/$r/$f.csv; done; done
acrobat-characterize drive $W/ident_stairs_120300 --out $W/out_stairs
acrobat-characterize drive $W/ident_hold_120532 --out $W/out_hold
gunzip -c $R/raw/phone_122032/raw_data.csv.gz > $W/phone.csv
acrobat-characterize phone $W/phone.csv --idle-s 4 --out $W/out_phone
python scripts/characterize_coasts.py --powered-run $R/raw/ident_hold_120532 --pi-log $R/raw/pi_estop_samples.csv.gz \
  --window 1794992815 1794992845 "e-stop 12:07" --window 1794992950 1794992980 "e-stop 12:09"
```
