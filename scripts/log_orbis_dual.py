#!/usr/bin/env python3
"""Read both Orbis encoders on one clock, and optionally command the elbow motor.

One process owns SPI and CAN. Passive runs do not open the motor unless
``--with-motor`` is set, and that read-only session does not send ``0x81`` on
exit. A commanded run (``--confirm-motion``) sends either one first-version
``0xA8``, a position reference, or — only after a torque-probe verdict of
``iq_feedback_present`` — an ``iqControl`` reference. It then sends ``0x81``.

This logger still bit-bangs the retired SPI1 pins (elbow NCS GPIO18, shoulder
NCS GPIO16). The encoders are now on SPI0; see docs/bench-wiring.md. Do not
use this script for a new reading-rate benchmark until it calls HardwareOrbis.

Examples (on the Pi, .venv active):
  python3 scripts/log_orbis_dual.py --duration-s 20 --csv data/passive_swing.csv
  python3 scripts/log_orbis_dual.py --confirm-motion --delta-deg 0.25 --speed-dps 2 \\
      --csv data/orbis_cmd.csv
  python3 scripts/log_orbis_dual.py --confirm-motion --play data/excitation/fit.csv \\
      --max-travel-deg 30 --csv data/excitation_run.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from dataclasses import replace
from pathlib import Path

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
    "cmd_delta_deg",
    "cmd_speed_dps",
    "iq_cmd",
)


def read_joint(bus: BitbangOrbis, ncs: int, *, nbytes: int, multiturn: bool) -> dict:
    bus.select(ncs)
    raw = bus.xfer([0x00] * max(3, nbytes))
    return find_frame(raw, multiturn=multiturn)


def _import_bench():
    src = Path(__file__).resolve().parents[1] / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    from acrobat.config import load_config
    from acrobat.exceptions import AcrobatError, SafetyError
    from acrobat.identify.excitation import (
        DEFAULT_TRAVEL_CAP_DEG,
        load_current_csv,
        load_position_csv,
    )
    from acrobat.identify.playback import (
        horizon_s,
        require_iq_feedback,
        schedule_current,
        schedule_one_shot,
        schedule_position,
    )
    from acrobat.motor import MotorCAN
    from acrobat.safety import require_healthy_state1, warn_and_countdown

    return {
        "load_config": load_config,
        "AcrobatError": AcrobatError,
        "SafetyError": SafetyError,
        "DEFAULT_TRAVEL_CAP_DEG": DEFAULT_TRAVEL_CAP_DEG,
        "load_current_csv": load_current_csv,
        "load_position_csv": load_position_csv,
        "horizon_s": horizon_s,
        "require_iq_feedback": require_iq_feedback,
        "schedule_current": schedule_current,
        "schedule_one_shot": schedule_one_shot,
        "schedule_position": schedule_position,
        "MotorCAN": MotorCAN,
        "require_healthy_state1": require_healthy_state1,
        "warn_and_countdown": warn_and_countdown,
    }


def build_schedule(args, bench: dict):
    """Return (events, wants_torque) or raise SafetyError. No hardware yet."""

    modes = sum(
        bool(flag)
        for flag in (
            args.delta_deg is not None,
            args.play is not None,
            args.play_iq is not None,
        )
    )
    if modes > 1:
        raise bench["SafetyError"]("Pass only one of --delta-deg, --play, or --play-iq")
    if modes == 0:
        return [], False
    if not args.confirm_motion:
        raise bench["SafetyError"](
            "Refusing motion: pass --confirm-motion. No CAN bus was opened."
        )
    config = bench["load_config"](args.config)
    if args.delta_deg is not None:
        if args.speed_dps is None:
            raise bench["SafetyError"]("--delta-deg requires --speed-dps")
        events = bench["schedule_one_shot"](
            delta_deg=args.delta_deg,
            speed_dps=args.speed_dps,
            safety=config.safety,
        )
        return events, False
    if args.play is not None:
        ref = bench["load_position_csv"](args.play)
        events = bench["schedule_position"](
            ref,
            travel_cap_deg=args.max_travel_deg,
            min_speed_dps=config.safety.min_speed_dps,
            max_speed_dps=min(config.safety.max_speed_dps, args.max_speed_dps),
            max_step_deg=config.safety.max_incremental_angle_deg,
        )
        return events, False
    bench["require_iq_feedback"](args.probe_summary)
    ref = bench["load_current_csv"](args.play_iq)
    return bench["schedule_current"](ref), True


def open_motor(config_path: Path, *, command: bool, torque: bool):
    bench = _import_bench()
    config = bench["load_config"](config_path)
    if not command:
        config = replace(config, safety=replace(config.safety, send_stop_on_exit=False))
    motor = bench["MotorCAN"](
        config,
        armed=command,
        dry_run=False,
        allow_torque_closed_loop=torque,
    )
    motor.connect()
    return motor


def main(argv: list[str] | None = None) -> int:
    bench = _import_bench()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", type=Path, default=Path("data/orbis_dual.csv"))
    p.add_argument(
        "--duration-s",
        type=float,
        default=None,
        help="Log length. Default 5 s, or long enough to cover a played reference.",
    )
    p.add_argument("--period-s", type=float, default=0.05)
    p.add_argument("--half-us", type=float, default=8.0)
    p.add_argument("--ts-us", type=float, default=150.0)
    p.add_argument("--nbytes", type=int, default=6)
    p.add_argument(
        "--with-motor",
        action="store_true",
        help="Also log motor multi-turn angle 0x92 (no motion, no stop on exit)",
    )
    p.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    p.add_argument("--confirm-motion", action="store_true")
    p.add_argument("--delta-deg", type=float, default=None)
    p.add_argument("--speed-dps", type=float, default=None)
    p.add_argument("--play", type=Path, default=None, help="Position reference CSV")
    p.add_argument("--play-iq", type=Path, default=None, help="iqControl reference CSV")
    p.add_argument(
        "--probe-summary",
        type=Path,
        default=None,
        help="acrobat-torque-probe summary JSON. Required with --play-iq.",
    )
    p.add_argument(
        "--max-travel-deg",
        type=float,
        default=bench["DEFAULT_TRAVEL_CAP_DEG"],
    )
    p.add_argument("--max-speed-dps", type=float, default=2.0)
    args = p.parse_args(argv)

    if args.play_iq is not None and args.probe_summary is None:
        print(
            "Refusing 0xA1 playback: pass --probe-summary from acrobat-torque-probe. "
            "No CAN bus was opened.",
            file=sys.stderr,
        )
        return 2

    try:
        events, wants_torque = build_schedule(args, bench)
    except bench["AcrobatError"] as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2

    commanding = bool(events)
    duration = args.duration_s
    if duration is None:
        duration = bench["horizon_s"](events) if commanding else 5.0

    bus = BitbangOrbis(
        ncs=NCS_ELBOW,
        mode1=True,
        half_clk_s=args.half_us * 1e-6,
        ts_s=args.ts_us * 1e-6,
        tp_s=30e-6,
    )
    motor = None
    sent_stop = False
    exit_code = 0
    n = elbow_ok = shoulder_ok = 0
    path = args.csv
    try:
        if commanding or args.with_motor:
            motor = open_motor(args.config, command=commanding, torque=wants_torque)
        if commanding and motor is not None:
            state1 = motor.read_state1()
            bench["require_healthy_state1"](state1, motor.config.safety)
            kinds = {event.kind for event in events}
            bench["warn_and_countdown"](
                max(3.0, float(motor.config.safety.motion_countdown_s)),
                message=(
                    "This logger will command the elbow motor, then send 0x81. "
                    f"commands={sorted(kinds)}  duration={duration:.1f} s"
                ),
            )
            if wants_torque:
                motor.enable(countdown=False)

        path.parent.mkdir(parents=True, exist_ok=True)
        print(
            f"dual log  elbow=GPIO{NCS_ELBOW}  shoulder=GPIO{NCS_SHOULDER}  "
            f"motor={'on' if motor is not None else 'off'}  "
            f"commands={len(events)}  -> {path}"
        )
        pending = list(events)
        t0 = time.perf_counter()
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            while (time.perf_counter() - t0) < duration:
                t = time.perf_counter() - t0
                cmd_delta = 0.0
                cmd_speed = 0.0
                iq_cmd = 0
                while pending and pending[0].t_s <= t:
                    event = pending.pop(0)
                    if motor is None:
                        raise RuntimeError("command scheduled without a motor session")
                    if event.kind == "a8":
                        motor.incremental_move(
                            angle_deg=event.delta_deg, speed_dps=event.speed_dps
                        )
                        cmd_delta += event.delta_deg
                        cmd_speed = event.speed_dps
                    elif event.kind == "a1":
                        motor.refresh_torque_closed_loop(event.iq)
                        iq_cmd = event.iq
                    elif event.kind == "stop":
                        motor.stop()
                        sent_stop = True
                elbow = read_joint(bus, NCS_ELBOW, nbytes=args.nbytes, multiturn=True)
                shoulder = read_joint(bus, NCS_SHOULDER, nbytes=args.nbytes, multiturn=True)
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
                        "cmd_delta_deg": f"{cmd_delta:.4f}",
                        "cmd_speed_dps": f"{cmd_speed:.4f}",
                        "iq_cmd": iq_cmd,
                    }
                )
                f.flush()
                print(
                    f"t={t:6.2f}  elbow={elbow['deg']:7.2f}° crc={elbow['ok']}  "
                    f"shoulder={shoulder['deg']:7.2f}° crc={shoulder['ok']}  "
                    f"motor={motor_deg or '-'}  "
                    f"cmd={cmd_delta:.3f}°/{cmd_speed:.1f}  iq={iq_cmd}"
                )
                time.sleep(args.period_s)
    except KeyboardInterrupt:
        print()
    except Exception as exc:
        print(f"Log failed: {exc}", file=sys.stderr)
        exit_code = 1
    finally:
        bus.close()
        if motor is not None:
            if commanding and not sent_stop:
                try:
                    motor.stop()
                except Exception as exc:
                    print(f"stop 0x81 failed: {exc}", file=sys.stderr)
            motor.disconnect()
    if n:
        print(
            f"Stopped. samples={n}  "
            f"elbow_crc={100.0 * elbow_ok / n:.1f}%  "
            f"shoulder_crc={100.0 * shoulder_ok / n:.1f}%"
        )
    if path.is_file():
        print(f"wrote {path}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
