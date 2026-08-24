# Acrobat MS12025 V3 motor benchmark report

> INTERNAL MOTOR ANGLE ONLY — not output-shaft or Acrobat joint accuracy. MS12025 V3 multi-turn 0x92 uses signed little-endian DATA[1:7] at 0.01 deg/LSB; clockwise is positive. Motion uses incremental 0xA8 at 2.0 deg/s; stop is 0x81.

## Inventory

- Live runs: **33**
- Dry-run runs: **0**
- Parse warnings: **0**

### Counts by experiment

| Experiment | N |
|---|---:|
| `actuator_characterize` | 5 |
| `angle_read` | 8 |
| `encoder_noise` | 2 |
| `health_check` | 6 |
| `incremental_position` | 5 |
| `post_stop_drift` | 7 |

## Post-stop drift (internal motor angle)

Pre-stop settled delta is taken at **+2.0 s** after `0xA8`. Post-stop relaxation is drift vs that settled angle at **+10 s** after `0x81`.

| Requested Δ (deg) | N | Settled Δ mean | Move error mean | Relaxation mean | Abs relaxation mean |
|---:|---:|---:|---:|---:|---:|
| -0.50 | 1 | -0.4900 | 0.0100 | 0.1400 | 0.1400 |
| -0.25 | 1 | -0.2600 | -0.0100 | 0.1100 | 0.1100 |
| -0.10 | 1 | -0.1100 | -0.0100 | 0.0700 | 0.0700 |
| +0.10 | 1 | 0.1100 | 0.0100 | -0.0500 | 0.0500 |
| +0.25 | 1 | 0.2400 | -0.0100 | -0.1500 | 0.1500 |
| +0.50 | 1 | 0.5000 | 0.0000 | -0.2800 | 0.2800 |

## Encoder noise (`0x90`)

| Run | Samples | Mean | Stdev | Min | Max | Unique |
|---|---:|---:|---:|---:|---:|---:|
| `encoder_noise_141605` | 20 | 11385.400 | 0.503 | 11385 | 11386 | 2 |
| `encoder_noise_141856` | 200 | 11386.000 | 0.000 | 11386 | 11386 | 1 |

## Figures

### `post_stop_settled_vs_requested`

![post_stop_settled_vs_requested](figures/post_stop_settled_vs_requested.png)

### `post_stop_relaxation_vs_requested`

![post_stop_relaxation_vs_requested](figures/post_stop_relaxation_vs_requested.png)

### `post_stop_drift_timelines`

![post_stop_drift_timelines](figures/post_stop_drift_timelines.png)

### `encoder_noise_stdev`

![encoder_noise_stdev](figures/encoder_noise_stdev.png)

### `inventory_counts`

![inventory_counts](figures/inventory_counts.png)

## Protocol notes

- Same-ID replies on `0x141` (node 1).
- Multi-turn `0x92`: signed LE `DATA[1:7]`, 0.01 deg/LSB, clockwise positive.
- Incremental motion `0xA8` at 2.0 deg/s; stop `0x81`.
- Supply context: 24 V / 2 A limit (physical; not software-enforced).

## Artifacts

- `tables/` — derived CSV/JSON
- `figures/` — plots
- `provenance.json` — source hashes and tool metadata

