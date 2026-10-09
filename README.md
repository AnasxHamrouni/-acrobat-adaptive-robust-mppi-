# Acrobat bench characterization

Python tools for **safe, reproducible actuator characterization** of Acrobat, an Acrobot-style robot, before the working LK-TECH / Lingkong MS12025 V3 is mounted on the robot.

This repository talks to **one** integrated CAN servo on a Raspberry Pi over SocketCAN. It does **not** implement swing-up control, MPPI, aggressive torque tests, or configuration writes to the drive.

Importing the `acrobat` package does not open a CAN interface, send frames, or enable the motor.

## Planned layout (this release)

```
.
├── configs/
│   ├── default.yaml          # Jetson can0 + node 1 (operational)
│   └── example.yaml          # python-can virtual bus (no hardware)
├── data/                     # run logs (gitignored except .gitkeep)
├── reports/                  # offline derived benchmarks (generated)
├── scripts/
│   ├── bringup_can0.sh       # generic ip link (root); motor bus is the Jetson script
│   ├── bringup_jetson_can0.sh  # mttcan can0 @ 1 Mbit/s, classical CAN
│   └── estop.sh              # last-resort cansend stop 0x81
├── src/acrobat/
│   ├── config.py             # YAML load + validation
│   ├── protocol.py           # V2.35 pack/parse only
│   ├── motor.py              # MotorCAN (python-can / SocketCAN)
│   ├── safety.py             # health, voltage, armed gates
│   ├── runlog.py             # data/YYYY-MM-DD/<test>_<HHMMSS>/
│   ├── analyze/              # offline discovery / metrics / plots / reports
│   ├── campaign/             # pre-mount envelope, metrics, shared session
│   └── cli/
│       ├── health_check.py   # State 1 + encoder (no motion)
│       ├── encoder_noise.py  # stationary encoder log (no motion)
│       ├── angle_read.py     # multi-turn angle 0x92 (no motion)
│       ├── estop.py          # send 0x81
│       ├── incremental_position.py  # one bounded 0xA8 (motion)
│       ├── actuator_characterize.py # multi-step 0xA8 (motion)
│       ├── post_stop_drift.py       # one 0xA8 + post-stop drift (motion)
│       └── analyze_benchmarks.py    # offline tables/plots/reports (no CAN)
├── tests/                    # frame packing/parsing and guards
├── pyproject.toml
└── README.md
```

This release adds powered-motion CLIs that send only LK V2.35 incremental-position (`0xA8`): `acrobat-incremental-position-test` (exactly one command), `acrobat-actuator-characterize` (at most six), and `acrobat-post-stop-drift` (one command plus post-stop drift samples). Read-only tools are unchanged and still never move the motor. Offline `acrobat-analyze-benchmarks` turns timestamped `data/YYYY-MM-DD/` run folders into thesis-quality tables, figures, markdown/PDF reports, and a provenance manifest without opening CAN or modifying raw files.

## Safety assumptions

These are implemented in software. They do not replace a physical e-stop, a current-limited supply, or staying clear of the rotor.

