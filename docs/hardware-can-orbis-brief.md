# Acrobat bench CAN context — for Orbis BR10 (RLS) integration

> **Historical.** This page describes the Pi plus Waveshare CAN HAT. As of 2026-10-07 the HAT is off the Pi, the Orbis encoders are on Pi SPI0, and the motor is on the Jetson `can0`. Use [bench-wiring.md](bench-wiring.md).

Paste this document into Perplexity (or attach it) when asking for wiring, overlay, and bring-up help for an **RLS Orbis BR10** on the same Raspberry Pi as the Acrobat motor bench.

**Scope of this repo:** live SocketCAN control of **one** LK-TECH MS12025 V3 motor. It does **not** yet implement Orbis BR10 drivers, pinouts, or node IDs. “Encoder” in this project means the **motor’s internal encoder** over LK-TECH CAN, unless noted otherwise.

**Goal for Perplexity:** recommend Orbis BR10 wiring and configuration that **does not break** the existing motor CAN stack below.

---

## 1. Host and HAT (project ground truth)

| Item | Value |
|------|--------|
| Host | Raspberry Pi 4 Model B, Linux, SSH |
| CAN HAT | Waveshare **2-CH CAN HAT** (MCP2515 × 2) |
| Software | Linux **SocketCAN** + **python-can** (`interface: socketcan`) |
| Channel used today | **`can0` only** |
| Second channel | **`can1` exists on the HAT but is unused** in this repository |
| Bitrate on `can0` | **1 000 000 bit/s** |
| Termination (bench measurement) | **~60 Ω** CANH–CANL with devices unpowered |
| Supply (motor bench) | **24 V**, typically **2 A** current limit (not enforced in software) |

Implications:

- Prefer putting Orbis on **`can1`** (or a non-CAN interface if the BR10 variant is SPI / SSI / BiSS / etc.).
- If Orbis must share `can0`, it must use a **non-conflicting CAN ID**, match **1 Mbit/s**, and respect bus termination.
- Do **not** use arbitration ID **`0x141`** for Orbis — that ID is owned by the motor.

---

## 2. Device-tree / overlay (as documented in this repo)

Project README currently shows a **single-channel** style overlay (verify crystal and IRQ against the **exact** Waveshare HAT revision):

```text
dtoverlay=mcp2515-can0,oscillator=8000000,interrupt=25
```

Edit `/boot/firmware/config.txt` (or `/boot/config.txt` on older images), then reboot.

**Dual-channel caveat:** Waveshare’s 2-CH CAN HAT documentation often uses a **16 MHz** crystal and **both** overlays, for example:

```text
dtparam=spi=on
dtoverlay=mcp2515-can0,oscillator=16000000,interrupt=23
dtoverlay=mcp2515-can1,oscillator=16000000,interrupt=25
```

(Exact interrupt / CS / SPI pins depend on HAT silk and wiki.) For Orbis on `can1`, enable and bring up **both** channels only after confirming the HAT’s oscillator and IRQ mapping.

---

## 3. Live SocketCAN YAML (do not change casually)

From `configs/default.yaml` and `configs/extended_can0.yaml`:

```yaml
can:
  interface: socketcan
  channel: can0
  bitrate: 1000000
  timeout_s: 0.25
  receive_own_messages: false
```

Bring-up script (`scripts/bringup_can0.sh`):

```bash
sudo bash scripts/bringup_can0.sh
# equivalent:
#   ip link set can0 down || true
#   ip link set can0 type can bitrate 1000000
#   ip link set can0 up
ip -details link show can0
candump can0 -n 20   # optional
```

Live software must log **`Opened socketcan can0`**, never **`Opened virtual can0`**. Virtual YAML files (`configs/example.yaml`, `configs/extended_example.yaml`) are for laptop dry-runs only.

---

## 4. What already owns `can0` (interference risk)

| Item | Value |
|------|--------|
| Motor | LK-TECH / Lingkong **MS12025 V3** (one working unit) |
| Second motor | Broken — do **not** add a second motor node in software |
| Protocol | **LK-TECH V2.35**, classical CAN, **DLC = 8** |
| Node ID | **1** |
| Command / response CAN ID | **`0x141`** (same ID for host TX and motor replies) |
| Do not use | `0x241` unless a specific drive is confirmed to reply there |
| Voltage window (software) | 22.0–26.0 V |

