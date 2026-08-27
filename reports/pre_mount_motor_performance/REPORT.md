# Acrobat Pre-Mount MS12025 V3 Motor Performance Benchmark

> **Scope and safety.** INTERNAL MOTOR ANGLE ONLY — decoded from 0x92. These results do not establish output-shaft, elbow-joint, shoulder, torque, power, efficiency, or thermal-limit accuracy. 0x81 is a verified stop command, not active hold or braking.

These bench tests are preparatory for robust adaptive MPPI: they quantify motor-side delay, response, speed, reversals, stop uncertainty, and repeatability. They do not identify the complete underactuated elbow-to-shoulder dynamics.

## Velocity estimation and aggregation

Internal-motor-angle velocity is **directional** (clockwise positive) and is derived from timestamped internal `0x92` samples using the documented windowed ordinary-least-squares / local-regression slope. Mixing positive and negative signed velocities into one combined average **cancels** and can yield a near-zero number that is not motor speed.

The prior report's operating-envelope field **Achieved vel. (deg/s) ≈ -0.0013** is **invalid as a speed-performance metric** and **must not** be used as an MPPI bound. That figure is a sign-cancelled mix of opposing directions (and, on some runs, settle/post-stop samples), not achieved motor velocity.

This report summarizes speed using:

- **Achieved speed magnitude** = `mean(|v|)` over the documented active-motion interval (`phase=motion`) only.
- **Direction-stratified signed means** for positive and negative trials separately.
- Pre-command, settle, post-stop, and near-zero/no-motion windows are excluded. If that interval cannot be determined, velocity is reported unavailable with a quality warning rather than fabricated.

Achieved speed is estimated from internal motor-angle samples; **not** output-shaft speed.

### Raw CSV schema versions

- **Schema v1** (legacy): some completed live runs wrote `phase=motion` samples with **blank** `timestamp_monotonic_s` / `timestamp_utc`. Those runs remain valid for **angle-only** metrics (settled increment, active error). Time-based velocity, delay, rise, and agility metrics are `unavailable_missing_timestamps` and must not be fabricated. Do not modify those raw files.
- **Schema v2** (`raw_schema_version: 2`): every event and `0x92` sample row has a monotonic clock (`time.monotonic()`) and a timezone-aware UTC ISO-8601 timestamp. Command-issue time is captured at the `0xA8` send boundary; `0x81` has a separate stop-issued timestamp. Velocity/delay/agility metrics are derived when active-motion sampling quality is sufficient.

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

## Results

### Validated operating envelope

Combined rows are **magnitude-based**. Direction rows report signed velocity for one direction only. A signed combined average is never shown as achieved motor speed.

