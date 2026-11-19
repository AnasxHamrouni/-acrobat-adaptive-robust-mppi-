"""Identification runs on the rig: torque calibration (hold) and delay (step). Default dry-run.

Run on the Jetson with can0 up and the Pi streaming encoders:

    # on the Pi
    python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 0 --send 192.168.77.1:5600

    # on the Jetson
    acrobat-ident-run hold --config configs/default.yaml --levels 2 4 6 8
    acrobat-ident-run hold --config configs/default.yaml --levels 2 4 6 8 --confirm-live --confirm-ident
    acrobat-ident-run analyze data/2026-11-14/ident_hold_HHMMSS --p5 0.2977

Live needs --confirm-live, --confirm-ident and typing CONFIRM. |iq| stays within the
probe cap (1024 counts). Every run sends stop 0x81 on exit.
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

from acrobat.exceptions import AcrobatError, SafetyError
from acrobat.identify.rig import (
    Limits,
    UdpEncoderReceiver,
    analyze_hold,
    fit_runs,
    load_zero,
    record_release,
    measure_rest,
    profile_schedule,
    save_zero,
    analyze_steps,
    default_run_dir,
    hold_schedule,
    run_schedule,
    stairs_schedule,
    step_schedule,
)
from acrobat.safety import OPERATOR_LIVE_CONFIRM


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--config", type=Path, required=True, help="bench YAML (configs/default.yaml on the Jetson)")
    p.add_argument("--confirm-live", action="store_true", help="open SocketCAN; default is dry-run")
    p.add_argument("--confirm-ident", action="store_true", help="second live gate: send 0x88 and 0xA1")
    p.add_argument("--bind", default="0.0.0.0:5600", help="UDP address for the Pi encoder stream")
    p.add_argument("--rate-hz", type=float, default=200.0)
    p.add_argument("--out", type=Path, default=Path("data"))
    p.add_argument("--shoulder-limit-deg", type=float, default=60.0)
    p.add_argument("--tilt-limit-deg", type=float, default=75.0, help="0 disables (profile runs may turn link 2 over)")
    p.add_argument("--speed-limit", type=float, default=8.0, help="rad/s")
    p.add_argument("--stale-ms", type=float, default=50.0, help="abort if no encoder sample for this long")
    p.add_argument("--vbus-max", type=float, default=27.0, help="abort if the drive's bus voltage exceeds this (V)")
    p.add_argument("--flip-shoulder", action="store_true", help="shoulder encoder counts against the model's q1")
    p.add_argument("--flip-elbow", action="store_true", help="elbow encoder counts against the model's q2")
    p.add_argument("--zero", type=Path, default=Path("data/hang_zero.json"), help="saved hanging pose; used if the file exists")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="mode", required=True)
    hold = sub.add_parser("hold", help="static current levels: torque calibration")
    _common(hold)
    hold.add_argument("--levels", type=int, nargs="+", default=[2, 4, 6, 8], help="positive counts; each is run + and -")
    hold.add_argument("--hold-s", type=float, default=4.0)
    hold.add_argument("--rest-s", type=float, default=3.0)
    step = sub.add_parser("step", help="repeated current steps: delay")
    _common(step)
    step.add_argument("--iq", type=int, default=6)
    step.add_argument("--count", type=int, default=10)
    step.add_argument("--on-s", type=float, default=0.6)
    step.add_argument("--off-s", type=float, default=2.5)
    stairs = sub.add_parser("stairs", help="descending current staircase, link 1 clamped: friction and torque-speed curves")
    _common(stairs)
    stairs.add_argument("--levels", type=int, nargs="+", default=[300, 250, 200, 170, 150, 130, 115, 100, 90, 80, 70, 60, 50],
                        help="positive counts, largest first; each direction runs the whole list")
    stairs.add_argument("--step-s", type=float, default=3.0)
    stairs.add_argument("--rest-s", type=float, default=5.0)
    tcal = sub.add_parser("torque-cal", help="static torque calibration: link 2 tied to a spring scale, read it at each level")
    _common(tcal)
    tcal.add_argument("--direction", type=int, choices=(1, -1), required=True,
                      help="+1 or -1: the side the string is on (the motor pulls against it)")
    tcal.add_argument("--radius-m", type=float, required=True, help="string attachment distance from the elbow axis (m)")
    tcal.add_argument("--levels", type=int, nargs="+", default=[50, 100, 150, 200, 300, 400, 500, 600, 800, 1000],
                      help="positive counts, run in this order")
    tcal.add_argument("--hold-s", type=float, default=4.0)
    tcal.add_argument("--rest-s", type=float, default=2.0)
    tcal.add_argument("--repeat", type=int, default=1, help="run the whole level list this many times")
    tcal.add_argument("--motion-limit-deg", type=float, default=15.0,
                      help="abort if link 2 turns this far (string slipped or broke)")
    prof = sub.add_parser("profile", help="multi-sine current profile: identification runs")
    _common(prof)
    prof.add_argument("--amplitude", type=int, required=True, help="peak |iq| in counts")
    prof.add_argument("--duration-s", type=float, default=40.0)
    prof.add_argument("--freqs", default="fit", help="'fit', 'holdout', or comma-separated Hz")
    zero = sub.add_parser("zero", help="record the hanging pose (motor unpowered, arm hanging freely)")
    zero.add_argument("--bind", default="0.0.0.0:5600")
    zero.add_argument("--out", type=Path, default=Path("data/hang_zero.json"))
    zero.add_argument("--seconds", type=float, default=3.0)
    rel = sub.add_parser("release", help="log encoders only during a passive release (press the e-stop first)")
    rel.add_argument("--bind", default="0.0.0.0:5600")
    rel.add_argument("--out", type=Path, default=Path("data"))
    rel.add_argument("--seconds", type=float, default=25.0)
    rel.add_argument("--zero", type=Path, default=Path("data/hang_zero.json"))
    rel.add_argument("--until-rest", action="store_true", help="stop once the arm has swung and come back to rest")
    fit = sub.add_parser("fit", help="base-parameter fit on profile and release runs")
    fit.add_argument("run_dirs", type=Path, nargs="+")
    fit.add_argument("--p5", type=float, default=None, help="fix p5 = g*m2*lc2 (N*m) as the scale")
    fit.add_argument("--p4", type=float, default=None, help="fix p4 = g*(m1*lc1 + m2*l1) (N*m) as the scale")
    fit.add_argument("--signal", choices=("current", "command"), default="current")
    fit.add_argument("--delay-ms", type=float, default=0.0)
    fit.add_argument("--cutoff-hz", type=float, default=6.0)
    fit.add_argument("--no-motor-friction", action="store_true")
    fit.add_argument("--out", type=Path, default=None, help="write the fit JSON here")
    an = sub.add_parser("analyze", help="analyse a finished run directory")
    an.add_argument("run_dir", type=Path)
    an.add_argument("--p5", type=float, default=None, help="g*m2*lc2 in N*m (needed for hold runs)")
    return parser


def _segments(args: argparse.Namespace):
    if args.mode == "profile":
        from acrobat.identify.excitation_design import FIT_FREQS_HZ, HOLDOUT_FREQS_HZ, make_torque_profile

        if args.freqs == "fit":
            freqs = FIT_FREQS_HZ
        elif args.freqs == "holdout":
            freqs = HOLDOUT_FREQS_HZ
        else:
            freqs = tuple(float(f) for f in args.freqs.split(","))
        dt = 1.0 / args.rate_hz
        shape = make_torque_profile(float(args.amplitude), freqs_hz=freqs, duration_s=args.duration_s, dt_s=dt)
        return profile_schedule([int(round(v)) for v in shape.tau_nm], dt_s=dt)
    if args.mode == "stairs":
        return stairs_schedule(args.levels, step_s=args.step_s, rest_s=args.rest_s)
    if args.mode == "hold":
        levels: list[int] = []
        for level in args.levels:
            if level <= 0:
                raise SafetyError("--levels takes positive counts; both signs are run")
            levels += [level, -level]
        return hold_schedule(levels, hold_s=args.hold_s, rest_s=args.rest_s)
    return step_schedule(args.iq, count=args.count, on_s=args.on_s, off_s=args.off_s)


def _interrupt_on_hangup(signum, frame) -> None:  # noqa: ARG001
    """A dropped SSH session (SIGHUP) or a kill (SIGTERM) must stop the motor like Ctrl-C does."""
    raise KeyboardInterrupt(f"signal {signum}")


def install_stop_signals() -> None:
    for name in ("SIGHUP", "SIGTERM"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _interrupt_on_hangup)


def _read_scale(iq: int, expect_kg: float, *, input_fn: Callable[[str], str]) -> float | None:
    """Ask for the scale reading in kg. Enter skips the level; 'q' (or a closed terminal) stops the session."""
    while True:
        try:
            text = input_fn(f"  scale reading for {iq:+d} counts in kg (expected ~{expect_kg:.2f}; Enter = skip, q = stop): ").strip()
        except EOFError:
            raise KeyboardInterrupt from None
        if text == "":
            return None
        if text.lower() == "q":
            raise KeyboardInterrupt
        try:
            value = float(text.replace(",", "."))
        except ValueError:
            print("  not a number, try again")
            continue
        if value < 0.0:
            print("  negative reading; give the magnitude")
            continue
        return value


def _torque_cal(args: argparse.Namespace, confirm_fn: Callable[[], str] | None, input_fn: Callable[[str], str]) -> int:
    from acrobat.identify.torque_cal import run_session

    if args.hold_s < 2.5:
        raise SafetyError("--hold-s must be at least 2.5 s (the analysis averages the last 2 s)")
    peak = max(args.levels)
    print(f"torque-cal: direction {args.direction:+d}, radius {args.radius_m} m, levels {args.levels} counts x {args.repeat}, "
          f"hold {args.hold_s:g} s, peak |iq| {peak}")
    print(f"limits: shoulder {args.shoulder_limit_deg} deg, link-2 motion {args.motion_limit_deg} deg, "
          f"speed {args.speed_limit} rad/s, encoder stale {args.stale_ms} ms, bus {args.vbus_max} V")
    if not args.confirm_live:
        print("dry-run: no CAN opened, no command sent. Add --confirm-live --confirm-ident to run.")
        return 0
    if not args.confirm_ident:
        raise SafetyError("live run needs --confirm-ident as well as --confirm-live")
    answer = (confirm_fn or (lambda: input(f"Link 1 clamped, link 2 tied to the scale, e-stop in hand. Type {OPERATOR_LIVE_CONFIRM}: ").strip()))()
    if answer != OPERATOR_LIVE_CONFIRM:
        raise SafetyError("not confirmed; nothing sent")

    from acrobat.config import load_config
    from acrobat.motor import MotorCAN

    limits = Limits(
        shoulder_deg=args.shoulder_limit_deg, tilt_deg=float("inf"), speed_rad_s=args.speed_limit,
        stale_ms=args.stale_ms, vbus_max_v=args.vbus_max, link2_motion_deg=args.motion_limit_deg,
    )
    sign = (-1 if args.flip_shoulder else 1, -1 if args.flip_elbow else 1)
    zero_counts = load_zero(args.zero) if args.zero.exists() else None
    out_dir = default_run_dir(args.out, "torquecal")
    receiver = UdpEncoderReceiver(args.bind)
    try:
        with MotorCAN(load_config(args.config), armed=True, allow_torque_closed_loop=True, allow_torque_zero_iq=True) as motor:
            try:
                session = run_session(
                    motor, receiver, out_dir=out_dir, levels=args.levels, direction=args.direction, radius_m=args.radius_m,
                    read_fn=lambda iq, exp: _read_scale(iq, exp, input_fn=input_fn), limits=limits,
                    hold_s=args.hold_s, rest_s=args.rest_s, repeat=args.repeat,
                    rate_hz=args.rate_hz, sign=sign, zero=zero_counts,
                )
            except KeyboardInterrupt:
                print("stopped by the operator; readings so far are saved")
                session = json.loads((out_dir / "session.json").read_text())
    finally:
        receiver.close()
    done = sum(1 for e in session["entries"] if e.get("scale_kg") is not None)
    print(f"session dir: {out_dir}  readings: {done}  stopped: {session.get('stopped')}")
    return 0 if not session.get("stopped") else 2


def main(argv: Sequence[str] | None = None, *, confirm_fn: Callable[[], str] | None = None,
         input_fn: Callable[[str], str] = input) -> int:
    args = build_parser().parse_args(argv)
    if getattr(args, "confirm_live", False):
        install_stop_signals()
    try:
        if args.mode == "torque-cal":
            return _torque_cal(args, confirm_fn, input_fn)
        if args.mode == "zero":
            receiver = UdpEncoderReceiver(args.bind)
            try:
                counts = measure_rest(receiver, duration_s=args.seconds, limits=Limits())
            finally:
                receiver.close()
            path = save_zero(args.out, counts, note="hanging pose, motor unpowered")
            print(f"hanging zero saved to {path}: shoulder {counts[0]}, elbow {counts[1]} counts")
            return 0
        if args.mode == "release":
            if not args.zero.exists():
                raise SafetyError(f"no saved hanging zero at {args.zero}; run 'zero' first")
            receiver = UdpEncoderReceiver(args.bind)
            try:
                if args.until_rest:
                    print(f"recording (max {args.seconds:g} s): lift, release, step back; stops when the arm is at rest.")
                else:
                    print(f"recording {args.seconds:g} s: lift the arm, let it go, repeat. Motor must be unpowered.")
                res = record_release(
                    receiver, default_run_dir(args.out, "release"), duration_s=args.seconds,
                    zero=load_zero(args.zero), until_rest=args.until_rest,
                )
            finally:
                receiver.close()
            print(f"run dir: {res.run_dir}  encoder samples {res.encoder_rows}")
            return 0
        if args.mode == "fit":
            fixed = {k: v for k, v in (("p4", args.p4), ("p5", args.p5)) if v is not None}
            if not fixed:
                raise SafetyError("give --p4 or --p5 to set the scale")
            result = fit_runs(
                args.run_dirs,
                fixed=fixed,
                torque_signal=args.signal,
                delay_s=args.delay_ms / 1000.0,
                cutoff_hz=args.cutoff_hz,
                motor_friction=not args.no_motor_friction,
            )
            text = json.dumps(result, indent=2)
            if args.out is not None:
                args.out.write_text(text, encoding="utf-8")
            fitd = result["fit"]
            print(f"samples {result['samples']}, condition {fitd['condition_number']:.1f}, residual rms {result['residual_rms_nm']}")
            for name, value in fitd["values"].items():
                rel = result["relative_std"].get(name)
                print(f"  {name:4s} {value: .6g}" + (f"  ±{100 * rel:.1f}%" if rel is not None and np.isfinite(rel) else "  (fixed)"))
            for warning in fitd["warnings"]:
                print(f"  WARNING: {warning}")
            return 0
        if args.mode == "analyze":
            summary = json.loads((args.run_dir / "summary.json").read_text(encoding="utf-8"))
            if summary["mode"] == "hold":
                if args.p5 is None:
                    raise SafetyError("hold analysis needs --p5 (g*m2*lc2)")
                result = analyze_hold(args.run_dir, p5=args.p5)
            else:
                result = analyze_steps(args.run_dir)
            text = json.dumps(result, indent=2)
            (args.run_dir / "analysis.json").write_text(text, encoding="utf-8")
            print(text)
            return 0

        segments = _segments(args)
        duration = segments[-1].t1
        peak = max(abs(s.iq) for s in segments)
        print(f"{args.mode}: {len(segments)} segments, {duration:.1f} s, peak |iq| {peak} counts, {args.rate_hz:g} Hz")
        print(
            f"limits: shoulder {args.shoulder_limit_deg} deg, link-2 tilt "
            f"{(str(args.tilt_limit_deg) + ' deg') if args.tilt_limit_deg > 0 else 'off'}, "
            f"speed {args.speed_limit} rad/s, encoder stale {args.stale_ms} ms"
        )
        live = bool(args.confirm_live)
        if not live:
            print("dry-run: no CAN opened, no command sent. Add --confirm-live --confirm-ident to run.")
            return 0
        if not args.confirm_ident:
            raise SafetyError("live run needs --confirm-ident as well as --confirm-live")
        answer = (confirm_fn or (lambda: input(f"Arm hanging still, belt on, e-stop in hand. Type {OPERATOR_LIVE_CONFIRM}: ").strip()))()
        if answer != OPERATOR_LIVE_CONFIRM:
            raise SafetyError("not confirmed; nothing sent")

        from acrobat.config import load_config
        from acrobat.motor import MotorCAN

        config = load_config(args.config)
        limits = Limits(
            shoulder_deg=args.shoulder_limit_deg,
            tilt_deg=args.tilt_limit_deg if args.tilt_limit_deg > 0 else float("inf"),
            speed_rad_s=args.speed_limit,
            stale_ms=args.stale_ms,
            vbus_max_v=args.vbus_max,
        )
        sign = (-1 if args.flip_shoulder else 1, -1 if args.flip_elbow else 1)
        zero_counts = load_zero(args.zero) if args.zero.exists() else None
        print(f"zero: {'saved hanging pose ' + str(args.zero) if zero_counts else 'still pose at start (no saved zero)'}")
        receiver = UdpEncoderReceiver(args.bind)
        try:
            with MotorCAN(config, armed=True, allow_torque_closed_loop=True, allow_torque_zero_iq=True) as motor:
                result = run_schedule(
                    motor, receiver, segments, default_run_dir(args.out, args.mode), mode=args.mode,
                    rate_hz=args.rate_hz, limits=limits, sign=sign, zero=zero_counts,
                )
        finally:
            receiver.close()
        print(f"run dir: {result.run_dir}")
        print(f"commands {result.command_rows}, encoder samples {result.encoder_rows}, aborted: {result.aborted}")
        print(f"highest bus voltage seen: {result.summary.get('vbus_max_seen_v')} V (limit {args.vbus_max} V)")
        return 0 if result.aborted is None else 2
    except AcrobatError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