### Allowed motor TX opcodes (software allow-list)

| Opcode | Role |
|--------|------|
| `0x81` | Stop (always allowed; e-stop) |
| `0x90` | Read internal encoder |
| `0x92` | Read multi-turn angle |
| `0x94` | Read single-turn |
| `0x9A` / `0x9C` | State 1 / State 2 |
| `0x88` | Motor on (armed sessions only) |
| `0xA8` | Incremental position (armed / confirmed motion CLIs) |
| `0xA1` | Torque closed-loop (opt-in `acrobat-torque-probe` only) |

Other motion / PID / ROM / multi-motor writes are intentionally blocked.

### Emergency stop

```bash
acrobat-estop --config configs/default.yaml
# fallback:
cansend can0 141#8100000000000000
```

---

## 5. Same-ID reply / host-echo quirks (critical if anything shares `can0`)

- Motor replies on **`0x141`**, the same standard ID as commands.
- `receive_own_messages` must stay **`false`** so python-can does not treat a local TX copy as a reply.
- A Waveshare MCP251x adapter can still enqueue the on-wire TX when the RX filter matches `0x141`.
- Software discards query-shaped payloads (e.g. `92 00 00 00 00 00 00 00`, `9A 00 00 00 00 00 00 00`) as **host_query_echo** and keeps waiting until `timeout_s` (**0.25 s**).
- Flooding `can0`, sharing `0x141`, or mismatched bitrate/termination will break `acrobat-health-check`, angle read, and motion tools.

---

## 6. What “encoder” means in this repository (not Orbis)

| Source | Meaning |
|--------|---------|
| Motor command `0x90` | Internal **14-bit** encoder: **16384** counts/rev (0…16383) |
| Observed offset hint | **11558** (`0x2D26`); `corrected = (raw − offset) mod 16384` |
| Motor command `0x92` | Multi-turn angle: signed little-endian in `DATA[1:7]`, **0.01 deg/LSB** |
| `params/acrobat_plant.yaml` | Simulation plant also uses `counts_per_rev: 16384` (motor model) |
| Plant joint note | Shoulder: “Encoder cable crosses this joint” — **mechanical cable routing only**; no Orbis protocol config |

**There is no BR10 / RLS Orbis / BiSS / SSI / SPI encoder driver, baud, node ID, or pinout in this codebase.**

---

## 7. Typical read-only bring-up sequence (motor side)

Keep rotor free, PSU at 24 V / 2 A, and a way to cut power.

```bash
sudo bash scripts/bringup_can0.sh
acrobat-health-check --config configs/default.yaml
acrobat-encoder-noise --config configs/default.yaml
acrobat-angle-read --config configs/default.yaml
```

---

## 8. What Perplexity should recommend for Orbis BR10

Given the constraints above, please provide:

1. **Interface for this BR10 variant** — CAN vs SPI / SSI / BiSS / RS422; supply voltage; connector pinout.
2. **Bus placement** — prefer `can1` vs share `can0`; exact Waveshare 2-CH Pi 4 overlay lines (SPI, CS, IRQ, oscillator).
3. **Protocol settings** — bitrate, termination, CAN ID / node strategy that **never collides with motor `0x141` @ 1 Mbit/s**.
4. **Bring-up commands** — `ip link`, `candump` filters, and a minimal Python / SocketCAN read example.
5. **Conflict check** — SPI / GPIO conflicts with the dual MCP2515 HAT if Orbis is **not** CAN.
6. **Power** — whether Orbis can share the 24 V motor supply or needs a separate rail (5 V / 3.3 V / etc.).

---

## 9. One-line summary

Bench is locked to **`can0` @ 1 Mbit/s**, motor **`0x141`**, LK-TECH V2.35, Waveshare MCP2515 dual HAT; **`can1` is free in software** and is the cleanest place for a CAN Orbis if overlays enable both channels. This repo has **no Orbis BR10 configuration yet**.
