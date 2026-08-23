# Acrobat bench characterization

Python tools for **safe, reproducible actuator characterization** of Acrobat, an Acrobot-style robot, before the working LK-TECH / Lingkong MS12025 V3 is mounted on the robot.

This repository talks to **one** integrated CAN servo on a Raspberry Pi over SocketCAN. It does **not** implement swing-up control, MPPI, aggressive torque tests, or configuration writes to the drive.

Importing the `acrobat` package does not open a CAN interface, send frames, or enable the motor.

## Planned layout (this release)

```
.
├── configs/
│   ├── default.yaml          # Pi + can0 + node 1 (operational)
│   └── example.yaml          # python-can virtual bus (no hardware)
├── data/                     # run logs (gitignored except .gitkeep)
├── scripts/
│   ├── bringup_can0.sh       # ip link can0 @ 1 Mbit/s (root)
│   └── estop.sh              # last-resort cansend stop 0x81
├── src/acrobat/
│   ├── config.py             # YAML load + validation
│   ├── protocol.py           # V2.35 pack/parse only
│   ├── motor.py              # MotorCAN (python-can / SocketCAN)
│   ├── safety.py             # health, voltage, armed gates
│   ├── runlog.py             # data/YYYY-MM-DD/<test>_<HHMMSS>/
│   └── cli/
│       ├── health_check.py   # State 1 + encoder (no motion)
│       ├── encoder_noise.py  # stationary encoder log (no motion)
│       ├── angle_read.py     # multi-turn angle 0x92 (no motion)
│       └── estop.py          # send 0x81
├── tests/                    # frame packing/parsing and guards
├── pyproject.toml
└── README.md
```

There is **no motion-test CLI** in this release. Protocol helpers can pack incremental command `0xA8`; `MotorCAN` will not transmit it.

## Safety assumptions

These are implemented in software. They do not replace a physical e-stop, a current-limited supply, or staying clear of the rotor.

1. **Default is non-motion.** `health_check`, `encoder_noise`, and `angle_read` never send enable `0x88` or incremental `0xA8`. They construct `MotorCAN(..., armed=False)`.
2. **Arming is explicit.** Enable `0x88` is refused unless the session is armed. There is no `--arm` on the read-only CLIs. A future motion CLI must require `--arm`.
3. **Import is inert.** Creating the package or `MotorCAN` does not open a bus. Frames are sent only after `connect()` / `with MotorCAN(...)`.
4. **Stop on the way out.** Live `MotorCAN` context managers send stop `0x81` in `finally` (normal return, exception, Ctrl+C) when `safety.send_stop_on_exit` is true. `acrobat-estop` and `scripts/estop.sh` send `0x81` immediately.
5. **State 1 gate.** Before encoder-noise sampling, State 1 is queried. The test aborts if the error byte is nonzero or voltage is outside `safety.voltage_min_v` / `safety.voltage_max_v`. Temperature is parsed but **not** used as a trip (unvalidated on this motor).
6. **Allow-list only.** `MotorCAN` transmits `0x81`, `0x90`, `0x92`, `0x9A`, `0x9C`, `0x94`, and (if armed) `0x88`. It blocks `0xA0` (open-loop), `0xA8` (until a motion CLI exists), PID/acceleration/ROM writes, and other motion modes.
7. **IDs and limits live in YAML.** Motor node ID, CAN interface, bitrate, voltage window, max increment, max/min speed, duration, repetitions, and countdown are not hardcoded as operational defaults in Python.
8. **One motor.** Config describes a single node. The second actuator is broken; do not add it in software.
9. **Software cannot limit PSU current.** Keep the bench supply at **24 V, 2 A** for low-energy tests. That limit is physical, not enforced here.
10. **Countdown before enable.** `MotorCAN.enable()` prints a warning and waits `safety.motion_countdown_s` (≥ 3 s). No CLI calls enable yet.
11. **Dry-run does not fake health.** `--dry-run` never opens CAN and cannot return encoder/voltage data.
12. **Classical CAN, DLC = 8**, command ID `0x140 + node_id` (here `0x141`). The MS12025 V3 replies on the **same** standard ID (`0x141`), not `0x241`. `receive_own_messages` must stay false so a local TX echo (`9A 00 00 00 00 00 00 00`) is not treated as a reply. Software also rejects that query payload even if it appears on the RX path.

