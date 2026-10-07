# Powered backdrive probe (`0xA1` iqControl=0)

`acrobat-backdrive-probe` tests **manual backdrivability** while the motor matches the **intended MPPI zero-torque state**:

- `0x88` motor on
- `0xA1` torque closed-loop with **`iqControl=0`**
- periodic `0xA1` refresh (default 20 Hz) during the window

This is **not** position mode (`0xA8`). Campaign / MPPI-bench CLIs still never send `0xA1`.

## Safety

- Rotor **free** (unloaded, unmounted).
- 24 V / **2 A** current limit, physical e-stop ready.
- **You** manually backdrive the rotor during the window (slowly, both directions if safe).
- Default `iqControl=0` only; optional `|iq|<=4` for near-zero hold.
- `0x81` is **stop**, not hold or braking.
- `current_raw` is **not** Nm.

Default is **dry-run**. Live requires `--confirm-live`, `--confirm-backdrive-probe`, and typing `CONFIRM`.

## Sequence

1. `0x9A` health + baseline `0x9C` / `0x92`
2. `0x88` enable
3. Initial `0xA1` with `iqControl=0`
4. For `--duration-s` (default 20 s): refresh `0xA1` at `--torque-refresh-hz` (default 10 Hz, **each refresh waits for a reply**) and sample `0x9C`/`0x92` at `--sample-hz` (default 10 Hz, max 10).
5. `0x81` stop + short post-stop sample

## Verdicts

| Verdict | Meaning |
|---|---|
| `backdrive_observed` | Manual motion detected (angle range ≥ 1°) under zero-torque mode |
| `limited_motion` | Some motion, below the 1° threshold |
| `no_manual_motion` | Angle range < 0.5° — operator may not have moved the rotor |
| `torque_mode_not_confirmed` | Initial `0xA1` had no accepted reply |
| `not_run` | Dry-run |

Artifacts: `data/YYYY-MM-DD/backdrive_probe_HHMMSS/`.

## Dry-run

```bash
acrobat-backdrive-probe --config configs/example.yaml
```

## Live (Jetson, the host that owns can0)

```bash
sudo bash scripts/bringup_jetson_can0.sh

acrobat-backdrive-probe \
  --config configs/extended_can0.yaml \
  --duration-s 20 \
  --sample-hz 10 \
  --torque-refresh-hz 10 \
  --confirm-live \
  --confirm-backdrive-probe
```

Type `CONFIRM`, then **slowly backdrive the rotor by hand** during the countdown + 20 s window.
