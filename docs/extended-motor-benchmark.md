# Extended pre-mount motor benchmark

`acrobat-extended-motor-benchmark` characterizes **internal motor angle** (`0x92`) at larger travels and higher commanded speeds than the original campaign CLIs. Results are **INTERNAL MOTOR ANGLE ONLY**. They do not establish output-shaft or joint angle, torque, power, efficiency, thermal limits, or braking performance.

Verified live TX remains `0x92`, `0xA8`, and `0x81`. `0x81` is a **stop command**, not active hold or braking. Default is **dry-run**. Live requires `--confirm-live` and `--confirm-extended-motor-benchmark`, plus `--max-travel-deg` and `--max-speed-dps`.

SocketCAN `channel`, `bitrate`, `timeout_s`, and `receive_own_messages: false` come from YAML. Do not hard-code `can0`. `configs/extended_example.yaml` is a virtual-bus example with `safety.max_speed_dps: 20`. For a Pi, copy your SocketCAN YAML and raise `safety.max_speed_dps` to at least the commanded speed.

Existing campaign CLIs keep the 10 deg/s hard cap. This suite needs `--allow-high-speed` for commanded speeds above 10 deg/s (hard cap 20). Amplitudes above 30° still need `--allow-large-travel`. Speeds above 2 deg/s still need `--allow-moderate-speed`. YAML `safety.max_speed_dps` still binds.

After any issued `0xA8`, abort / timeout / Ctrl+C sends exactly one best-effort `0x81` cleanup stop. A single `0x92` timeout is not motor failure. Isolated telemetry losses continue; five consecutive missed valid replies abort (same threshold as the telemetry-loss benchmark).

## Dry-run (no CAN)

```bash
acrobat-extended-motor-benchmark --config configs/extended_example.yaml \
  --mode travel_speed_sweep --allow-large-travel --allow-moderate-speed --allow-high-speed

acrobat-extended-motor-benchmark --config configs/extended_example.yaml \
  --mode large_step_response --allow-large-travel --allow-moderate-speed --allow-high-speed

acrobat-extended-motor-benchmark --config configs/extended_example.yaml \
  --mode reversal_cycles --allow-large-travel --allow-moderate-speed --allow-high-speed

acrobat-extended-motor-benchmark --config configs/extended_example.yaml \
  --mode stop_response --allow-mid-motion-stop --allow-large-travel --allow-moderate-speed --allow-high-speed

acrobat-extended-motor-benchmark --config configs/extended_example.yaml \
  --mode moderate_endurance --allow-endurance --allow-moderate-speed
```

## Confirmed live (operator only)

Replace `CONFIG` with a YAML file whose `can.channel` / `bitrate` / `timeout_s` match the bench. Type `CONFIRM` after the countdown.

```bash
acrobat-extended-motor-benchmark --config CONFIG \
  --mode travel_speed_sweep --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 2000 --max-speed-dps 20

acrobat-extended-motor-benchmark --config CONFIG \
  --mode large_step_response --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 2000 --max-speed-dps 20

acrobat-extended-motor-benchmark --config CONFIG \
  --mode reversal_cycles --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 6000 --max-speed-dps 20

acrobat-extended-motor-benchmark --config CONFIG \
  --mode stop_response --allow-mid-motion-stop --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 1000 --max-speed-dps 20

acrobat-extended-motor-benchmark --config CONFIG \
  --mode moderate_endurance --allow-endurance --allow-moderate-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 1500 --max-speed-dps 10
```

Longer endurance (`--cycles` greater than 20) also requires `--confirm-extended-endurance`.

Each run writes non-overwriting `raw.csv`, `summary.json`, `config_snapshot.yaml`, `plan.json`, and `report.md` under `data/YYYY-MM-DD/<test_type>_HHMMSS/`.
