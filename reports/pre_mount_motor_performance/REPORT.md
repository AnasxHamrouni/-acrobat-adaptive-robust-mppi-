# Acrobat Pre-Mount MS12025 V3 Motor Performance Benchmark

*High-fidelity handbook for later adaptive robust MPPI — internal motor angle only.*

> **Scope and safety.** INTERNAL MOTOR ANGLE ONLY — decoded from 0x92. These results do not establish output-shaft, elbow-joint, shoulder, torque, power, efficiency, or thermal-limit accuracy. 0x81 is a verified stop command, not active hold or braking.

These bench tests quantify motor-side delay, tracking, speed envelope, reversals, stop/coast uncertainty, and unloaded repeatability. They do **not** identify complete underactuated elbow-to-shoulder Acrobat dynamics.

## Executive findings

1. 7 of 7 curated live runs completed every planned trial (286 / 286 trials). All handbook runs used schema v2 timestamps. Aborted debug sessions were excluded from this set.

2. Command-to-motion delay (first |Δangle| ≥ 0.02° after 0xA8) had mean 0.0552 s (min 0.00238 s, max 0.108 s, n=281). An MPPI prediction horizon should budget at least the observed maximum delay, not assume instantaneous 0xA8 response.

3. Achieved speed magnitude mean(|v|) over active-motion 0x92 windows was 30 deg/s (range 3.98–97.5 deg/s, n=281). Signed means were 29.4 deg/s clockwise and -30.6 deg/s counterclockwise. These must stay separate; averaging them together is not a speed metric.

4. Commanded speed was not a reliable achieved-speed bound at the high end. Unloaded internal-angle speed saturated well below 120 deg/s: 5° @ 20 deg/s commanded → 8.78 deg/s achieved; 30° @ 50 deg/s commanded → 36.7 deg/s achieved; 90° @ 120 deg/s commanded → 93.4 deg/s achieved. Tight tracking held at 5–10 deg/s on 30–90° travels, and 20 deg/s was close to commanded on those longer moves. Short 5° steps undershoot because the motion window is too brief to reach the commanded slope.

5. Direction asymmetry (mean positive minus mean negative active increment error) was -1.73 deg. Treat clockwise and counterclockwise 0xA8 mapping as mildly biased, not identical.

6. Reversal-leg delay mean was 0.0548 s (n=183), similar to start delay. Direction changes are stacked 0xA8 increments, not a braking reverse.

7. Ten seconds after 0x81, internal-angle relaxation ranged -1.19 to 1.23 deg (mean -0.0233 deg, n=64). 0x81 is stop/coast, not a hold and not a brake. MPPI must not model it as clamping the joint.

8. Reliability abort count on this curated live set was 0. That does not include earlier telemetry-loss aborts left in the raw archive and excluded from handbook bounds.

9. Pooled active-command error spans tens of degrees because mid-motion stop trials never finish the requested increment. Completed long travels (especially 90°) show ~0.01° increment error. Do not use the pooled min/max active error as a tracking specification.

## Conclusions for later MPPI

- Use incremental 0xA8 as the motor command primitive for later Acrobat MPPI; do not switch to undocumented torque, velocity-mode, or absolute-position opcodes on this bench.
- Delay-compensate with the measured 0xA8-to-motion latency (budget the observed maximum, ~0.11 s on this dataset).
- Treat ~20 deg/s as the well-tracked unloaded speed for cost weights. Do not ingest commanded 50 or 120 deg/s as achieved capability; observed magnitude saturated near 90–97 deg/s on 90° / 120 deg/s trials.
- Keep signed +/− velocity bounds separate. Never reintroduce a combined signed achieved-speed number (the prior −0.0013 deg/s figure is invalid).
- After 0x81, expect small continued motion (order 1° at 10 s), not a clamp. There is no verified braking performance.
- These bounds are unloaded internal-motor-angle priors only. Elbow-to-shoulder Acrobat dynamics, gearbox/output-shaft kinematics, torque, current, and thermal derating still require mounted-robot instrumentation.

