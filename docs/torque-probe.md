# Torque closed-loop capability probe (`0xA1`)

`acrobat-torque-probe` is a **separate, opt-in diagnostic**. It checks whether this **MS12025 V3** answers LK V2.35 **torque current closed-loop** `0xA1`. Campaign / MPPI-bench CLIs still never send `0xA1`.

The vendor protocol documents `0xA1` for **MF / MH / MG**. Open-loop `0xA0` is the documented MS-series current path. Product listings claim a current loop exists; that is **unconfirmed** on this firmware until this probe runs.

This tool does **not** measure newton-metres, identify elbow-to-shoulder dynamics, or enable MPPI torque control. `current_raw` from `0x9C` / an `0xA1` reply is an uncalibrated integer.

## Safety

- Rotor **free** (unloaded, unmounted, nothing that can pinch).
- 24 V supply with a **2 A** current limit.
- Physical e-stop / power cut ready.
- `0x81` is a **stop**, not active hold or braking.
- Default `|iqControl|` is **8** (cap **1024** since 2026-11-14; it was 32). Vendor full-scale is ±2048; this CLI will not send that.
- Never `0xA8`, `0xA0`, `0xA2`, `0xA4`, multi-motor `0x280`, PID, or ROM.
- Host-query / TX echoes on `0x141` are discarded (`receive_own_messages=false`, plus software reject of an exact request copy).

Default is **dry-run**. Live requires `--confirm-live`, `--confirm-torque-probe`, and typing `CONFIRM`.

## Sequence

1. `0x9A` health (voltage + error byte).
2. Baseline `0x9C` (`current_raw` / `speed_raw`) and `0x92` (internal motor angle).
3. `0x88` motor-on.
4. One `0xA1` with tiny `iqControl` (`DATA[4:5]` int16 LE).
5. Sample `0x9C` + `0x92` for `--hold-s` (default 1 s).
6. `0x81` stop, then a short post-stop sample.

## How to read the verdict

| Verdict | Meaning |
|---|---|
| `unsupported_or_unresponsive` | No accepted `0xA1` reply, no `current_raw` change, no motion. Treat `0xA1` as unimplemented on this MS firmware. Keep using `0xA8` for position characterization. |
| `a1_reply_without_effort` | An `0xA1`-shaped reply arrived, but effort/motion did not change. Do not raise current without a new plan. |
| `iq_feedback_present` | `current_raw` moved after the command. A current loop is **likely**. Still not Nm and not permission to raise current. |
| `motion_without_iq_feedback` | Angle or `speed_raw` moved without `current_raw` change. Do not treat as confirmed torque mode. |
| `not_run` | Dry-run. No evidence. |

Artifacts: `data/YYYY-MM-DD/torque_probe_HHMMSS/` (`raw.csv`, `summary.json`, `metadata.json`, `config_snapshot.yaml`). This experiment type is **not** in the MPPI campaign set.

## Dry-run (no CAN)

```bash
acrobat-torque-probe --config configs/example.yaml
```

## Confirmed live (operator only)

Bring up physical `can0`. Use `configs/default.yaml` or `configs/extended_can0.yaml`. Successful live startup must log `Opened socketcan can0`, never `Opened virtual can0`.

```bash
acrobat-torque-probe \
  --config configs/extended_can0.yaml \
  --iq-control 8 \
  --hold-s 1 \
  --sample-hz 10 \
  --confirm-live \
  --confirm-torque-probe
```

Then type `CONFIRM`. Keep a hand on the e-stop. If the verdict is `unsupported_or_unresponsive`, stop; do not increase `iqControl`.
