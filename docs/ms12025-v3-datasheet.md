# Acrobat elbow motor datasheet — LK-TECH MS12025 V3

Shanghai Lingkong (LK-TECH / LKMTECH) flat integrated BLDC servo used as the Acrobat elbow motor. Vendor numbers come from the MS-series V3 specification table. Bench numbers come from this repository’s unmounted characterization campaigns (**internal motor angle only**).

| | |
|---|---|
| **Nominal torque** | 3.5 N·m (datasheet) |
| **Stall torque** | 5.0 N·m (datasheet) |
| **Nominal voltage / current** | 24 V / 1.5 A |
| **Mass** | 1145 g (table) |

> **What this datasheet is not.** Bench tests never measured torque, current, temperature, or output-shaft angle. Stop command `0x81` is coast, not a brake or hold. The 24 V / 2 A bench PSU cannot reach the 8.1 A stall rating. Plant clip τ_max = 3.5 N·m is the datasheet nominal, not a load-cell measurement.

---

## 1. Identity

| Item | This unit / repo | Vendor listing |
|---|---|---|
| Manufacturer | LK-TECH / Lingkong | Shanghai Lingkong Technology (LKMTECH) |
| Model | `ms12025_v3` (`configs/default.yaml`) | MS12025 V3 |
| Role | Elbow actuator, 1:1 belt | Integrated motor + encoder + driver |
| Interface | Classical CAN, DLC 8, 1 Mbit/s | Open-protocol CAN (also RS485 SKUs) |
| Firmware | LK-TECH V2.35 (repo protocol) | V2.35, online upgrade |
| Inventory | One working unit; second motor is broken | 15-bit CAN SKU listed |
| Mount | Unmounted on the characterization bench | 120 mm dia × 46 mm length |

---

## 2. Vendor electrical ratings

