# MS12025 V3 motor handbook for later Acrobat MPPI

This is the **high-speed / long-travel** characterization path. Skip the original small-travel campaign (`acrobat-incremental-position-test`, `acrobat-travel-envelope-test` at 2 deg/s, first-version 0.25° moves). Those remain available if you need a low-energy sanity check; they are **not** required for the MPPI motor handbook.

All numbers are **INTERNAL MOTOR ANGLE** from verified `0x92`. They are not output-shaft, elbow-joint, or shoulder accuracy. Verified live TX remains `0x92`, `0xA8`, `0x81`. `0x81` is **stop**, not active hold or braking. There is no torque, current, thermal, or power sensing on this bench.

Do **not** run these commands from an agent. Operator only, on the Jetson (the host that owns `can0`; see `docs/bench-wiring.md`), with the rotor free, 24 V / 2 A supply, and a way to cut power.

## What MPPI can take from this bench

Offline analysis writes `reports/.../derived/mppi_motor_bench_bounds.json` from **live** extended (and optional campaign) runs. Use those bounds as **motor-side priors**, not as Acrobat plant identification.

| Handbook bound | Why it matters for later MPPI | Primary live mode |
|---|---|---|
| `internal_angle_delay_s` | Command-to-motion latency for prediction horizon / delay compensation | `large_step_response`, `travel_speed_sweep` |
| `active_command_error_deg` | Incremental `0xA8` tracking residual (process noise / stage cost) | `travel_speed_sweep`, `large_step_response` |
| `achieved_velocity_signed_positive_dps` / `_negative_dps` | Directional speed capability; **do not average these together** | `travel_speed_sweep` |
| `achieved_speed_magnitude_dps` | Usable speed envelope `mean(\|v\|)` on `phase=motion` | `travel_speed_sweep` |
| `speed_magnitude_tracking_error_dps` | Speed-command mismatch for robust / adaptive weights | `travel_speed_sweep` |
| `acceleration_proxy_dps2` | Rough accel limit from `0x92` slope (estimated, not IMU) | `large_step_response`, `travel_speed_sweep` |
| `direction_asymmetry_deg` | CW/CCW bias for directional cost or input mapping | both directions in sweep / steps / reversals |
| `reversal_delay_s` | Direction-change latency (swing-up / pumping) | `reversal_cycles` |
| `stop_relaxation_deg` | Coast/relax after `0x81` (do **not** model as a hold) | `stop_response` (also 10 s post-stop on other modes) |
| `reliability_abort_count` | Communication robustness, not motor failure | any live run; optional `acrobat-telemetry-probe` |

Never emit or ingest: torque, thermal, current, output-shaft, or a **combined signed** achieved-speed number (opposite directions cancel; the old ≈ −0.0013 deg/s figure is invalid).

## Skip list (slow / small-travel)

Do not run these for the handbook:

- `acrobat-incremental-position-test` (±0.25° at 2 deg/s)
- `acrobat-actuator-characterize` / `acrobat-post-stop-drift` first-version profiles
- `acrobat-travel-envelope-test` / `acrobat-step-response-test` at 2 deg/s
- `acrobat-motion-telemetry-loss-benchmark` unless you specifically need the 10° / 2 deg/s loss study

Optional no-motion check before the first long live run:

```bash
acrobat-telemetry-probe --config configs/default.yaml --duration-s 30 --sample-hz 10 --confirm-live
```

## Live matrix (Jetson + `configs/extended_can0.yaml`)

Bring up `can0` (`scripts/bringup_jetson_can0.sh`). Startup must log **`Opened socketcan can0`**, never `Opened virtual can0`. Type `CONFIRM` after the countdown. Review `summary.json` / `acrobat-summarize-run` after each mode before raising speed or travel.

Skip 2 deg/s in the sweep so the first motion block is 5–20 deg/s at 30/60/90°.

```bash
# 1. Travel × speed × both directions (core envelope for MPPI)
acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode travel_speed_sweep --travels-deg 30,60,90 --speeds-dps 5,10,20 \
  --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 2000 --max-speed-dps 20

# 2. Large steps (delay, rise, accel proxy)
acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode large_step_response --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 2000 --max-speed-dps 20

# 3. Reversals (direction change)
acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode reversal_cycles --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 6000 --max-speed-dps 20

# 4. Mid-motion stop + 10 s post-stop (stop uncertainty)
acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode stop_response --allow-mid-motion-stop --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 1000 --max-speed-dps 20

# 5. Repeatability / longer session (still unloaded)
acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode moderate_endurance --allow-endurance --allow-moderate-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 1500 --max-speed-dps 10
```

`--cycles` greater than 20 also needs `--confirm-extended-endurance`.

Optional **short 50 deg/s** add-on (after the 20 deg/s matrix). Requires `--allow-very-high-speed` and `--max-speed-dps 50`. Keep travels small: `0x81` is stop/coast, not braking.

```bash
acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode travel_speed_sweep --travels-deg 30 --speeds-dps 50 \
  --allow-large-travel --allow-moderate-speed --allow-high-speed --allow-very-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 200 --max-speed-dps 50
```

The Python hard cap is **120 deg/s** with `--allow-extreme-speed`. There is no braking command: direction changes use stacked 90° `0xA8` increments, then `0x81` coast.

Optional **8-revolution / 120 deg/s reversal** (after the 20 deg/s matrix). Each direction is eight full internal-angle turns as 90° chunks, then `0x81` coast for 10 s, then the opposite direction. `--revolutions` above 8 also needs `--confirm-extended-endurance`.

```bash
acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode multi_revolution_reversal --speeds-dps 120 --revolutions 8 \
  --allow-endurance --allow-large-travel --allow-moderate-speed \
  --allow-high-speed --allow-very-high-speed --allow-extreme-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 8000 --max-speed-dps 120
```

If a run aborts, use `acrobat-inspect-run PATH --trial-id N` (default 6) and `acrobat-summarize-run PATH`. Isolated `0x92` losses continue; five consecutive **missed valid** replies abort. Query-shaped host echoes are not motor candidates. After any `0xA8`, abnormal exit sends one session-level cleanup `0x81`.

## Offline handbook (no CAN)

Copy `data/YYYY-MM-DD/` off the Pi if needed. Do not rewrite `raw.csv` or `summary.json`.

```bash
acrobat-analyze-benchmarks \
  --input data \
  --output reports/pre_mount_motor_performance \
  --report-style pre_mount_motor_performance_benchmark \
  --exclude-dry-run
```

Primary handbook artifacts:

- `reports/pre_mount_motor_performance/Acrobat_MS12025_V3_Motor_Bench_Characterization.md` (and PDF unless `--no-pdf-report`)
- `derived/mppi_motor_bench_bounds.json`
- operating-envelope tables (magnitude + per-direction signed velocity)

`--exclude-dry-run` keeps packing-only sessions out of the bounds file.

## What this does **not** give MPPI

- Elbow-to-shoulder Acrobat dynamics, link inertias, or friction at the joint
- Output-shaft / gearbox / belt kinematics
- Torque, current, voltage- sag under load, or thermal derating
- A verified holding torque after `0x81`

Those need later mounted-robot instrumentation. This handbook only constrains the **unmounted MS12025 V3 incremental-position channel** you will command with `0xA8`.