1. **Default is non-motion.** `health_check`, `encoder_noise`, and `angle_read` never send enable `0x88` or incremental `0xA8`. They construct `MotorCAN(..., armed=False)`.
2. **Arming is explicit.** Enable `0x88` and incremental `0xA8` are refused unless the session is armed. There is no `--arm` on the read-only CLIs. `acrobat-incremental-position-test` requires `--confirm-motion`. `acrobat-actuator-characterize` requires `--confirm-characterization` and `--live`. `acrobat-post-stop-drift` requires `--confirm-drift` and `--live`. None of them send `0x88`.
3. **Import is inert.** Creating the package or `MotorCAN` does not open a bus. Frames are sent only after `connect()` / `with MotorCAN(...)`.
4. **Stop on the way out.** Live `MotorCAN` context managers send stop `0x81` in `finally` (normal return, exception, Ctrl+C) when `safety.send_stop_on_exit` is true. `acrobat-estop` and `scripts/estop.sh` send `0x81` immediately.
5. **State 1 gate.** Before encoder-noise sampling, State 1 is queried. The test aborts if the error byte is nonzero or voltage is outside `safety.voltage_min_v` / `safety.voltage_max_v`. Temperature is parsed but **not** used as a trip (unvalidated on this motor).
6. **Allow-list only.** `MotorCAN` transmits `0x81`, `0x90`, `0x92`, `0x9A`, `0x9C`, `0x94`, and (if armed) `0x88` and `0xA8`. Torque closed-loop `0xA1` is transmitted **only** when `allow_torque_closed_loop=True` (`acrobat-torque-probe` only, `|iqControl|≤32`). It blocks `0xA0` (open-loop), `0xA2`/`0xA4`, PID/acceleration/ROM writes, multi-motor `0x280`, and other motion modes. Campaign CLIs never send `0xA1`. The incremental CLI never sends torque, velocity, absolute-position, or enable-only commands.
7. **IDs and limits live in YAML.** Motor node ID, CAN interface, bitrate, voltage window, max increment, max/min speed, duration, repetitions, and countdown are not hardcoded as operational defaults in Python.
8. **One motor.** Config describes a single node. The second actuator is broken; do not add it in software.
9. **Software cannot limit PSU current.** Keep the bench supply at **24 V, 2 A** for low-energy tests. That limit is physical, not enforced here.
10. **Countdown before motion.** `acrobat-incremental-position-test` prints a visible 5 s warning and waits before transmitting `0xA8`. `acrobat-actuator-characterize` prints the full planned sequence, waits 5 s, then requires the operator to type `CONFIRM` before opening CAN. `MotorCAN.enable()` still waits `safety.motion_countdown_s` (≥ 3 s); these CLIs do not call enable.
11. **Dry-run does not fake health.** `--dry-run` never opens CAN and cannot return encoder/voltage data.
12. **Classical CAN, DLC = 8**, command ID `0x140 + node_id` (here `0x141`). The MS12025 V3 replies on the **same** standard ID (`0x141`), not `0x241`. `receive_own_messages` must stay false so a local TX echo (`9A 00 00 00 00 00 00 00`) is not treated as a reply. Software also rejects that query payload even if it appears on the RX path.

First-version incremental CLI window (also bounded by YAML):

- `--delta-deg` in **−0.25° … +0.25°** inclusive
- `--speed-dps` **2.0 deg/s only**
- 8 s maximum operation timeout
- stop `0x81` on normal exit, Ctrl+C, exception, or timeout

First-version characterize CLI window (also bounded by YAML voltage/angle/speed/duration):

- `--confirm-characterization` is required; otherwise the process exits before opening CAN
- Default is **dry-run**. `--live` is required to open CAN or transmit
- After the printed sequence and 5 s countdown the operator must type `CONFIRM`
- Magnitudes **0.10° and 0.25° only**, speed **exactly 2.0 deg/s**
- One `0xA8` per step, **at most 6** powered `0xA8` commands per run
- **8 s** maximum per step, **90 s** live session cap
- Stop `0x81` after every step and on Ctrl+C, timeout, exception, or abort
- Reports **internal motor-angle** only, not external output-shaft accuracy

## Hardware (this bench)

Current wiring, pinout, and the three reading rates are in [docs/bench-wiring.md](docs/bench-wiring.md). Use that page. The summary below matches it as of 2026-10-07.

| Item | Value |
|------|--------|
| Joint encoders | Two Orbis BR10 on the Pi main SPI (Mode 1, 4 MHz). Reader: `scripts/test_orbis_spi1.py hw-stream` |
| Motor bus | Jetson Xavier NX on an AVerMedia NX215, native `can0` at 1 Mbit/s, classical CAN |
| CAN HAT | Removed from the Pi. Do not load `mcp2515` overlays |
| Motor | LK-TECH MS12025 V3 (one working unit) |
| Node ID | 1 |
| Command CAN ID | `0x141` |
| Response CAN ID | `0x141` (same ID as the command on this MS12025 V3) |
| Supply | 24 V, typically 2 A current limit |

## Raspberry Pi deployment

The Pi reads the Orbis encoders only. Motor CAN is brought up on the Jetson with `scripts/bringup_jetson_can0.sh`. See [docs/bench-wiring.md](docs/bench-wiring.md).

1. On the Pi, `/boot/firmware/config.txt` must contain:

   ```text
   dtoverlay=spi0-2cs,cs0_pin=5,cs1_pin=6
   ```

   Do not also set `dtparam=spi=on` or any `mcp2515` overlay. Reboot after editing.