## Velocity estimation and aggregation

Internal-motor-angle velocity is **directional** (clockwise positive) and is derived from timestamped internal `0x92` samples using the documented windowed ordinary-least-squares / local-regression slope. Mixing positive and negative signed velocities into one combined average **cancels** and can yield a near-zero number that is not motor speed.

The prior report's operating-envelope field **Achieved vel. (deg/s) ≈ -0.0013** is **invalid as a speed-performance metric** and **must not** be used as an MPPI bound.

This report summarizes speed using:

- **Achieved speed magnitude** = `mean(|v|)` over the documented active-motion interval (`phase=motion`) only.
- **Direction-stratified signed means** for positive and negative trials separately.
- Pre-command, settle, post-stop, and near-zero/no-motion windows are excluded.

Achieved speed is estimated from internal motor-angle samples; **not** output-shaft speed.

## Test matrix

| Run | Type | Planned | Completed | Dry-run | OK | Abort |
|---|---|---:|---:|---|---|---|
| `extended_large_step_response_154027` | extended_large_step_response | 30 | 30 | False | True | — |
| `extended_moderate_endurance_161412` | extended_moderate_endurance | 40 | 40 | False | True | — |
| `extended_multi_revolution_reversal_163642` | extended_multi_revolution_reversal | 64 | 64 | False | True | — |
| `extended_reversal_cycles_155054` | extended_reversal_cycles | 120 | 120 | False | True | — |
| `extended_stop_response_160943` | extended_stop_response | 12 | 12 | False | True | — |
| `extended_travel_speed_sweep_151931` | extended_travel_speed_sweep | 18 | 18 | False | True | — |
| `extended_travel_speed_sweep_162357` | extended_travel_speed_sweep | 2 | 2 | False | True | — |

### Amplitude × speed × direction coverage

| |A| (deg) | Speed (deg/s) | Direction | N |
|---:|---:|---|---:|
| 5.0 | 5.0 | negative | 1 |
| 5.0 | 5.0 | positive | 1 |
| 5.0 | 10.0 | negative | 1 |
| 5.0 | 10.0 | positive | 1 |
| 5.0 | 20.0 | negative | 1 |
| 5.0 | 20.0 | positive | 1 |
| 15.0 | 10.0 | negative | 1 |
| 15.0 | 10.0 | positive | 1 |
| 15.0 | 20.0 | negative | 1 |
| 15.0 | 20.0 | positive | 1 |
| 30.0 | 5.0 | negative | 13 |
| 30.0 | 5.0 | positive | 13 |
| 30.0 | 10.0 | negative | 33 |
| 30.0 | 10.0 | positive | 33 |
| 30.0 | 20.0 | negative | 13 |
| 30.0 | 20.0 | positive | 13 |
| 30.0 | 50.0 | negative | 1 |
| 30.0 | 50.0 | positive | 1 |
| 60.0 | 5.0 | negative | 12 |
| 60.0 | 5.0 | positive | 12 |
| 60.0 | 10.0 | negative | 12 |
| 60.0 | 10.0 | positive | 13 |
| 60.0 | 20.0 | negative | 13 |
| 60.0 | 20.0 | positive | 13 |
| 90.0 | 5.0 | negative | 2 |
| 90.0 | 5.0 | positive | 2 |
| 90.0 | 10.0 | negative | 2 |
| 90.0 | 10.0 | positive | 2 |
| 90.0 | 20.0 | negative | 2 |
| 90.0 | 20.0 | positive | 2 |
| 90.0 | 120.0 | negative | 32 |
| 90.0 | 120.0 | positive | 32 |

## MPPI motor-bench bounds

