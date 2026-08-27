# Inspect one trial in a completed run

`acrobat-inspect-run` prints a concise, deterministic **event timeline** for one trial in an existing run directory. It is read-only: no CAN, no writes to `raw.csv` / `summary.json`, no plots, and no PDFs.

Angles are **INTERNAL MOTOR ANGLE ONLY** (decoded from `0x92`). The tool does not claim output-shaft or joint motion, torque, or braking performance. `0x81` is a **stop command**, not active hold or braking.

```bash
acrobat-inspect-run PATH_TO_RUN_DIR [--trial-id N]
```

`--trial-id` defaults to **6**. The inspector understands raw schema version 2 columns (`timestamp_monotonic_s`, `timestamp_utc`, loss counters, `rejection_reason`, `reply_latency_s`). Missing fields and incomplete trials print as `not present`.

## Example

```bash
acrobat-inspect-run data/2026-08-27/extended_travel_speed_sweep_120000

acrobat-inspect-run data/2026-08-27/extended_travel_speed_sweep_120000 --trial-id 6
```

For the selected trial the stdout report includes:

1. Trial condition (`requested_delta_deg`, `command_speed_dps`)
2. Ordered event timeline (monotonic timestamp, phase, event type, quality flag, command/response hex, internal motor angle, reply latency, loss counters, rejection reason)
3. Relative timing from that trial’s `0xA8` command and its **normal** per-trial `0x81` stop
4. Counts by phase, event type, quality flag, and rejection reason
5. The last 20 valid internal-motor-angle samples before the normal stop, and the first 20 after it
6. Exact timing and metadata for each missing `0x92` reply (`sample_loss`)
7. Whether a session-level abort-cleanup `0x81` was issued, its timestamp, and outcome

Query-shaped host echoes appear as `event_type=host_query_echo` and are distinct from motor `invalid_candidate` rows. They are not decoded as internal motor angle.

A normal per-trial `0x81` (`phase=post_stop`) is distinct from abort cleanup (`phase=abort_cleanup`). Cleanup is session-level and is reported even when inspecting a single trial.