2. Install CAN utilities and Python tooling:

   ```bash
   sudo apt update
   sudo apt install -y python3 python3-venv python3-pip can-utils
   ```

3. Clone this repository on the Pi, create a venv, install:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```

4. On the Jetson, bring up `can0` at 1 Mbit/s (does not talk to the motor):

   ```bash
   sudo bash scripts/bringup_jetson_can0.sh
   ip -details link show can0
   ```

5. Confirm the bus sees the drive (optional):

   ```bash
   candump can0 -n 20
   ```

Use `configs/default.yaml` on the Jetson (the machine that owns `can0`). Use `configs/example.yaml` only on a laptop with no hardware.

## Test workflow (no motion)

Keep the rotor free, current limit at 2 A, and a way to cut power.

```bash
# 1. Config + wiring only
acrobat-health-check --config configs/default.yaml

# 2. Stationary encoder samples (aborts if State 1 is unhealthy)
acrobat-encoder-noise --config configs/default.yaml

# 3. Multi-turn angle (0x92, read-only)
acrobat-angle-read --config configs/default.yaml
```

Emergency stop (prefer the Python CLI so the CAN ID comes from YAML):

```bash
acrobat-estop --config configs/default.yaml
```

If Python is unavailable:

```bash
bash scripts/estop.sh can0
# equivalent: cansend can0 141#8100000000000000
```

`--dry-run` prints what would be sent and **does not** contact the motor. Do not use `--dry-run` during an emergency.

## First powered move (incremental 0xA8)

Run the read-only checks first. Keep the rotor free, the supply at 24 V / 2 A, and a way to cut power. This CLI sends **one** incremental command only. It does not send enable `0x88`, torque, velocity, or absolute-position modes.

Without `--confirm-motion` the process exits before opening CAN.

```bash
# Dry-run: packs 0xA8, does not open CAN
acrobat-incremental-position-test \
  --config configs/default.yaml \
  --delta-deg 0.25 \
  --speed-dps 2.0 \
  --confirm-motion \
  --dry-run

# Live: State 1 preflight, 5 s countdown, one 0xA8, 0x92 at +0.25/+0.5/+1/+2 s, then 0x81
acrobat-incremental-position-test \
  --config configs/default.yaml \
  --delta-deg 0.25 \
  --speed-dps 2.0 \
  --confirm-motion
