# Summarize one completed run

`acrobat-summarize-run` prints a concise, deterministic text report of **one** run directory to stdout. It is read-only: no plots, no PDFs, no CAN, and no writes to `summary.json` / `raw.csv`.

Angles are **INTERNAL MOTOR ANGLE ONLY** (decoded from `0x92`). The tool does not claim output-shaft or joint motion, torque, or braking performance.

```bash
acrobat-summarize-run PATH_TO_RUN_DIR
```

Example:

```bash
acrobat-summarize-run data/2026-08-27/extended_travel_speed_sweep_120000
```

The directory must contain `summary.json`. `raw.csv` is optional. If `test_type` is absent, `test_name` is used. Telemetry-reliability fields and CSV columns that are missing are printed as `not present`.

For a per-trial event timeline (default trial 6), use `acrobat-inspect-run`. See [inspect-run.md](inspect-run.md).
