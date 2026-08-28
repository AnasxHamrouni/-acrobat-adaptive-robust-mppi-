"""Powered low-impedance backdrive probe (0xA1 iqControl=0, not a campaign test).

Models the motor state intended for later MPPI torque control: enabled (``0x88``),
torque closed-loop (``0xA1``) with zero ``iqControl``, and periodic ``0xA1``
refresh while the operator manually backdrives the free rotor.

Campaign CLIs never import this module to transmit. Live TX:
``0x9A``, ``0x9C``, ``0x92``, ``0x88``, repeated ``0xA1``, ``0x81``.
Never ``0xA8``, ``0xA0``, ``0xA2``, ``0xA4``, ``0x280``, PID, or ROM.
``current_raw`` is not Nm. ``0x81`` is stop, not hold or braking.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from typing import Any, Callable, Sequence

from acrobat.campaign.schema import TEST_BACKDRIVE_PROBE
from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError, CommunicationError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import (
    TORQUE_PROBE_MAX_ABS_IQ,
    build_enable,
    build_stop,
    build_torque_closed_loop,
    payload_hex,
)
from acrobat.runlog import (
    CsvLogger,
    collect_metadata,
    create_run_directory,
    utc_now_iso,
    write_config_snapshot,
    write_json,
)
from acrobat.safety import require_healthy_state1, warn_and_countdown

ALLOWED_TX = ("0x9A", "0x9C", "0x92", "0x88", "0xA1", "0x81")
FORBIDDEN_TX = (0xA0, 0xA2, 0xA4, 0xA8, 0x280)
DEFAULT_IQ_CONTROL = 0
DEFAULT_DURATION_S = 20.0
DURATION_MIN_S = 10.0
DURATION_MAX_S = 60.0
DEFAULT_SAMPLE_HZ = 10.0
SAMPLE_HZ_MIN = 5.0
SAMPLE_HZ_MAX = 10.0
DEFAULT_TORQUE_REFRESH_HZ = 10.0
TORQUE_REFRESH_HZ_MIN = 5.0
TORQUE_REFRESH_HZ_MAX = 20.0
POST_STOP_S = 0.5
POST_TORQUE_ENTER_S = 0.05
MOTION_MIN_RANGE_DEG = 0.5
BACKDRIVE_RANGE_DEG = 1.0
BACKDRIVE_SPEED_RAW = 1

CSV_FIELDS = (
    "timestamp_utc",
    "monotonic_s",
    "phase",
    "event",
    "command",
    "payload_hex",
    "current_raw",
    "speed_raw",
    "angle_deg",
    "temperature_raw",
    "note",
)

PROBE_WARNING = (
    "BACKDRIVE PROBE — enabled torque mode 0xA1 with iqControl=0 (low impedance). "
    "Manually backdrive the FREE rotor during the window. Matches intended MPPI "
    "zero-torque hold state, not position mode 0xA8. 24 V / 2 A. E-stop ready. "
    "current_raw is NOT newton-metres. 0x81 is stop, not hold. "
    "Never 0xA8/0xA0/0xA2/0xA4/0x280."
)


def validate_backdrive_probe_args(
    *,
    iq_control: int,
    duration_s: float,
    sample_hz: float,
    torque_refresh_hz: float,
) -> tuple[int, float, float, float]:
    iq = int(iq_control)
    if iq != 0:
        if abs(iq) > min(4, TORQUE_PROBE_MAX_ABS_IQ):
            raise SafetyError(
                f"--iq-control must be 0 (default) or |iq|<=4 for near-zero hold; "
                f"got {iq}"
            )
    duration = float(duration_s)
    rate = float(sample_hz)
    refresh = float(torque_refresh_hz)
    if not math.isfinite(duration) or not (DURATION_MIN_S <= duration <= DURATION_MAX_S):
        raise SafetyError(
            f"--duration-s must be finite in [{DURATION_MIN_S:g}, {DURATION_MAX_S:g}] s"
        )
    if not math.isfinite(rate) or not (SAMPLE_HZ_MIN <= rate <= SAMPLE_HZ_MAX):
        raise SafetyError(
            f"--sample-hz must be finite in [{SAMPLE_HZ_MIN:g}, {SAMPLE_HZ_MAX:g}] Hz"
        )
    if not math.isfinite(refresh) or not (
        TORQUE_REFRESH_HZ_MIN <= refresh <= TORQUE_REFRESH_HZ_MAX
    ):
        raise SafetyError(
            f"--torque-refresh-hz must be finite in "
            f"[{TORQUE_REFRESH_HZ_MIN:g}, {TORQUE_REFRESH_HZ_MAX:g}] Hz"
        )
    return iq, duration, rate, refresh


def classify_backdrivability(
    *,
    angles_deg: Sequence[float],
    currents_raw: Sequence[int],
    speeds_raw: Sequence[int],
    iq_control: int,
    a1_initial_reply: bool,
) -> dict[str, Any]:
    """Summarize manual backdrive under powered iq=0 torque mode."""

    angles = [float(a) for a in angles_deg]
    currents = [int(c) for c in currents_raw]
    speeds = [int(s) for s in speeds_raw]
    angle_range = 0.0
    if len(angles) >= 2:
        angle_range = max(angles) - min(angles)
    peak_abs_speed = max((abs(v) for v in speeds), default=0)
    peak_abs_current = max((abs(v) for v in currents), default=0)
    current_span = 0
    if currents:
        current_span = max(currents) - min(currents)

    motion_detected = angle_range >= MOTION_MIN_RANGE_DEG
    backdrive_likely = (
        angle_range >= BACKDRIVE_RANGE_DEG and peak_abs_speed >= BACKDRIVE_SPEED_RAW
    )

    if not a1_initial_reply:
        verdict = "torque_mode_not_confirmed"
        assessment = (
            "Initial 0xA1 did not get an accepted reply. Do not interpret "
            "backdrive samples as powered zero-torque mode."
        )
    elif not motion_detected:
        verdict = "no_manual_motion"
        assessment = (
            f"Internal angle range {angle_range:.3f} deg is below "
            f"{MOTION_MIN_RANGE_DEG:g} deg. Either the rotor was not backdriven "
            "during the window or motion was too small to detect."
        )
    elif backdrive_likely:
        verdict = "backdrive_observed"
        assessment = (
            f"Manual backdrive detected under 0xA1 iqControl={iq_control}: "
            f"angle range {angle_range:.2f} deg, peak |speed_raw| {peak_abs_speed}, "
            f"peak |current_raw| {peak_abs_current}. The drive appears to allow "
            "motion in zero-torque mode. current_raw is not Nm; stiffness was "
            "not quantified."
        )
    else:
        verdict = "limited_motion"
        assessment = (
            f"Some angle motion ({angle_range:.2f} deg) but below the "
            f"{BACKDRIVE_RANGE_DEG:g} deg backdrive threshold. Repeat with slower, "
            "deliberate manual motion or inspect raw.csv."
        )

    return {
        "verdict": verdict,
        "assessment": assessment,
        "iq_control": iq_control,
        "a1_initial_reply": a1_initial_reply,
        "motion_detected": motion_detected,
        "backdrive_likely": backdrive_likely,
        "angle_range_deg": angle_range,
        "peak_abs_speed_raw": peak_abs_speed,
        "peak_abs_current_raw": peak_abs_current,
        "current_span_raw": current_span,
        "sample_count": len(angles),
        "claims_newton_metres": False,
        "mppi_intended_state": "0x88 enable + periodic 0xA1 iqControl=0",
        "thresholds": {
            "motion_min_range_deg": MOTION_MIN_RANGE_DEG,
            "backdrive_range_deg": BACKDRIVE_RANGE_DEG,
            "backdrive_speed_raw": BACKDRIVE_SPEED_RAW,
        },
    }


def print_probe_plan(
    config: BenchConfig,
    *,
    iq_control: int,
    duration_s: float,
    sample_hz: float,
    torque_refresh_hz: float,
    dry_run: bool,
) -> None:
    command = build_torque_closed_loop(iq_control)
    print(PROBE_WARNING, flush=True)
    print(f"  dry-run: {dry_run}")
    print(
        f"  SocketCAN from YAML: interface={config.can.interface} "
        f"channel={config.can.channel} bitrate={config.can.bitrate} "
        f"timeout_s={config.can.timeout_s} "
        f"receive_own_messages={config.can.receive_own_messages}"
    )
    print(
        f"  request ID: 0x{config.motor.command_id:03X}  "
        f"response ID: 0x{config.motor.response_id:03X}"
    )
    print(
        f"  0xA1 iqControl={iq_control}  packed: {payload_hex(command)}  "
        f"refresh {torque_refresh_hz:g} Hz"
    )
    print(
        f"  backdrive window: {duration_s:g} s  sample {sample_hz:g} Hz  "
        f"then 0x81, post-stop {POST_STOP_S:g} s"
    )
    print(
        "  OPERATOR: during the window, slowly backdrive the FREE rotor by hand "
        "(both directions if safe)."
    )
    print(f"  allowed TX opcodes: {', '.join(ALLOWED_TX)}")
    print(
        "  never TX: 0xA8, 0xA0, 0xA2, 0xA4, 0x280, PID/ROM. "
        "0x81 is stop, not hold or braking."
    )


def run_backdrive_probe(
    config: BenchConfig,
    *,
    iq_control: int,
    duration_s: float,
    sample_hz: float,
    torque_refresh_hz: float,
    dry_run: bool,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
    utc_fn: Callable[[], str] = utc_now_iso,
    countdown_fn: Callable[..., None] | None = None,
) -> int:
    iq_control, duration_s, sample_hz, torque_refresh_hz = validate_backdrive_probe_args(
        iq_control=iq_control,
        duration_s=duration_s,
        sample_hz=sample_hz,
        torque_refresh_hz=torque_refresh_hz,
    )
    print_probe_plan(
        config,
        iq_control=iq_control,
        duration_s=duration_s,
        sample_hz=sample_hz,
        torque_refresh_hz=torque_refresh_hz,
        dry_run=dry_run,
    )

    run = create_run_directory(config, TEST_BACKDRIVE_PROBE)
    write_config_snapshot(run, config)
    config_hash = hashlib.sha256(
        json.dumps(config.raw, sort_keys=True).encode("utf-8")
    ).hexdigest()
    extra = {
        "allowed_tx": list(ALLOWED_TX),
        "iq_control": iq_control,
        "duration_s": duration_s,
        "sample_hz": sample_hz,
        "torque_refresh_hz": torque_refresh_hz,
        "post_stop_s": POST_STOP_S,
        "warning": PROBE_WARNING,
        "never_sends": ["0xA8", "0xA0", "0xA2", "0xA4", "0x280"],
        "command_hex": payload_hex(build_torque_closed_loop(iq_control)),
        "config_hash_sha256": config_hash,
        "claims_newton_metres": False,
        "mppi_intended_state": "0x88 enable + periodic 0xA1 iqControl=0",
        "stop_command_meaning": "0x81 is stop, not active hold or braking",
    }
    metadata = collect_metadata(
        config,
        test_name=TEST_BACKDRIVE_PROBE,
        dry_run=dry_run,
        armed=True,
        extra=extra,
    )
    write_json(run.metadata_path, metadata)
    print(f"  run dir: {run.path}", flush=True)

    csv_log = CsvLogger(run.csv_path, CSV_FIELDS)
    summary: dict[str, Any] = {
        "test_name": TEST_BACKDRIVE_PROBE,
        "test_type": TEST_BACKDRIVE_PROBE,
        "ok": False,
        "dry_run": dry_run,
        "run_dir": str(run.path),
        "run_id": run.path.name,
        "failures": [],
        "disclaimer": PROBE_WARNING,
        "allowed_tx": list(ALLOWED_TX),
        "iq_control": iq_control,
        "duration_s": duration_s,
        "sample_hz": sample_hz,
        "torque_refresh_hz": torque_refresh_hz,
        "claims_newton_metres": False,
        "git_commit": metadata.get("git_commit"),
        "config_hash_sha256": config_hash,
        "started_at_utc": utc_fn(),
        "backdrive": None,
    }

    if dry_run:
        summary["ok"] = True
        summary["note"] = "dry-run: no CAN open, no 0xA1 transmit"
        summary["backdrive"] = {
            "verdict": "not_run",
            "assessment": "Dry-run only. No backdrive evidence collected.",
            "claims_newton_metres": False,
        }
        summary["finished_at_utc"] = utc_fn()
        csv_log.close()
        write_json(run.summary_path, summary)
        print("  dry-run complete (no CAN)", flush=True)
        return 0

    do_countdown = countdown_fn or warn_and_countdown
    try:
        do_countdown(
            config.safety.motion_countdown_s,
            message=(
                f"About to enable 0x88 and enter 0xA1 iqControl={iq_control} for "
                f"{duration_s:g} s. Manually backdrive the FREE rotor during the window."
            ),
        )
        with MotorCAN(
            config,
            armed=True,
            dry_run=False,
            allow_torque_closed_loop=True,
            allow_torque_zero_iq=True,
        ) as motor:
            code = _run_live(
                motor,
                config=config,
                run=run,
                csv_log=csv_log,
                summary=summary,
                iq_control=iq_control,
                duration_s=duration_s,
                sample_hz=sample_hz,
                torque_refresh_hz=torque_refresh_hz,
                sleep_fn=sleep_fn,
                monotonic_fn=monotonic_fn,
                utc_fn=utc_fn,
            )
        backdrive = summary.get("backdrive") or {}
        print(f"  verdict: {backdrive.get('verdict')}", flush=True)
        print(f"  {backdrive.get('assessment', '')}", flush=True)
        return code
    except KeyboardInterrupt:
        summary["failures"].append("interrupted")
        summary["finished_at_utc"] = utc_fn()
        write_json(run.summary_path, summary)
        print("Interrupted. Stop 0x81 is sent on MotorCAN exit.", file=sys.stderr)
        return 130
    except AcrobatError as exc:
        summary["failures"].append(str(exc))
        summary["finished_at_utc"] = utc_fn()
        write_json(run.summary_path, summary)
        print(f"Backdrive probe failed: {exc}", file=sys.stderr)
        return 1
    finally:
        csv_log.close()


def _run_live(
    motor: MotorCAN,
    *,
    config: BenchConfig,
    run: Any,
    csv_log: CsvLogger,
    summary: dict[str, Any],
    iq_control: int,
    duration_s: float,
    sample_hz: float,
    torque_refresh_hz: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    utc_fn: Callable[[], str],
) -> int:
    def row(
        *,
        phase: str,
        event: str,
        command: str = "",
        payload: bytes | None = None,
        current_raw: int | None = None,
        speed_raw: int | None = None,
        angle_deg: float | None = None,
        temperature_raw: int | None = None,
        note: str = "",
    ) -> None:
        csv_log.write(
            {
                "timestamp_utc": utc_fn(),
                "monotonic_s": f"{monotonic_fn():.6f}",
                "phase": phase,
                "event": event,
                "command": command,
                "payload_hex": payload_hex(payload) if payload is not None else "",
                "current_raw": "" if current_raw is None else str(current_raw),
                "speed_raw": "" if speed_raw is None else str(speed_raw),
                "angle_deg": "" if angle_deg is None else f"{angle_deg:.4f}",
                "temperature_raw": "" if temperature_raw is None else str(temperature_raw),
                "note": note,
            }
        )

    sample_period = 1.0 / sample_hz
    refresh_period = 1.0 / torque_refresh_hz

    state1 = motor.read_state1()
    row(
        phase="preflight",
        event="state1",
        command="0x9A",
        payload=state1.payload,
        note=f"voltage_v={state1.voltage_v:.2f} error=0x{state1.error_byte:02X}",
    )
    require_healthy_state1(state1, config.safety)

    baseline_s2 = motor.read_state2()
    row(
        phase="preflight",
        event="state2",
        command="0x9C",
        payload=baseline_s2.payload,
        current_raw=baseline_s2.current_raw,
        speed_raw=baseline_s2.speed_raw,
        temperature_raw=baseline_s2.temperature_raw,
    )
    baseline_angle = motor.read_multi_turn()
    row(
        phase="preflight",
        event="angle",
        command="0x92",
        payload=baseline_angle.payload,
        angle_deg=baseline_angle.angle_deg,
        note="INTERNAL MOTOR ANGLE from 0x92",
    )

    motor.enable(countdown=False)
    row(phase="enable", event="tx", command="0x88", payload=build_enable())

    a1_initial_reply = False
    try:
        reply = motor.send_torque_closed_loop(iq_control)
        a1_initial_reply = True
        row(
            phase="torque_enter",
            event="a1_reply",
            command="0xA1",
            payload=reply.payload,
            current_raw=reply.current_raw,
            speed_raw=reply.speed_raw,
            temperature_raw=reply.temperature_raw,
            note=f"iqControl={iq_control}",
        )
    except CommunicationError:
        row(
            phase="torque_enter",
            event="a1_timeout",
            command="0xA1",
            payload=build_torque_closed_loop(iq_control),
            note="initial 0xA1 had no accepted reply; continuing refresh attempts",
        )

    sleep_fn(POST_TORQUE_ENTER_S)

    angles: list[float] = []
    currents: list[int] = []
    speeds: list[int] = []
    torque_refresh_count = 0

    window_end = monotonic_fn() + duration_s
    next_sample = monotonic_fn()
    next_refresh = monotonic_fn()
    row(
        phase="backdrive",
        event="window_start",
        command="0xA1",
        note=(
            f"manual backdrive window {duration_s:g} s; "
            f"iqControl={iq_control}; refresh {torque_refresh_hz:g} Hz"
        ),
    )

    while monotonic_fn() < window_end:
        now = monotonic_fn()
        due_refresh = now >= next_refresh
        due_sample = now >= next_sample
        if due_refresh:
            try:
                motor.refresh_torque_closed_loop(iq_control, expect_reply=True)
            except CommunicationError as exc:
                row(
                    phase="backdrive",
                    event="a1_refresh_timeout",
                    command="0xA1",
                    payload=build_torque_closed_loop(iq_control),
                    note=str(exc),
                )
            else:
                torque_refresh_count += 1
                if torque_refresh_count <= 3 or torque_refresh_count % 10 == 0:
                    row(
                        phase="backdrive",
                        event="a1_refresh",
                        command="0xA1",
                        payload=build_torque_closed_loop(iq_control),
                        note=f"refresh #{torque_refresh_count}",
                    )
            next_refresh += refresh_period
        if due_sample:
            s2 = motor.read_state2()
            ang = motor.read_multi_turn()
            angles.append(ang.angle_deg)
            currents.append(s2.current_raw)
            speeds.append(s2.speed_raw)
            row(
                phase="backdrive",
                event="sample",
                command="0x9C",
                payload=s2.payload,
                current_raw=s2.current_raw,
                speed_raw=s2.speed_raw,
                temperature_raw=s2.temperature_raw,
            )
            row(
                phase="backdrive",
                event="angle",
                command="0x92",
                payload=ang.payload,
                angle_deg=ang.angle_deg,
            )
            next_sample += sample_period
        if not due_refresh and not due_sample:
            sleep_fn(max(0.0, min(next_sample, next_refresh, window_end) - monotonic_fn()))

    row(
        phase="backdrive",
        event="window_end",
        note=f"torque_refresh_count={torque_refresh_count}",
    )

    motor.stop()
    row(phase="stop", event="tx", command="0x81", payload=build_stop())
    sleep_fn(POST_STOP_S)
    post_s2 = motor.read_state2()
    post_ang = motor.read_multi_turn()
    row(
        phase="post_stop",
        event="state2",
        command="0x9C",
        payload=post_s2.payload,
        current_raw=post_s2.current_raw,
        speed_raw=post_s2.speed_raw,
        temperature_raw=post_s2.temperature_raw,
    )
    row(
        phase="post_stop",
        event="angle",
        command="0x92",
        payload=post_ang.payload,
        angle_deg=post_ang.angle_deg,
    )

    sent_cmds = [
        int(item["command"])
        for item in motor.trace
        if item.get("direction") == "tx" and item.get("command") is not None
    ]
    forbidden_seen = sorted({cmd for cmd in sent_cmds if cmd in FORBIDDEN_TX})
    if forbidden_seen:
        raise SafetyError(
            "internal error: forbidden opcode(s) transmitted: "
            + ", ".join(f"0x{c:02X}" for c in forbidden_seen)
        )

    backdrive = classify_backdrivability(
        angles_deg=angles,
        currents_raw=currents,
        speeds_raw=speeds,
        iq_control=iq_control,
        a1_initial_reply=a1_initial_reply,
    )
    summary["ok"] = True
    summary["backdrive"] = backdrive
    summary["baseline"] = {
        "voltage_v": state1.voltage_v,
        "error_byte": state1.error_byte,
        "current_raw": baseline_s2.current_raw,
        "speed_raw": baseline_s2.speed_raw,
        "angle_deg": baseline_angle.angle_deg,
        "angle_source": "internal motor angle from 0x92",
    }
    summary["window"] = {
        "angle_deg": angles,
        "current_raw": currents,
        "speed_raw": speeds,
        "torque_refresh_count": torque_refresh_count,
    }
    summary["post_stop"] = {
        "current_raw": post_s2.current_raw,
        "speed_raw": post_s2.speed_raw,
        "angle_deg": post_ang.angle_deg,
    }
    summary["tx_opcodes"] = sorted({f"0x{c:02X}" for c in sent_cmds})
    summary["finished_at_utc"] = utc_fn()
    write_json(run.summary_path, summary)
    return 0