```

First-version limits: `--delta-deg` in −0.25…+0.25°, `--speed-dps` exactly 2.0, YAML caps still apply, 8 s operation timeout. After the 0xA8 reply the tool samples verified 0x92 at +0.25 s, +0.5 s, +1.0 s, and +2.0 s, then re-checks State 1. Stop `0x81` waits for that window unless Ctrl+C, timeout, or a State 1 fault.

## Actuator characterization (bounded 0xA8 sequence)

`acrobat-actuator-characterize` is a multi-step powered-motion CLI for the **one** verified LK-TECH MS12025 V3. It uses **only** incremental position `0xA8`. It does not send torque, velocity, absolute-position, or enable `0x88`. Same-ID replies stay on configured `motor.response_id` (`0x141`). Angle samples use the verified 0x92 layout (`DATA[1:7]` signed little-endian, 0.01 deg/LSB).

These measurements are **internal motor-angle characterization**, not external output-shaft accuracy. Bidirectional steps expose reversal error, backlash, and hysteresis in that internal angle: a commanded `+0.25` then `-0.25` is not assumed to return to the same reading.

### Safety prerequisites

1. Run the read-only checks first. Keep the rotor free, the supply at **24 V / 2 A**, and a way to cut power.
2. Pass **`--confirm-characterization` exactly**. Without it the process exits before opening CAN.
3. Default is **dry-run**. Pass **`--live`** to permit CAN traffic. `--dry-run` wins if both are given.
4. Live mode prints the complete planned sequence, waits **5 s**, then requires the operator to type **`CONFIRM`**. Anything else exits without opening CAN.
5. YAML voltage (22.0–26.0 V), angle, speed, and duration caps still apply. Hard first-version limits also apply: `|delta| ≤ 0.25°`, magnitudes **0.10° or 0.25° only**, speed **exactly 2.0 deg/s**, one `0xA8` per step, **max 6** powered `0xA8` commands, **8 s** per step, **90 s** live session. YAML `max_repetitions` is **not** applied (the default mode needs six steps).
6. After CAN open, leftover RX is drained for 80 ms (no transmit). Those frames are logged as startup residue and do not abort. Then, before every step: State 1 `0x9A` must report 22.0–26.0 V and error `0x00`, then `0x92` is read.
7. After each accepted `0xA8` reply: sample `0x92` at **+0.25, +0.5, +1.0, +2.0 s**, then re-read State 1. Abort on voltage/error failure, reply validation failure, timeout, Ctrl+C, exception, or any unexpected frame received while awaiting a reply.
8. Send stop `0x81` after every step and on every exit path (once; no retry loop). Before each step’s preflight and after each completed step’s post-stop `0x92`, leftover RX is drained for 80 ms. Only the exact cleanup frame (`0x141`, DLC 8, `81 00 00 00 00 00 00 00`) is ignored; any other leftover aborts. The last step does not need a post-stop drain. Exact stop residue that appears during an active `0x9A` / `0x92` / `0xA8` wait is also logged and ignored. Same-ID, DLC=8, expected-command-byte, and host-query-echo rejection stay in force for real replies.
9. Each run writes a full CSV plus a JSON summary. An existing run directory is never overwritten.

### Modes

| `--mode` | Planned sequence (deg) | Purpose |
|----------|------------------------|---------|
| `bidirectional-repeatability` (default) | `+0.25, -0.25, +0.25, -0.25, +0.25, -0.25` | Settled incremental delta, final-position drift, direction asymmetry, and reversal behavior |
| `positive-repeatability` | `+0.25, +0.25, +0.25` | Same-direction step response only |
| `negative-repeatability` | `-0.25, -0.25, -0.25` | Same-direction step response only |
| `step-linearity` | `+0.10, -0.10, +0.25, -0.25` | Commanded vs settled delta at the two validated low-energy magnitudes |

### Examples

```bash
# Dry-run (default): print and log the planned sequence, do not open CAN
acrobat-actuator-characterize \
  --config configs/default.yaml \
  --confirm-characterization \
  --mode bidirectional-repeatability

# Live: countdown, type CONFIRM, then bounded 0xA8 steps
acrobat-actuator-characterize \
  --config configs/default.yaml \
  --confirm-characterization \
  --live \
  --mode bidirectional-repeatability
```

## Post-stop drift (one 0xA8 + cleanup stop)

`acrobat-post-stop-drift` measures **internal motor-angle drift** after a single bounded incremental move and stop `0x81`. It is characterization only, not output-shaft accuracy. Allowed TX bytes: `0x9A`, `0x92`, one `0xA8`, and `0x81`.

### Safety prerequisites

1. Pass **`--confirm-drift`**. Default is dry-run; pass **`--live`** for CAN.
2. Live mode: 5 s countdown, then type **`CONFIRM`** before CAN opens.
3. Hard limits: baseline `|delta|` is **0.10° or 0.25°** only; speed **exactly 2.0 deg/s**; one `0xA8`; session cap **25 s**. Pass **`--extended-range`** to allow `|delta| ≤ 0.50°` (required when `|delta| > 0.25°`). Live extended-range runs print a warning and require a second typed acknowledgement **`EXTENDED`** after `CONFIRM`.
4. Abort on Ctrl+C, timeout, invalid/unexpected reply, voltage outside 22–26 V, or error byte ≠ `0x00`.
5. Startup RX drain (ignore all leftovers), then exact-`0x81` residue drains before preflight and after stop. Stop frames are **not** accepted during active `0x9A` / `0x92` / `0xA8` waits.
6. Send `0x81` once after the pre-stop +2.0 s settled sample (and on every opened-bus exit path).

### Procedure

State 1 → start `0x92` → one `0xA8` → `0x92` at +0.25/+0.5/+1.0/+2.0 s (pre-stop settled) → State 1 → `0x81` → `0x92` at +0.25/+0.5/+1.0/+2.0/+5.0/+10.0 s → final State 1. CSV/JSON include move error and drift vs pre-stop settled and vs post-stop +0.25 s, plus `range_level` / `extended_range` / `operator_confirmed_extended`.

```bash
# Dry-run (default)
acrobat-post-stop-drift \
  --config configs/default.yaml \
  --confirm-drift \
  --delta-deg 0.25

