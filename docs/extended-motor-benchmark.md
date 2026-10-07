# Extended pre-mount motor benchmark

`acrobat-extended-motor-benchmark` characterizes **internal motor angle** (`0x92`) at larger travels and higher commanded speeds than the original campaign CLIs. Results are **INTERNAL MOTOR ANGLE ONLY**. They do not establish output-shaft or joint angle, torque, power, efficiency, thermal limits, or braking performance.

Verified live TX remains `0x92`, `0xA8`, and `0x81`. `0x81` is a **stop command**, not active hold or braking. Default is **dry-run**. Live requires `--confirm-live` and `--confirm-extended-motor-benchmark`, plus `--max-travel-deg` and `--max-speed-dps`.

## Configs

- `configs/extended_example.yaml` is **not** a live hardware config. It uses python-can's **virtual** backend for laptop dry-runs. Do not pass it with `--confirm-live` on the Pi.
- `configs/extended_can0.yaml` is the **physical CAN0** config: `interface: socketcan`, `channel: can0`, `bitrate: 1000000`, `timeout_s: 0.25`, `receive_own_messages: false`, `safety.max_speed_dps: 120.0`. Motor/node IDs match `configs/default.yaml`.
- Successful live startup must print **`Opened socketcan can0`**, never **`Opened virtual can0`**. If you see `Opened virtual can0`, you loaded the wrong YAML (virtual backend) and the motor will not receive `0x9A`/`0x92`/`0xA8`.

YAML `channel`, `bitrate`, `timeout_s`, and `receive_own_messages` come from the selected file. Existing campaign CLIs keep the 10 deg/s hard cap. This suite needs `--allow-high-speed` for commanded speeds above 10 deg/s (hard cap 20). Speeds above 20 need `--allow-very-high-speed` (hard cap 50). Speeds above 50 need `--allow-extreme-speed` (hard cap 120). Amplitudes above 30° still need `--allow-large-travel`. Speeds above 2 deg/s still need `--allow-moderate-speed`. YAML `safety.max_speed_dps` still binds.

`travel_speed_sweep` through ±90 deg at up to 20 deg/s is allowed only when those CLI flags plus `--confirm-live` and `--confirm-extended-motor-benchmark` are supplied. 50 deg/s additionally needs `--allow-very-high-speed` and `--max-speed-dps 50`. 120 deg/s needs `--allow-extreme-speed` and `--max-speed-dps 120`. There is **no braking command**: `0x81` is stop/coast. The YAML file does not arm motion by itself.

To skip the slow 2 deg/s / small-travel campaign and build the MPPI motor handbook, follow [mppi-motor-handbook.md](mppi-motor-handbook.md). Use `--speeds-dps 5,10,20` on `travel_speed_sweep` if you do not want the 2 deg/s sweep points.

After any issued `0xA8`, abort / timeout / Ctrl+C / telemetry-loss abort (including during `post_stop`) sends exactly one session-level best-effort `0x81` cleanup stop (`final_cleanup_stop_*` in `summary.json`). A normal per-trial `0x81` does not count as that cleanup and does not suppress it. `0x81` is stop, not active hold or braking. A single `0x92` timeout is not motor failure. Isolated telemetry losses continue; five consecutive missed **valid** replies abort (same threshold as the telemetry-loss benchmark). Query-shaped host echoes (`92 00 00 00 00 00 00 00`) are discarded and the wait continues until the original 0.25 s deadline. They are logged as `host_query_echo` / `host_echo_count`, not as motor `invalid_candidate` rows, and they never decode as internal motor angle. `receive_own_messages` stays false. A SocketCAN/MCP251x ID filter cannot drop those echoes without also dropping legitimate same-ID motor replies.

## Dry-run (no CAN)

Use the virtual example config:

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

acrobat-extended-motor-benchmark --config configs/extended_example.yaml \
  --mode multi_revolution_reversal --speeds-dps 120 --revolutions 8 \
  --allow-endurance --allow-large-travel --allow-moderate-speed \
  --allow-high-speed --allow-very-high-speed --allow-extreme-speed
```

## Confirmed live (operator only)

Use **`configs/extended_can0.yaml`**. Type `CONFIRM` after the countdown. Bring up physical `can0` on the Jetson first (`scripts/bringup_jetson_can0.sh`, see `docs/bench-wiring.md`). Startup must log `Opened socketcan can0`.

```bash
acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode travel_speed_sweep --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 2000 --max-speed-dps 20

acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode large_step_response --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 2000 --max-speed-dps 20

acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode reversal_cycles --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 6000 --max-speed-dps 20

acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode stop_response --allow-mid-motion-stop --allow-large-travel --allow-moderate-speed --allow-high-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 1000 --max-speed-dps 20

acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode moderate_endurance --allow-endurance --allow-moderate-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 1500 --max-speed-dps 10

acrobat-extended-motor-benchmark --config configs/extended_can0.yaml \
  --mode multi_revolution_reversal --speeds-dps 120 --revolutions 8 \
  --allow-endurance --allow-large-travel --allow-moderate-speed \
  --allow-high-speed --allow-very-high-speed --allow-extreme-speed \
  --confirm-live --confirm-extended-motor-benchmark \
  --max-travel-deg 8000 --max-speed-dps 120
```

Longer endurance (`--cycles` greater than 20) also requires `--confirm-extended-endurance`.

Each run writes non-overwriting `raw.csv`, `summary.json`, `config_snapshot.yaml`, `plan.json`, and `report.md` under `data/YYYY-MM-DD/<test_type>_HHMMSS/`.

## Summarize a completed run (no CAN)

After a live or dry-run directory exists, print copy/paste-friendly metrics without plots or PDFs:

```bash
acrobat-summarize-run data/YYYY-MM-DD/extended_travel_speed_sweep_HHMMSS
acrobat-inspect-run data/YYYY-MM-DD/extended_travel_speed_sweep_HHMMSS --trial-id 6
```

`acrobat-inspect-run` prints the ordered event timeline around one trial (default 6): condition, relative timing from that trial’s `0xA8` and normal `0x81`, counts, missing-reply metadata, last/first 20 valid internal-motor-angle samples around the normal stop, and abort-cleanup outcome. It never writes, plots, or opens CAN. See [inspect-run.md](inspect-run.md).

This reads `summary.json` and optional `raw.csv` only. Missing fields print as `not present`. Angles are **internal motor angle** from `0x92`, not output-shaft or joint motion. See [summarize-run.md](summarize-run.md).