| Bound | Mean | Min | Max | N | Unit |
|---|---:|---:|---:|---:|---|
| `internal_angle_delay_s` | 0.0552 | 0.00238 | 0.108 | 281 | s |
| `active_command_error_deg` | -0.108 | -30.1 | 30.3 | 281 | deg |
| `achieved_velocity_signed_positive_dps` | 29.4 | 3.94 | 96.1 | 141 | deg/s |
| `achieved_velocity_signed_negative_dps` | -30.6 | -97.5 | -4.13 | 140 | deg/s |
| `achieved_speed_magnitude_dps` | 30 | 3.98 | 97.5 | 281 | deg/s |
| `speed_magnitude_tracking_error_dps` | -6.48 | -39.4 | 0.833 | 281 | deg/s |
| `acceleration_proxy_dps2` | -52 | -684 | 714 | 281 | deg/s^2 |
| `direction_asymmetry_deg` | -1.73 | -1.73 | -1.73 | 1 | deg |
| `reversal_delay_s` | 0.0548 | 0.00265 | 0.108 | 183 | s |
| `stop_relaxation_deg` | -0.0233 | -1.19 | 1.23 | 64 | deg |
| `reliability_abort_count` | 0 | 0 | 0 | 1 | count |

## Validated operating envelope (magnitude rows)

Combined rows report **Achieved speed magnitude mean** (`mean(|v|)` on `phase=motion`). Direction-stratified signed velocities are in the tables JSON. A signed combined average is never shown as achieved motor speed.

### Raw CSV schema versions

- **Schema v1** (legacy): some completed live runs wrote `phase=motion` samples with **blank** `timestamp_monotonic_s` / `timestamp_utc`. Those runs remain valid for **angle-only** metrics. Time-based velocity and delay are `unavailable_missing_timestamps` and must not be fabricated.
- **Schema v2**: every event and `0x92` sample row has monotonic and UTC timestamps.

| Amplitude (deg) | Commanded (deg/s) | N | |error| mean (deg) | Delay mean (s) | Achieved |v| mean (deg/s) | Tracking error mean (deg/s) |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 5 | 2 | 0.01 | 0.08059 | 4.062 | -0.9382 |
| 5 | 10 | 2 | 0.015 | 0.05456 | 7.42 | -2.58 |
| 5 | 20 | 2 | 0.01 | 0.05529 | 8.778 | -11.22 |
| 15 | 10 | 2 | 0 | 0.05517 | 9.298 | -0.7017 |
| 15 | 20 | 2 | 0.005 | 0.05489 | 17.11 | -2.893 |
| 30 | 5 | 26 | 1.179 | 0.05889 | 4.991 | -0.008621 |
| 30 | 10 | 66 | 0.4867 | 0.05268 | 9.739 | -0.2614 |
| 30 | 20 | 26 | 1.225 | 0.04703 | 18.93 | -1.068 |
| 30 | 50 | 2 | 0.03 | 0.05471 | 36.66 | -13.34 |
| 60 | 5 | 24 | 1.242 | 0.06779 | 5.09 | 0.09012 |
| 60 | 10 | 25 | 2.38 | 0.05479 | 10.08 | 0.07708 |
| 60 | 20 | 26 | 2.333 | 0.05302 | 19.53 | -0.4727 |
| 90 | 5 | 4 | 0.01 | 0.06736 | 5.116 | 0.1162 |
| 90 | 10 | 4 | 0.01 | 0.05496 | 10.04 | 0.04276 |
| 90 | 20 | 4 | 0.01 | 0.05506 | 19.73 | -0.2724 |
| 90 | 120 | 64 | 0.009688 | 0.05439 | 93.4 | -26.6 |

## Implications for later elbow motor use in Acrobat

Use `0xA8` as the tested incremental primitive. After `0x81`, do not assume a verified hold. Bounds in `derived/mppi_motor_bench_bounds.json` are preliminary internal-motor-angle ranges only.

## Limitations

- internal motor angle only; no output-shaft or elbow-joint reference
- shoulder encoder not yet mounted
- no supply-current or motor-temperature logging
- no calibrated load/torque fixture
- `0x81` is stop, not active hold or braking
- velocity is estimated from timestamped `0x92` samples (schema v2)
- handbook excludes aborted debug runs; those remain in the Pi `data/` archive

## Next instrumentation

- external elbow/output reference
- shoulder encoder after mounting
- supply current and motor temperature
- calibrated load/torque fixture