# Live baseline
acrobat-post-stop-drift \
  --config configs/default.yaml \
  --confirm-drift \
  --live \
  --delta-deg 0.25

# Extended-range dry-run (±0.50°): packs payload, prints warning, no CAN
acrobat-post-stop-drift \
  --config configs/default.yaml \
  --confirm-drift \
  --extended-range \
  --delta-deg 0.50

# Extended-range live: CONFIRM then EXTENDED
acrobat-post-stop-drift \
  --config configs/default.yaml \
  --confirm-drift \
  --live \
  --extended-range \
  --delta-deg 0.50
```

## Run artifacts

Each live or dry-run invocation writes:

```text
data/YYYY-MM-DD/<test_name>_HHMMSS/
  raw.csv                 # encoder_noise
  metadata.json
  config_snapshot.yaml
  summary.json
```

CSV logs, summaries, and plots are gitignored.

## Offline benchmark analysis (no CAN)

`acrobat-analyze-benchmarks` is **fully offline**. It never opens SocketCAN, never transmits motor frames, never modifies files under `data/`, and does not require internet access. Copy `data/YYYY-MM-DD/` folders from the Pi (or use local fixtures) and generate thesis-quality derived artifacts.

`acrobat-summarize-run` is a **read-only stdout** helper for one completed run directory. It never plots, never writes PDFs, never opens CAN, and never modifies `summary.json` or `raw.csv`. See [docs/summarize-run.md](docs/summarize-run.md).

`acrobat-inspect-run` is a **read-only stdout** trial timeline for one run directory (default `--trial-id 6`). It never plots, never writes PDFs, never opens CAN, and never modifies `summary.json` or `raw.csv`. See [docs/inspect-run.md](docs/inspect-run.md).

```bash
acrobat-summarize-run data/2026-08-27/extended_travel_speed_sweep_120000
acrobat-inspect-run data/2026-08-27/extended_travel_speed_sweep_120000 --trial-id 6
```

Discovered experiment folder prefixes:

- `health_check_*`
- `encoder_noise_*`
- `angle_read_*`
- `incremental_position_*`
- `actuator_characterize_*`
- `post_stop_drift_*`

Install plotting support with the `reports` extra (also included in `dev`):

```bash
pip install -e ".[reports]"
# or
pip install -e ".[dev]"
```

Example:

```bash
acrobat-analyze-benchmarks \
  --input data \
  --output reports/motor_benchmark_2026-08-24 \
  --include-date 2026-08-23 \
  --include-date 2026-08-24 \
  --formats png svg pdf
```

Rebuild a thesis-quality report from an existing immutable analysis directory (does not modify that directory or raw `data/`):

```bash
acrobat-analyze-benchmarks \
  --from-prior-report reports/motor_benchmark_2026-08-24 \
  --output reports/motor_benchmark_2026-08-24_high_fidelity \
  --formats png svg pdf \
  --report-style high_fidelity