Future position-step defaults (config caps already match this; no CLI yet):

- angles: ±0.25°, ±0.5°, ±1.0°
- speed: 2–10 deg/s

## Hardware (this bench)

| Item | Value |
|------|--------|
| Host | Raspberry Pi, Linux, SSH |
| CAN HAT | Waveshare 2-CH CAN HAT (MCP2515) |
| Interface | `can0` |
| Bitrate | 1 000 000 bit/s |
| Termination | ~60 Ω CANH–CANL, devices unpowered |
| Motor | LK-TECH MS12025 V3 (one working unit) |
| Node ID | 1 |
| Command CAN ID | `0x141` |
| Response CAN ID | `0x141` (same ID as the command on this MS12025 V3) |
| Supply | 24 V, typically 2 A current limit |

## Raspberry Pi deployment

1. Enable the MCP2515 overlay (Waveshare 2-CH CAN HAT, check crystal and IRQ against the HAT docs; common values are 8 MHz and GPIO 25):

   ```text
   dtoverlay=mcp2515-can0,oscillator=8000000,interrupt=25
   ```

   Reboot after editing `/boot/firmware/config.txt` (or `/boot/config.txt` on older images).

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

4. Bring up `can0` at 1 Mbit/s (does not talk to the motor):

   ```bash
   sudo bash scripts/bringup_can0.sh
   ip -details link show can0
   ```

5. Confirm the bus sees the drive (optional):

   ```bash
   candump can0 -n 20
   ```

Use `configs/default.yaml` on the Pi. Use `configs/example.yaml` only on a laptop with no hardware.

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
| Incremental angle | `0xA8` | Pack/parse only; **not transmitted** |

Encoder `0x90`: `DATA[2:3]` corrected, `DATA[4:5]` raw, `DATA[6:7]` offset, little-endian uint16. Observed offset `0x2D26` = 11558. Relation: `corrected = (raw - offset) mod 16384`.

Multi-turn `0x92` (LK V2.35 / MS-series, **not** RMD-X V3/V4): `DATA[1:7]` is a **signed** little-endian integer at 0.01 deg/LSB. Request is `92 00 00 00 00 00 00 00`. Same-ID replies on `0x141`; the host-query echo is rejected. Captured clockwise pair on this motor: `92 05 FC FF FF FF FF FF` (−10.19°) → `92 78 04 00 00 00 00 00` (+11.44°). The RMD-X `DATA[4:7] int32` decode is printed as UNVERIFIED and is inconsistent with that rotation.

State 1 `0x9A`: `DATA[3:4]` voltage at 0.1 V/LSB; `DATA[7]` error (nonzero fails the test); `DATA[1]` temperature ignored.

MS12025 V3 replies on the command ID (`0x141` for node 1). A host query is `9A 00 00 00 00 00 00 00`; a valid State 1 reply is an 8-byte frame starting with `0x9A` that is **not** that all-zero tail (example: `9A C9 00 F0 00 00 00 00` = 24.0 V). `receive_own_messages` stays false so SocketCAN does not deliver the local TX echo.

Validated `0xA8` example: `A8 00 0A 00 64 00 00 00` = +1.00° at 10 deg/s (speed uint16 LE, angle int32 LE at 0.01 deg/LSB).

Not implemented on purpose: open-loop `0xA0`, PID writes, acceleration writes, ROM writes, speed/absolute position modes.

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

## License

MIT. See `LICENSE`.