Source: MS-series V3 motor table, last column (12025). Distributor page: [SMC Powers MS12025 V3 CAN](http://shop.smc-powers.com/MS12025-V3-CAN.html) (15-bit, 4 KV, hollow encoder magnet).

| Parameter | Value | Notes |
|---|---:|---|
| Nominal voltage | 24 V | Repo safety window 22.0–26.0 V |
| Nominal current | 1.5 A | Used in `acrobat_plant.yaml` as 1.5 A @ 24 V |
| Nominal torque | 3.5 N·m | Plant τ_max; unmeasured on hardware |
| Nominal speed | 40 rpm | 240 deg/s at rated load (vendor) |
| Max speed | 96 rpm | 576 deg/s no-load at 24 V × 4 rpm/V |
| Stall torque | 5.0 N·m | Plant τ_stall; not reachable on 2 A PSU |
| Stall current | 8.1 A | Explicitly not reachable on this bench |
| Phase resistance | 10.5 Ω | Phase-to-phase |
| Phase inductance | 5 mH | Phase-to-phase |
| Speed constant Kv | 4 rpm/V | Listing title “4KV” |
| Torque constant Kt | 2.33 N·m/A | 3.5 N·m / 1.5 A ≈ 2.33 |

---

## 3. Vendor mechanical and driver

### 3.1 Motor

| Parameter | Value |
|---|---:|
| Outer diameter | 120 mm |
| Length | 46 mm |
| Mass | 1145 g (table) / 1147 g (title) |
| Rotor inertia | 5500 g·cm² |
| Pole pairs | 21 |
| Encoder (listed) | 15-bit, 0.022° |
| Encoder magnet | Hollow (slip-ring capable) |
| MCU | M0 @ 108 MHz |
| PWM | 32 kHz |

### 3.2 Integrated driver (120-class row)

| Parameter | Value |
|---|---:|
| Driver input | 8–30 V (table group) |
| Driver current, nominal | 4 A |
| Driver current, burst | 7 A |
| CAN bitrate | 1 Mbit/s |
| Torque loop | 32 kHz (claimed) |
| Speed loop | 4 kHz (claimed) |
| Position loop | 2 kHz (claimed) |
| PC config | Molex 1.25 mm 3-pin USB–UART |
| Connector family | 120-class (ZH-style) |

The same product page also prints a generic driver blurb of 6–24 V / 2 A / 3 A (5 s). That matches the small MS motors, not the 12025 row. Use the table: **4 A** nominal driver, **1.5 A** motor winding nominal.

---

## 4. This bench (repository ground truth)

### 4.1 Host and bus

| Item | Value |
|---|---|
| Host | Jetson Xavier NX on AVerMedia NX215, Linux SocketCAN. See `docs/bench-wiring.md` |
| HAT | Removed. Native `mttcan`, classical CAN, not CAN FD |
| Channel | `can0` @ 1 000 000 bit/s |
| Termination | ~60 Ω CANH–CANL, unpowered |
| Supply | 24 V, typically 2 A limit |
| Health voltage (fixture) | 24.0–24.2 V, error byte 0 |

### 4.2 Node and encoder

| Item | Value |
|---|---|
| Node ID | 1 |
| Command / reply ID | `0x141` (same ID both ways) |
| Do not use | `0x241` unless a drive replies there |
| `0x90` encoder | 14-bit, 16384 counts/rev (**observed**) |
| Offset hint | 11558 (`0x2D26`), never written back |
| `0x92` angle | signed LE `DATA[1:7]`, 0.01 deg/LSB, clockwise positive |

> **Encoder listing vs this firmware.** Vendor pages advertise a 15-bit encoder (0.022°). On this MS12025 V3 the `0x90` reply behaves as a 14-bit counter (0…16383). Stationary encoder noise was 0–0.50 counts (n=20 and n=200). Treat **16384 counts/rev** as the plant encoder, not 15-bit marketing.

### 4.3 Allowed live opcodes

| Opcode | Role | When |
|---|---|---|
| `0x81` | Stop (coast, not brake) | Always allowed; e-stop |
| `0x90` | Internal encoder | Read-only |
| `0x92` | Multi-turn angle | Read-only; handbook truth |
| `0x94` | Single-turn | Read-only |
| `0x9A` / `0x9C` | State 1 / State 2 | Health; `0x9C` current uncalibrated |
| `0x88` | Motor on | Armed sessions only |
| `0xA8` | Incremental position | Armed / confirmed motion CLIs |
| `0xA1` | Torque closed-loop | `acrobat-torque-probe` only; \|iq\| ≤ 32 |

Blocked: PID/ROM writes, `0xA0` open-loop, `0xA2`/`0xA4` absolute position, multi-motor `0x280`.

Emergency:

```bash
acrobat-estop --config configs/default.yaml
# fallback:
cansend can0 141#8100000000000000
```

---

## 5. Pre-mount bench characterization

Handbook set: **7 live extended runs, 286/286 trials**, 27 Aug 2026. All angles are internal `0x92`. Velocity is OLS slope on schema-v2 timestamps during `phase=motion` only.

| | |
|---|---|
| Mean `0xA8`-to-motion delay | **55 ms** |
| Max delay (budget this) | **108 ms** |
| Well-tracked unloaded speed | **~20 deg/s** |
| Saturated \|v\| at 120 deg/s command | **~93 deg/s** |

### 5.1 Commanded vs achieved speed

90° travels except 50 deg/s, which is 30° travel (n=2).

| Commanded (deg/s) | Travel | Achieved \|v\| mean (deg/s) |
|---:|---|---:|
| 5 | 90° | 5.12 |
| 10 | 90° | 10.04 |
| 20 | 90° | 19.73 |
| 50 | 30° | 36.66 |
| 120 | 90° | 93.4 |

Unloaded internal-angle speed saturates well below the 120 deg/s command and far below the 96 rpm datasheet max (576 deg/s). `0xA8` is position-with-speed-limit, not open-loop no-load.

```mermaid
xychart-beta
    title "Commanded vs achieved speed (internal motor angle)"
    x-axis ["5", "10", "20", "50*", "120"]
    y-axis "deg/s" 0 --> 130
    bar [5, 10, 20, 50, 120]
    bar [5.12, 10.04, 19.73, 36.66, 93.4]
```

### 5.2 MPPI motor-side bounds

From `reports/pre_mount_motor_performance/derived/mppi_motor_bench_bounds.json`.

| Bound | Mean | Min | Max | N | Unit |
|---|---:|---:|---:|---:|---|
| `internal_angle_delay_s` | 0.0552 | 0.00238 | 0.108 | 281 | s |
| `active_command_error_deg` | −0.108 | −30.1 | 30.3 | 281 | deg |
| `achieved_velocity_signed_positive_dps` | 29.4 | 3.94 | 96.1 | 141 | deg/s |
| `achieved_velocity_signed_negative_dps` | −30.6 | −97.5 | −4.13 | 140 | deg/s |
| `achieved_speed_magnitude_dps` | 30.0 | 3.98 | 97.5 | 281 | deg/s |
| `speed_magnitude_tracking_error_dps` | −6.48 | −39.4 | 0.833 | 281 | deg/s |
| `direction_asymmetry_deg` | −1.73 | −1.73 | −1.73 | 1 | deg |
| `reversal_delay_s` | 0.0548 | 0.00265 | 0.108 | 183 | s |
| `stop_relaxation_deg` | −0.023 | −1.19 | 1.23 | 64 | deg |
| `reliability_abort_count` | 0 | 0 | 0 | 1 | count |

Pooled active-command error spans tens of degrees because mid-motion stop trials never finish the increment. Completed 90° travels track to ~0.01°. Do **not** average signed +/− speeds; that produced the invalid −0.0013 deg/s figure.

### 5.3 Earlier small-travel campaign (24 Aug 2026)

33 live runs at 2 deg/s.

| Experiment | N | Headline |
|---|---:|---|
| `health_check` | 6 | Voltage ~24 V, error byte 0 |
| `encoder_noise` | 2 | σ ≈ 0–0.50 counts at rest (`0x90`) |
| `angle_read` | 8 | `0x92` read-only |
| `incremental_position` | 5 | ±0.25° at 2 deg/s |
| `actuator_characterize` | 5 | 0.10° / 0.25° at 2 deg/s |
| `post_stop_drift` | 7 | After `0x81`, \|relaxation\| 0.05–0.28° at +10 s on ±0.10…0.50° moves |

---

## 6. How the plant uses these numbers

From `params/acrobat_plant.yaml`.

| Plant field | Value | Status |
|---|---:|---|
| `tau_max_nm` | 3.5 | Datasheet nominal; 1:1 belt |
| `tau_stall_nm` | 5.0 | Datasheet stall; unused as clip |
| `delay_mean_s` | 0.055 | Identified (handbook mean) |
| `delay_robust_s` | 0.11 | Identified (handbook max) |
| encoder `counts_per_rev` | 16384 | Observed `0x90`, not 15-bit listing |
| encoder `noise_std_counts` | 1.5 | Conservative vs bench σ ≤ 0.5 |
| `belt_ratio` | 1.0 | 1:1 pulley |

---

## 7. Sources

- Vendor table: [SMC Powers MS12025 V3 CAN listing](http://shop.smc-powers.com/MS12025-V3-CAN.html)
- Repo:
  - [`params/acrobat_plant.yaml`](../params/acrobat_plant.yaml)
  - [`params/METHODOLOGY.md`](../params/METHODOLOGY.md)
  - [`configs/default.yaml`](../configs/default.yaml)
  - [`docs/hardware-can-orbis-brief.md`](hardware-can-orbis-brief.md)
  - [`docs/mppi-motor-handbook.md`](mppi-motor-handbook.md)
  - [`reports/pre_mount_motor_performance/REPORT.md`](../reports/pre_mount_motor_performance/REPORT.md)
  - [`reports/motor_benchmark_2026-08-24/REPORT.md`](../reports/motor_benchmark_2026-08-24/REPORT.md)
- Protocol packing: [`src/acrobat/protocol.py`](../src/acrobat/protocol.py) (LK V2.35 MS-series, not RMD-X). Torque closed-loop `0xA1` is documented for MF/MH/MG; support on this MS firmware is unconfirmed until `acrobat-torque-probe` is run.

Compiled 20 Sep 2026 from this repository plus the public MS-series V3 table. Not a substitute for the manufacturer PDF.