| Row | Amplitude (deg) | Commanded speed (deg/s) | Direction | N | |error| mean (deg) | Delay mean (s) | Achieved speed magnitude mean (deg/s) | Achieved speed magnitude stdev (deg/s) | Positive achieved velocity mean (deg/s) | Negative achieved velocity mean (deg/s) | Speed magnitude tracking error mean (deg/s) | Quality |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| combined_magnitude | 5 | 5 | combined | 2 | 0.01 | 0.08059 | 4.062 | 0.1151 | 3.939 | -4.133 | -0.9382 | ok |
| direction | 5 | 5 | positive | 1 | 0.01 | 0.106 | 3.98 | — | 3.939 | — | -1.02 | ok |
| direction | 5 | 5 | negative | 1 | 0.01 | 0.05521 | 4.143 | — | — | -4.133 | -0.8568 | ok |
| combined_magnitude | 5 | 10 | combined | 2 | 0.015 | 0.05456 | 7.42 | 0.5124 | 6.967 | -7.782 | -2.58 | ok |
| direction | 5 | 10 | positive | 1 | 0.01 | 0.05436 | 7.057 | — | 6.967 | — | -2.943 | ok |
| direction | 5 | 10 | negative | 1 | 0.02 | 0.05477 | 7.782 | — | — | -7.782 | -2.218 | ok |
| combined_magnitude | 5 | 20 | combined | 2 | 0.01 | 0.05529 | 8.778 | 1.497 | 9.741 | -7.626 | -11.22 | ok |
| direction | 5 | 20 | positive | 1 | 0.01 | 0.05537 | 9.836 | — | 9.741 | — | -10.16 | ok |
| direction | 5 | 20 | negative | 1 | 0.01 | 0.05521 | 7.719 | — | — | -7.626 | -12.28 | ok |
| combined_magnitude | 15 | 10 | combined | 2 | 0 | 0.05517 | 9.298 | 0.1363 | 9.384 | -9.194 | -0.7017 | ok |
| direction | 15 | 10 | positive | 1 | 0 | 0.05502 | 9.395 | — | 9.384 | — | -0.6054 | ok |
| direction | 15 | 10 | negative | 1 | 0 | 0.05532 | 9.202 | — | — | -9.194 | -0.7981 | ok |
| combined_magnitude | 15 | 20 | combined | 2 | 0.005 | 0.05489 | 17.11 | 0.3816 | 16.79 | -17.38 | -2.893 | ok |
| direction | 15 | 20 | positive | 1 | 0.01 | 0.05522 | 16.84 | — | 16.79 | — | -3.163 | ok |
| direction | 15 | 20 | negative | 1 | 0 | 0.05456 | 17.38 | — | — | -17.38 | -2.624 | ok |
| combined_magnitude | 30 | 5 | combined | 26 | 1.179 | 0.05889 | 4.991 | 0.08985 | 5.008 | -4.972 | -0.008621 | ok |
| direction | 30 | 5 | positive | 13 | 1.185 | 0.06285 | 5.009 | 0.1107 | 5.008 | — | 0.008582 | ok |
| direction | 30 | 5 | negative | 13 | 1.174 | 0.05494 | 4.974 | 0.06266 | — | -4.972 | -0.02582 | ok |
| combined_magnitude | 30 | 10 | combined | 66 | 0.4867 | 0.05268 | 9.739 | 0.2102 | 9.751 | -9.717 | -0.2614 | ok |
| direction | 30 | 10 | positive | 33 | 0.4964 | 0.05044 | 9.754 | 0.1913 | 9.751 | — | -0.2461 | ok |
| direction | 30 | 10 | negative | 33 | 0.477 | 0.05493 | 9.723 | 0.2295 | — | -9.717 | -0.2767 | ok |
| combined_magnitude | 30 | 20 | combined | 26 | 1.225 | 0.04703 | 18.93 | 0.7662 | 18.78 | -19.07 | -1.068 | ok |
| direction | 30 | 20 | positive | 13 | 1.249 | 0.05098 | 18.79 | 0.9559 | 18.78 | — | -1.208 | ok |
| direction | 30 | 20 | negative | 13 | 1.2 | 0.04307 | 19.07 | 0.5161 | — | -19.07 | -0.9269 | ok |
| combined_magnitude | 30 | 50 | combined | 2 | 0.03 | 0.05471 | 36.66 | 3.604 | 34.09 | -39.19 | -13.34 | ok |
| direction | 30 | 50 | positive | 1 | 0.02 | 0.05429 | 34.11 | — | 34.09 | — | -15.89 | ok |
| direction | 30 | 50 | negative | 1 | 0.04 | 0.05512 | 39.21 | — | — | -39.19 | -10.79 | ok |
| combined_magnitude | 60 | 5 | combined | 24 | 1.242 | 0.06779 | 5.09 | 0.08009 | 5.111 | -5.066 | 0.09012 | ok |
| direction | 60 | 5 | positive | 12 | 2.471 | 0.05465 | 5.112 | 0.08779 | 5.111 | — | 0.1117 | ok |
| direction | 60 | 5 | negative | 12 | 0.0125 | 0.08094 | 5.068 | 0.06843 | — | -5.066 | 0.06849 | ok |
| combined_magnitude | 60 | 10 | combined | 25 | 2.38 | 0.05479 | 10.08 | 0.1718 | 10.09 | -10.05 | 0.07708 | ok |
| direction | 60 | 10 | positive | 13 | 2.283 | 0.05482 | 10.1 | 0.1077 | 10.09 | — | 0.09848 | ok |
| direction | 60 | 10 | negative | 12 | 2.485 | 0.05476 | 10.05 | 0.225 | — | -10.05 | 0.05389 | ok |
| combined_magnitude | 60 | 20 | combined | 26 | 2.333 | 0.05302 | 19.53 | 0.4852 | 19.38 | -19.66 | -0.4727 | ok |
| direction | 60 | 20 | positive | 13 | 2.325 | 0.05106 | 19.4 | 0.4324 | 19.38 | — | -0.6049 | ok |
| direction | 60 | 20 | negative | 13 | 2.342 | 0.05498 | 19.66 | 0.5155 | — | -19.66 | -0.3405 | ok |
| combined_magnitude | 90 | 5 | combined | 4 | 0.01 | 0.06736 | 5.116 | 0.02699 | 5.132 | -5.097 | 0.1162 | ok |
| direction | 90 | 5 | positive | 2 | 0.01 | 0.08021 | 5.133 | 0.00953 | 5.132 | — | 0.1331 | ok |
| direction | 90 | 5 | negative | 2 | 0.01 | 0.05451 | 5.099 | 0.03103 | — | -5.097 | 0.09942 | ok |
| combined_magnitude | 90 | 10 | combined | 4 | 0.01 | 0.05496 | 10.04 | 0.1017 | 10.04 | -10.03 | 0.04276 | ok |
| direction | 90 | 10 | positive | 2 | 0.01 | 0.05502 | 10.05 | 0.125 | 10.04 | — | 0.04917 | ok |
| direction | 90 | 10 | negative | 2 | 0.01 | 0.05491 | 10.04 | 0.1234 | — | -10.03 | 0.03634 | ok |
| combined_magnitude | 90 | 20 | combined | 4 | 0.01 | 0.05506 | 19.73 | 0.2209 | 19.65 | -19.8 | -0.2724 | ok |
| direction | 90 | 20 | positive | 2 | 0.01 | 0.05495 | 19.65 | 0.1457 | 19.65 | — | -0.3459 | ok |
| direction | 90 | 20 | negative | 2 | 0.01 | 0.05517 | 19.8 | 0.3218 | — | -19.8 | -0.1988 | ok |
| combined_magnitude | 90 | 120 | combined | 64 | 0.009688 | 0.05439 | 93.4 | 3.957 | 91.34 | -95.45 | -26.6 | ok |
| direction | 90 | 120 | positive | 32 | 0.00875 | 0.05525 | 91.35 | 3.822 | 91.34 | — | -28.65 | ok |
| direction | 90 | 120 | negative | 32 | 0.01063 | 0.05352 | 95.45 | 2.921 | — | -95.45 | -24.55 | ok |

## Implications for later elbow motor use in Acrobat

Use `0xA8` as the tested incremental primitive. After `0x81`, do not assume a verified hold. Bounds in `derived/mppi_motor_bench_bounds.json` are preliminary internal-motor-angle ranges only. Signed velocity bounds are exported **per direction**; speed-magnitude and magnitude tracking-error bounds replace any invalid combined signed achieved-speed bound. Do not ingest the prior `-0.0013 deg/s` figure.

## Limitations

- internal motor angle only; no output-shaft or elbow-joint reference
- shoulder encoder not yet mounted
- no supply-current or motor-temperature logging
- no calibrated load/torque fixture
- `0x81` is stop, not active hold or braking
- velocity is estimated from timestamped `0x92` samples (schema v2); schema-v1 timestamp-missing runs stay angle-only

## Next instrumentation

- external elbow/output reference
- shoulder encoder after mounting
- supply current
- motor temperature
- calibrated load/torque fixture

