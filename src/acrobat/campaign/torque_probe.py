"""Opt-in 0xA1 torque-closed-loop capability probe (not a campaign test).

LK V2.35 documents single-motor torque closed-loop as opcode ``0xA1`` with
``iqControl`` in ``DATA[4:5]``. That command is specified for MF / MH / MG.
This bench motor is an MS12025 V3; support is unconfirmed until this probe
runs on hardware.

Campaign CLIs never import this module to transmit. Live TX here is
``0x9A``, ``0x9C``, ``0x92``, ``0x88``, one tiny ``0xA1``, and ``0x81``.
Never ``0xA8``, ``0xA0``, ``0xA2``, ``0xA4``, ``0x280``, PID, or ROM.
``0x81`` is a stop, not active hold or braking. ``current_raw`` is not Nm.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from typing import Any, Callable, Sequence

from acrobat.campaign.schema import TEST_TORQUE_PROBE
from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError, CommunicationError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import (
    TORQUE_PROBE_MAX_ABS_IQ,
    TorqueClosedLoopReply,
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
DEFAULT_IQ_CONTROL = 8
DEFAULT_HOLD_S = 1.0
HOLD_S_MIN = 0.5
HOLD_S_MAX = 3.0
DEFAULT_SAMPLE_HZ = 10.0
SAMPLE_HZ_MIN = 5.0
SAMPLE_HZ_MAX = 20.0
POST_STOP_S = 0.5
IQ_RESPONSE_LSB = 2
ANGLE_MOTION_DEG = 0.05
SPEED_MOTION_RAW = 1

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
    "TORQUE PROBE — empirical check of LK V2.35 0xA1 (iqControl) on this "
    "MS12025 V3. Vendor docs list 0xA1 for MF/MH/MG; MS-series support is "
    "unconfirmed. Rotor must be FREE. 24 V / 2 A current-limited PSU. "
    "Physical e-stop ready. current_raw is NOT newton-metres. 0x81 is stop, "
    "not hold or braking. Never 0xA8/0xA0/0xA2/0xA4/0x280."
)


def validate_torque_probe_args(
    *,
    iq_control: int,
    hold_s: float,
    sample_hz: float,
) -> tuple[int, float, float]:
    iq = int(iq_control)
    if iq == 0:
        raise SafetyError("iqControl must be nonzero (0 is no effort / query-shaped)")
    if abs(iq) > TORQUE_PROBE_MAX_ABS_IQ:
        raise SafetyError(
            f"--iq-control |{iq}| exceeds probe cap {TORQUE_PROBE_MAX_ABS_IQ} "
            "(vendor full-scale is ±2048; this tool will not send that)"
        )
    hold = float(hold_s)
    rate = float(sample_hz)
    if not math.isfinite(hold) or not (HOLD_S_MIN <= hold <= HOLD_S_MAX):
        raise SafetyError(
            f"--hold-s must be finite in [{HOLD_S_MIN:g}, {HOLD_S_MAX:g}] s"
        )
    if not math.isfinite(rate) or not (SAMPLE_HZ_MIN <= rate <= SAMPLE_HZ_MAX):
        raise SafetyError(
            f"--sample-hz must be finite in [{SAMPLE_HZ_MIN:g}, {SAMPLE_HZ_MAX:g}] Hz"
        )
    return iq, hold, rate


def classify_torque_support(
    *,
    a1_reply_accepted: bool,
    a1_timed_out: bool,
    commanded_iq: int,
    baseline_current_raw: int | None,
    hold_current_raw: Sequence[int],
    a1_reply_current_raw: int | None,
    abs_angle_delta_deg: float | None,
    peak_abs_speed_raw: int | None,
) -> dict[str, Any]:
    """Classify empirical 0xA1 support. Does not claim newton-metre torque."""

    currents = [int(v) for v in hold_current_raw]
    if a1_reply_current_raw is not None:
        currents.append(int(a1_reply_current_raw))
    baseline = 0 if baseline_current_raw is None else int(baseline_current_raw)
    deltas = [abs(v - baseline) for v in currents]
    peak_delta = max(deltas) if deltas else 0
    iq_responded = peak_delta >= IQ_RESPONSE_LSB
    peak_signed = 0
    if currents:
        peak_signed = max(currents, key=lambda v: abs(v - baseline))
    sign_consistent = (
        iq_responded and commanded_iq != 0 and (peak_signed - baseline) * commanded_iq > 0
    )
    motion = False
    if abs_angle_delta_deg is not None and abs(float(abs_angle_delta_deg)) >= ANGLE_MOTION_DEG:
        motion = True
    if peak_abs_speed_raw is not None and abs(int(peak_abs_speed_raw)) >= SPEED_MOTION_RAW:
        motion = True

    if iq_responded:
        verdict = "iq_feedback_present"
    elif motion and not iq_responded:
        verdict = "motion_without_iq_feedback"
    elif a1_reply_accepted:
        verdict = "a1_reply_without_effort"
    elif a1_timed_out:
        verdict = "unsupported_or_unresponsive"
    else:
        verdict = "inconclusive"

    if verdict == "iq_feedback_present":
        assessment = (
            "State 2 / 0xA1 current_raw moved after the tiny iqControl command. "
            "A current loop likely exists. This is not a newton-metre calibration "
            "and is not permission to raise current."
        )
    elif verdict == "motion_without_iq_feedback":
        assessment = (
            "Internal motor angle or speed_raw changed but current_raw did not. "
            "Do not treat this as confirmed torque-mode support."
        )
    elif verdict == "a1_reply_without_effort":
        assessment = (
            "An 0xA1-shaped reply arrived, but current_raw and motion did not "
            "change. Firmware may ACK the opcode without a working current loop, "
            "or |iqControl| may be too small. Do not increase current without a "
            "new explicit plan."
        )
    elif verdict == "unsupported_or_unresponsive":
        assessment = (
            "No accepted 0xA1 reply, no current_raw change, no motion. Treat "
            "0xA1 as unimplemented on this MS12025 V3 firmware until a vendor "
            "confirms otherwise. Keep using 0xA8 for position characterization."
        )
    else:
        assessment = "Result is inconclusive; inspect raw.csv."

    return {
        "verdict": verdict,
        "assessment": assessment,
        "a1_reply_accepted": bool(a1_reply_accepted),
        "a1_timed_out": bool(a1_timed_out),
        "iq_responded": iq_responded,
        "sign_consistent_with_command": sign_consistent,
        "motion_observed": motion,
        "peak_abs_current_delta_lsb": peak_delta,
        "claims_newton_metres": False,
        "thresholds": {
            "iq_response_lsb": IQ_RESPONSE_LSB,
            "angle_motion_deg": ANGLE_MOTION_DEG,
            "speed_motion_raw": SPEED_MOTION_RAW,
        },
    }


def print_probe_plan(
    config: BenchConfig,
    *,
    iq_control: int,
    hold_s: float,
    sample_hz: float,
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
        f"  planned 0xA1 iqControl={iq_control}  packed: {payload_hex(command)}"
    )
    print(
        f"  hold: {hold_s:g} s at {sample_hz:g} Hz (0x9C + 0x92), "
        f"then 0x81, post-stop {POST_STOP_S:g} s"
    )
    print(f"  allowed TX opcodes: {', '.join(ALLOWED_TX)}")
    print(
        "  never TX: 0xA8, 0xA0, 0xA2, 0xA4, 0x280, PID/ROM. "
        "0x81 is stop, not hold or braking."
    )
    if config.can.interface != "socketcan":
        print(
            "  note: YAML interface is not socketcan; live hardware must use "
            "configs/default.yaml or configs/extended_can0.yaml "
            "(Opened socketcan can0, never Opened virtual can0).",
            flush=True,
        )


def run_torque_probe(
    config: BenchConfig,
    *,
    iq_control: int,
    hold_s: float,
    sample_hz: float,
    dry_run: bool,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
    utc_fn: Callable[[], str] = utc_now_iso,
    countdown_fn: Callable[..., None] | None = None,
) -> int:
    iq_control, hold_s, sample_hz = validate_torque_probe_args(
        iq_control=iq_control, hold_s=hold_s, sample_hz=sample_hz
    )
    print_probe_plan(
        config,
        iq_control=iq_control,
        hold_s=hold_s,
        sample_hz=sample_hz,
        dry_run=dry_run,
    )

    run = create_run_directory(config, TEST_TORQUE_PROBE)
    write_config_snapshot(run, config)
    config_hash = hashlib.sha256(
        json.dumps(config.raw, sort_keys=True).encode("utf-8")
    ).hexdigest()
    extra = {
        "allowed_tx": list(ALLOWED_TX),
        "iq_control": iq_control,
        "hold_s": hold_s,
        "sample_hz": sample_hz,
        "post_stop_s": POST_STOP_S,
        "torque_probe_max_abs_iq": TORQUE_PROBE_MAX_ABS_IQ,
        "warning": PROBE_WARNING,
        "never_sends": ["0xA8", "0xA0", "0xA2", "0xA4", "0x280"],
        "command_hex": payload_hex(build_torque_closed_loop(iq_control)),
        "config_hash_sha256": config_hash,
        "claims_newton_metres": False,
        "stop_command_meaning": "0x81 is stop, not active hold or braking",
        "measurement_scope": "INTERNAL MOTOR ANGLE ONLY from 0x92; current_raw uncalibrated",
    }
    metadata = collect_metadata(
        config,
        test_name=TEST_TORQUE_PROBE,
        dry_run=dry_run,
        armed=True,
        extra=extra,
    )
    write_json(run.metadata_path, metadata)
    print(f"  run dir: {run.path}", flush=True)

    csv_log = CsvLogger(run.csv_path, CSV_FIELDS)
    summary: dict[str, Any] = {
        "test_name": TEST_TORQUE_PROBE,
        "test_type": TEST_TORQUE_PROBE,
        "ok": False,
        "dry_run": dry_run,
        "run_dir": str(run.path),
        "run_id": run.path.name,
        "failures": [],
        "disclaimer": PROBE_WARNING,
        "allowed_tx": list(ALLOWED_TX),
        "iq_control": iq_control,
        "hold_s": hold_s,
        "sample_hz": sample_hz,
        "claims_newton_metres": False,
        "git_commit": metadata.get("git_commit"),
        "config_hash_sha256": config_hash,
        "started_at_utc": utc_fn(),
        "support": None,
    }

    if dry_run:
        summary["ok"] = True
        summary["note"] = "dry-run: no CAN open, no 0xA1 transmit"
        summary["support"] = {
            "verdict": "not_run",
            "assessment": "Dry-run only. No evidence about 0xA1 on the motor.",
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
                f"About to enable 0x88 and send ONE 0xA1 iqControl={iq_control} "
                f"to 0x{config.motor.command_id:03X}. Rotor must be FREE."
            ),
        )
        with MotorCAN(
            config,
            armed=True,
            dry_run=False,
            allow_torque_closed_loop=True,
        ) as motor:
            code = _run_live(
                motor,
                config=config,
                run=run,
                csv_log=csv_log,
                summary=summary,
                iq_control=iq_control,
                hold_s=hold_s,
                sample_hz=sample_hz,
                sleep_fn=sleep_fn,
                monotonic_fn=monotonic_fn,
                utc_fn=utc_fn,
            )
        support = summary.get("support") or {}
        print(f"  verdict: {support.get('verdict')}", flush=True)
        print(f"  {support.get('assessment', '')}", flush=True)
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
        print(f"Torque probe failed: {exc}", file=sys.stderr)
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
    hold_s: float,
    sample_hz: float,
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

    period = 1.0 / sample_hz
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

    a1_reply: TorqueClosedLoopReply | None = None
    a1_timed_out = False
    a1_reply_accepted = False
    try:
        a1_reply = motor.send_torque_closed_loop(iq_control)
        a1_reply_accepted = True
        row(
            phase="torque_cmd",
            event="a1_reply",
            command="0xA1",
            payload=a1_reply.payload,
            current_raw=a1_reply.current_raw,
            speed_raw=a1_reply.speed_raw,
            temperature_raw=a1_reply.temperature_raw,
        )
    except CommunicationError:
        a1_timed_out = True
        row(
            phase="torque_cmd",
            event="a1_timeout",
            command="0xA1",
            payload=build_torque_closed_loop(iq_control),
            note="no accepted 0xA1 reply (host echo discarded; wait used can.timeout_s)",
        )

    hold_currents: list[int] = []
    hold_speeds: list[int] = []
    hold_angles: list[float] = []
    hold_end = monotonic_fn() + hold_s
    while monotonic_fn() < hold_end:
        s2 = motor.read_state2()
        hold_currents.append(s2.current_raw)
        hold_speeds.append(s2.speed_raw)
        row(
            phase="hold",
            event="state2",
            command="0x9C",
            payload=s2.payload,
            current_raw=s2.current_raw,
            speed_raw=s2.speed_raw,
            temperature_raw=s2.temperature_raw,
        )
        ang = motor.read_multi_turn()
        hold_angles.append(ang.angle_deg)
        row(
            phase="hold",
            event="angle",
            command="0x92",
            payload=ang.payload,
            angle_deg=ang.angle_deg,
        )
        sleep_fn(period)

    motor.stop()
    row(phase="stop", event="tx", command="0x81", payload=build_stop())
    sleep_fn(POST_STOP_S)
    post_s2 = motor.read_state2()
    row(
        phase="post_stop",
        event="state2",
        command="0x9C",
        payload=post_s2.payload,
        current_raw=post_s2.current_raw,
        speed_raw=post_s2.speed_raw,
        temperature_raw=post_s2.temperature_raw,
    )
    post_ang = motor.read_multi_turn()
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

    abs_angle_delta = None
    if hold_angles:
        abs_angle_delta = max(abs(a - baseline_angle.angle_deg) for a in hold_angles)
        abs_angle_delta = max(abs_angle_delta, abs(post_ang.angle_deg - baseline_angle.angle_deg))
    peak_speed = max([abs(v) for v in hold_speeds] + [abs(post_s2.speed_raw)], default=0)

    support = classify_torque_support(
        a1_reply_accepted=a1_reply_accepted,
        a1_timed_out=a1_timed_out,
        commanded_iq=iq_control,
        baseline_current_raw=baseline_s2.current_raw,
        hold_current_raw=hold_currents + [post_s2.current_raw],
        a1_reply_current_raw=None if a1_reply is None else a1_reply.current_raw,
        abs_angle_delta_deg=abs_angle_delta,
        peak_abs_speed_raw=peak_speed,
    )
    summary["ok"] = True
    summary["support"] = support
    summary["baseline"] = {
        "voltage_v": state1.voltage_v,
        "error_byte": state1.error_byte,
        "current_raw": baseline_s2.current_raw,
        "speed_raw": baseline_s2.speed_raw,
        "angle_deg": baseline_angle.angle_deg,
        "angle_source": "internal motor angle from 0x92",
    }
    summary["a1_reply"] = None
    if a1_reply is not None:
        summary["a1_reply"] = {
            "current_raw": a1_reply.current_raw,
            "speed_raw": a1_reply.speed_raw,
            "temperature_raw": a1_reply.temperature_raw,
            "payload_hex": payload_hex(a1_reply.payload),
        }
    summary["hold"] = {
        "current_raw": hold_currents,
        "speed_raw": hold_speeds,
        "angle_deg": hold_angles,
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
