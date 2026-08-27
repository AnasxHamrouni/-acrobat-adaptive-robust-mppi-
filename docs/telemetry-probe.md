# Telemetry-only 0x92 probe

`acrobat-telemetry-probe` characterizes **verified 0x92 state telemetry reliability** on the bench motor. It does **not** command motion and does **not** send stop `0x81`.

Live TX is **`0x92` only**. The tool never transmits `0xA8`, `0x81`, `0x88`, `0xA0`, `0xA1`, `0xA2`, `0xA4`, torque/current/velocity-mode, absolute-position, enable-only, PID, or ROM commands. `0x9A` is also not sent; State 1 voltage is recorded as unavailable.

All angles are **INTERNAL MOTOR ANGLE** decoded from `0x92`. They are not output-shaft or joint accuracy.

Default is **dry-run**. `--confirm-live` is required before opening SocketCAN or transmitting `0x92`. There is no operator `CONFIRM` prompt and no motion countdown, because this tool never commands motion.

`--duration-s` is required and must be in **[5, 120]** seconds. `--sample-hz` is optional, default **10 Hz**, bounded to **[5, 20] Hz**. Isolated missed replies continue; **five consecutive** missed valid `0x92` replies abort. Abort does **not** send `0x81`.

No plots or PDFs. Each run writes non-overwriting `raw.csv`, `summary.json`, `metadata.json`, and `config_snapshot.yaml` under `data/YYYY-MM-DD/telemetry_probe_HHMMSS/`.

## Dry-run (no CAN)

Use a virtual example config. Omit `--confirm-live` (or pass `--dry-run`).

```bash
acrobat-telemetry-probe --config configs/example.yaml --duration-s 5

acrobat-telemetry-probe --config configs/extended_example.yaml --duration-s 10 --sample-hz 10
```

Dry-run prints the planned `0x92` rate, duration, CAN channel, bitrate, request/response IDs, and allowed TX list (`0x92` only). It does not open a bus or transmit.

## Confirmed live (operator only)

Bring up physical `can0` first. Use a SocketCAN hardware config (`configs/default.yaml` or `configs/extended_can0.yaml`). Do **not** pass `configs/extended_example.yaml` or `configs/example.yaml` with `--confirm-live` on the Pi (those use python-can’s virtual backend). Successful live startup must log `Opened socketcan can0`, never `Opened virtual can0`.

```bash
acrobat-telemetry-probe --config configs/default.yaml --duration-s 30 --sample-hz 10 --confirm-live

acrobat-telemetry-probe --config configs/extended_can0.yaml --duration-s 60 --sample-hz 10 --confirm-live
```

Before any transmit, the CLI prints:

- planned `0x92` rate and duration
- CAN channel and bitrate from YAML
- request and response arbitration IDs
- allowed TX opcodes: **`0x92` only**
- a warning that this sends telemetry queries only and does not command motion or stopping
