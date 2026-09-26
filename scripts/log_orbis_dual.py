#!/usr/bin/env python3
"""Read both Orbis encoders on one clock, optionally with motor 0x92.

Read-only. Does not send 0x88 or 0xA8. With --with-motor the CAN session
does not send stop 0x81 on exit, so a concurrent incremental-position
command is not cut short when this logger ends.

Elbow NCS = GPIO18, shoulder NCS = GPIO16 (same bus as test_orbis_spi1.py).

Examples (on the Pi, .venv active):
  python3 scripts/log_orbis_dual.py --duration-s 5 --csv data/orbis_dual.csv
  python3 scripts/log_orbis_dual.py --with-motor --duration-s 8 --csv data/orbis_dual_motor.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from dataclasses import replace
from pathlib import Path

# scripts/ is not a package; import the bit-bang reader beside this file.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_orbis_spi1 import (  # noqa: E402
    NCS_ELBOW,
    NCS_SHOULDER,
    BitbangOrbis,
    find_frame,
)

CSV_FIELDS = (
    "t_s",
    "elbow_mt",
    "elbow_pos",
    "elbow_deg",
    "elbow_crc_ok",
    "shoulder_mt",
    "shoulder_pos",
    "shoulder_deg",
    "shoulder_crc_ok",
    "motor_deg",
)


def read_joint(bus: BitbangOrbis, ncs: int, *, nbytes: int, multiturn: bool) -> dict:
    bus.select(ncs)
    raw = bus.xfer([0x00] * max(3, nbytes))
    return find_frame(raw, multiturn=multiturn)


def open_motor_readonly(config_path: Path):
    """CAN reader that does not coast the motor when the logger exits."""
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    from acrobat.config import load_config
    from acrobat.motor import MotorCAN

    config = load_config(config_path)
    config = replace(config, safety=replace(config.safety, send_stop_on_exit=False))
    motor = MotorCAN(config, armed=False, dry_run=False)
    motor.connect()
    return motor


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", type=Path, default=Path("data/orbis_dual.csv"))
    p.add_argument("--duration-s", type=float, default=5.0)
    p.add_argument("--period-s", type=float, default=0.05)
    p.add_argument("--half-us", type=float, default=8.0)
    p.add_argument("--ts-us", type=float, default=150.0)
    p.add_argument("--nbytes", type=int, default=6)
    p.add_argument(
        "--with-motor",
        action="store_true",
        help="Also log motor multi-turn angle 0x92 (no motion, no stop on exit)",
    )
    p.add_argument(
        "--config",
        type=Path,
        default=Path("configs/default.yaml"),
        help="Bench YAML used only with --with-motor",
    )
    args = p.parse_args(argv)

    bus = BitbangOrbis(
        ncs=NCS_ELBOW,
        mode1=True,
        half_clk_s=args.half_us * 1e-6,
        ts_s=args.ts_us * 1e-6,
        tp_s=30e-6,
    )
    motor = None
    if args.with_motor:
        try:
            motor = open_motor_readonly(args.config)
        except Exception as exc:
            bus.close()
            print(f"CAN open failed: {exc}", file=sys.stderr)
            return 1

    path = args.csv
    path.parent.mkdir(parents=True, exist_ok=True)
    print(
        f"dual log  elbow=GPIO{NCS_ELBOW}  shoulder=GPIO{NCS_SHOULDER}  "
        f"motor={'0x92' if motor is not None else 'off'}  -> {path}"
    )
    n = elbow_ok = shoulder_ok = 0
    t0 = time.perf_counter()
    try:
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            while (time.perf_counter() - t0) < args.duration_s:
                t = time.perf_counter() - t0
                elbow = read_joint(
                    bus, NCS_ELBOW, nbytes=args.nbytes, multiturn=True
                )
                shoulder = read_joint(
                    bus, NCS_SHOULDER, nbytes=args.nbytes, multiturn=True
                )
                motor_deg = ""
                if motor is not None:
                    motor_deg = f"{motor.read_multi_turn().angle_deg:.4f}"
                n += 1
                elbow_ok += int(bool(elbow["ok"]))
                shoulder_ok += int(bool(shoulder["ok"]))
                writer.writerow(
                    {
                        "t_s": f"{t:.4f}",
                        "elbow_mt": elbow["multiturn"],
                        "elbow_pos": elbow["pos"],
                        "elbow_deg": f"{elbow['deg']:.4f}",
                        "elbow_crc_ok": int(bool(elbow["ok"])),
                        "shoulder_mt": shoulder["multiturn"],
                        "shoulder_pos": shoulder["pos"],
                        "shoulder_deg": f"{shoulder['deg']:.4f}",
                        "shoulder_crc_ok": int(bool(shoulder["ok"])),
                        "motor_deg": motor_deg,
                    }
                )
                f.flush()
                print(
                    f"t={t:6.2f}  elbow={elbow['deg']:7.2f}° crc={elbow['ok']}  "
                    f"shoulder={shoulder['deg']:7.2f}° crc={shoulder['ok']}  "
                    f"motor={motor_deg or '-'}"
                )
                time.sleep(args.period_s)
    except KeyboardInterrupt:
        print()
    finally:
        bus.close()
        if motor is not None:
            motor.disconnect()
    if n:
        print(
            f"Stopped. samples={n}  "
            f"elbow_crc={100.0 * elbow_ok / n:.1f}%  "
            f"shoulder_crc={100.0 * shoulder_ok / n:.1f}%"
        )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