```

Outputs under `--output` (must be a new/empty directory):

| Path | Contents |
|------|----------|
| `tables/*.csv` / `*.json` | Inventory, post-stop drift (+ retention), encoder noise, quality/exclusions |
| `figures/fig0{1-4}.*` | Settled-vs-requested, relaxation, timelines, encoder stability (PNG 300 DPI + SVG/PDF) |
| `REPORT.md` | Thesis-style narrative with numbered tables/figures |
| `Acrobat_MS12025_V3_Motor_Bench_Characterization.pdf` | Multi-page PDF report |
| `provenance.json` | Analysis command, source/output SHA-256, git commit/dirty, package versions, `can_opened: false` |
| `analysis_bundle.json` | Full in-memory analysis payload |

All derived numbers remain **internal motor-angle** characterization only, not output-shaft or Acrobat joint accuracy. Use `--exclude-dry-run` to drop packing-only sessions from tables and plots.

## Protocol notes (validated on this motor)

Standard classical CAN, DLC = 8.

| Command | Byte 0 | Role in this repo |
|---------|--------|-------------------|
| Stop | `0x81` | Always allowed |
| Motor on | `0x88` | Armed only; no CLI |
| Read encoder | `0x90` | Health + noise |
| Read multi-turn angle | `0x92` | `acrobat-angle-read` |
| Read single-turn | `0x94` | Readable via `MotorCAN` |
| Read state 1 | `0x9A` | Voltage + error byte |
| Read state 2 | `0x9C` | Readable; current not treated as torque |
| Incremental angle | `0xA8` | incremental-position-test, actuator-characterize, post-stop-drift |
| Torque closed-loop | `0xA1` | `acrobat-torque-probe` only; MS-series support unconfirmed; not Nm |

Encoder `0x90`: `DATA[2:3]` corrected, `DATA[4:5]` raw, `DATA[6:7]` offset, little-endian uint16. Observed offset `0x2D26` = 11558. Relation: `corrected = (raw - offset) mod 16384`.

Multi-turn `0x92` (LK V2.35 / MS-series, **not** RMD-X V3/V4): `DATA[1:7]` is a **signed** little-endian integer at 0.01 deg/LSB. Request is `92 00 00 00 00 00 00 00`. Same-ID replies on `0x141`; the host-query echo is rejected. Captured clockwise pair on this motor: `92 05 FC FF FF FF FF FF` (−10.19°) → `92 78 04 00 00 00 00 00` (+11.44°). The RMD-X `DATA[4:7] int32` decode is printed as UNVERIFIED and is inconsistent with that rotation.

State 1 `0x9A`: `DATA[3:4]` voltage at 0.1 V/LSB; `DATA[7]` error (nonzero fails the test); `DATA[1]` temperature ignored.

MS12025 V3 replies on the command ID (`0x141` for node 1). A host query is `9A 00 00 00 00 00 00 00`; a valid State 1 reply is an 8-byte frame starting with `0x9A` that is **not** that all-zero tail (example: `9A C9 00 F0 00 00 00 00` = 24.0 V). `receive_own_messages` stays **false** so SocketCAN does not deliver a kernel-local TX copy. A Waveshare MCP251x adapter can still enqueue the on-wire TX because the RX filter matches the same ID as the motor reply. python-can has no safe extra filter that drops that self-RX without also dropping legitimate `0x141` motor frames. The receive loop therefore **discards** query-shaped payloads (`92 00 00 00 00 00 00 00`) as `host_query_echo`, keeps waiting until the original `timeout_s` (0.25 s) deadline, and never decodes them as an angle. Host echoes are counted in `host_echo_count` and are not invalid motor candidates. A telemetry loss is recorded only if no accepted reply arrives by that deadline.

Validated `0xA8` layout (pyLKMotor `incremental_position_control` / LK V2.35): `DATA[1]=0x00`, `DATA[2:4]` speed uint16 LE (1 deg/s/LSB), `DATA[4:8]` increment int32 LE (0.01 deg/LSB). First-version command: `A8 00 02 00 19 00 00 00` = +0.25° at 2 deg/s; `A8 00 02 00 E7 FF FF FF` = −0.25° at 2 deg/s. Broader YAML example: `A8 00 0A 00 64 00 00 00` = +1.00° at 10 deg/s.

LK V2.35 `0xA1` is **torque current closed-loop** (`iqControl` int16 LE in `DATA[4:5]`), documented for MF/MH/MG. MS12025 V3 support is unconfirmed. Campaign CLIs still never send it. `acrobat-torque-probe` is the only opt-in empirical check (tiny `iqControl`, rotor free). Open-loop `0xA0`, absolute position `0xA2`/`0xA4`, PID writes, acceleration writes, ROM writes, and multi-motor `0x280` remain unimplemented on purpose.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Console scripts after install:

- `acrobat-health-check`
- `acrobat-encoder-noise`
- `acrobat-angle-read`
- `acrobat-estop`
- `acrobat-incremental-position-test`
- `acrobat-actuator-characterize`
- `acrobat-post-stop-drift`
- `acrobat-travel-envelope-test`
- `acrobat-step-response-test`
- `acrobat-speed-agility-sweep`
- `acrobat-reversal-cycle-test`
- `acrobat-stop-response-test`
- `acrobat-endurance-cycle-test`
- `acrobat-motion-telemetry-loss-benchmark`
- `acrobat-extended-motor-benchmark`
- `acrobat-telemetry-probe`
- `acrobat-torque-probe`
- `acrobat-backdrive-probe`
- `acrobat-can-rtt`
- `acrobat-summarize-run`
- `acrobat-inspect-run`
- `acrobat-analyze-benchmarks`

## Pre-mount motor performance campaign

These CLIs characterize the **unmounted elbow MS12025 V3** for later adaptive robust MPPI. They quantify internal-motor-angle delay, response, speed, reversals, `0x81` stop uncertainty, and unloaded repeatability. They do **not** identify elbow-to-shoulder dynamics, torque, output-shaft accuracy, or thermal limits.

Verified TX only: `0x92`, `0xA8`, `0x81`. Default is **dry-run**. Live requires `--confirm-live`, `--max-travel-deg`, and `--max-speed-dps`. Amplitudes above 30° need `--allow-large-travel`. Speeds above 2 deg/s need `--allow-moderate-speed`. `0x81` is a **stop**, not active hold or braking.

YAML `safety.max_incremental_angle_deg` (1.0°) still binds the original first-version CLIs. Campaign CLIs use the operator travel envelope plus a 90° / 10 deg/s ceiling.

After any successful `0xA8` in a run, **abnormal** exit (timeout, telemetry-loss abort in preflight/motion/settle/post_stop, exception, Ctrl+C) issues **exactly one** session-level best-effort `0x81` (`phase=abort_cleanup`). A normal per-trial `0x81` does **not** count as that final cleanup stop and does not suppress it. At most one final cleanup stop is sent per run. Cleanup is not sent on successful completion, and not sent if `0xA8` never left the host. `0x81` is a **stop**, not active hold or braking. A single `0x92` timeout is a communication timeout, not motor failure; abort metadata records last valid `0x92` time/angle, CAN receive timeout, time since the last valid angle, and interface counters when sysfs is available.

`acrobat-motion-telemetry-loss-benchmark` is a **separate, opt-in, bench-only** tool. It does **not** change `acrobat-travel-envelope-test`, which still aborts on the first missing valid `0x92`. The telemetry-loss CLI uses a fixed 10 deg / 2 deg/s / 3-rep / 20 Hz / 2 s settle / 10 s post-stop profile, continues through isolated missing `0x92` replies, and hard-aborts after five consecutive misses. Live requires `--confirm-live` and `--confirm-telemetry-loss-benchmark`. Trials with degraded telemetry are excluded from standard motor-performance metrics. This is not a production-safe control policy.

`acrobat-extended-motor-benchmark` is a **separate, opt-in** suite for higher-speed (up to 20 deg/s with `--allow-high-speed`, 50 deg/s with `--allow-very-high-speed`, or 120 deg/s with `--allow-extreme-speed`) and longer-travel characterization. Existing campaign CLIs keep the 10 deg/s hard cap. YAML `safety.max_speed_dps` still applies. Live requires `--confirm-live`, `--confirm-extended-motor-benchmark`, `--max-travel-deg`, and `--max-speed-dps`. Default is dry-run. Use `configs/extended_example.yaml` (virtual) for dry-run only; live hardware must use `configs/extended_can0.yaml` (`interface: socketcan`, `channel: can0`). Successful live startup logs `Opened socketcan can0`, never `Opened virtual can0`. See [docs/extended-motor-benchmark.md](docs/extended-motor-benchmark.md).

`acrobat-telemetry-probe` is a **telemetry-only** diagnostic. It transmits verified `0x92` queries and never sends `0xA8`, `0x81`, `0x88`, or other motion/stop/mode opcodes. Default is dry-run. Live requires `--confirm-live`. `--duration-s` is required (5–120 s). Query rate defaults to 10 Hz (bounded 5–20 Hz). Abort on five consecutive missed valid replies does **not** send `0x81`. See [docs/telemetry-probe.md](docs/telemetry-probe.md).

`acrobat-torque-probe` is a **separate, opt-in** check of whether this MS12025 V3 implements LK V2.35 torque closed-loop `0xA1`. It is **not** a campaign test and does **not** claim newton-metres. Live requires `--confirm-live`, `--confirm-torque-probe`, typing `CONFIRM`, a free rotor, and 24 V / 2 A. Default `|iqControl|` is 8 (hard cap 32). Sequence: `0x9A` → baseline `0x9C`/`0x92` → `0x88` → one `0xA1` → short `0x9C`/`0x92` hold → `0x81`. Never `0xA8`/`0xA0`/`0xA2`/`0xA4`/`0x280`. See [docs/torque-probe.md](docs/torque-probe.md).

`acrobat-can-rtt` is a **read-only** round-trip ladder for the motor bus. It sends `0x92` at each rate in `--rates-hz` (each 1–1000 Hz) for `--step-s` seconds, and reads `0x9A` at the start and end of each step. It never sends `0x81`, `0x88`, `0xA8`, or `0xA1`. Default is dry-run; live requires `--confirm-live`. Each sample carries CLOCK_REALTIME request and reply stamps so it can be aligned with the Pi's Orbis log. See gates E1 and E2 in [docs/plant-validation-gates.md](docs/plant-validation-gates.md).

`acrobat-backdrive-probe` tests **manual backdrivability** under the MPPI-intended zero-torque state: `0x88` + periodic `0xA1` with `iqControl=0` (default). Live requires `--confirm-live`, `--confirm-backdrive-probe`, typing `CONFIRM`, and slow manual backdrive during a 10–60 s window. See [docs/backdrive-probe.md](docs/backdrive-probe.md).

Recommended **live** order for the **MPPI motor handbook** (skip the original 2 deg/s / ±0.25° campaign). Operator only; review after each mode. See [docs/mppi-motor-handbook.md](docs/mppi-motor-handbook.md).

1. Optional: `acrobat-telemetry-probe` (0x92 only, no motion)
2. Extended `travel_speed_sweep` at 5/10/20 deg/s × 30/60/90°
3. Extended `large_step_response`
4. Extended `reversal_cycles`
5. Extended `stop_response` (`--allow-mid-motion-stop`)
6. Extended `moderate_endurance` (`--allow-endurance`)
7. Offline: `acrobat-analyze-benchmarks --report-style pre_mount_motor_performance_benchmark --exclude-dry-run`

The older 2 deg/s travel-envelope / step-response sequence is not required for that handbook.

Dry-run examples (no CAN):

```bash
acrobat-travel-envelope-test --config configs/example.yaml --allow-large-travel
acrobat-step-response-test --config configs/example.yaml --allow-large-travel --allow-moderate-speed
acrobat-speed-agility-sweep --config configs/example.yaml --allow-large-travel --allow-moderate-speed
acrobat-reversal-cycle-test --config configs/example.yaml --allow-large-travel --allow-moderate-speed
acrobat-stop-response-test --config configs/example.yaml --allow-mid-motion-stop --allow-large-travel --allow-moderate-speed
acrobat-endurance-cycle-test --config configs/example.yaml --allow-endurance --allow-moderate-speed --cycles 2
acrobat-motion-telemetry-loss-benchmark --config configs/example.yaml
acrobat-extended-motor-benchmark --config configs/extended_example.yaml --mode travel_speed_sweep --allow-large-travel --allow-moderate-speed --allow-high-speed
acrobat-telemetry-probe --config configs/example.yaml --duration-s 5
```

Offline report style:

```bash
acrobat-analyze-benchmarks \
  --input data \
  --output reports/pre_mount_motor_performance \
  --report-style pre_mount_motor_performance_benchmark
```

Raw CSV clocks (`raw_schema_version`):

- **v1 (legacy):** a subset of completed live campaigns wrote `phase=motion` `0x92` samples with blank `timestamp_monotonic_s` and `timestamp_utc`. Do not rewrite those files. Offline analysis keeps **angle-only** metrics (settled increment, active error) and marks velocity/delay/rise/agility **unavailable**.
- **v2:** every campaign event row (command, state, every `0x92` sample, stop, abort, cleanup) records `time.monotonic()` and a timezone-aware UTC ISO-8601 timestamp. Command-issue time is taken at the `0xA8` send boundary; `0x81` has a separate stop timestamp. Time-based metrics are computed when active-motion sampling quality is sufficient. Intervals use monotonic time, not `time.time()`.

## License

MIT. See `LICENSE`.
