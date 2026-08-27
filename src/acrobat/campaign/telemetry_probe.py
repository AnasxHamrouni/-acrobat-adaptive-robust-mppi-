"""Stationary 0x92-only telemetry probe (no motion, no stop TX)."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
import time
from typing import Any, Callable

from acrobat.campaign.schema import (
    EVENT_ABORT,
    EVENT_HOST_ECHO,
    EVENT_INVALID_CANDIDATE,
    EVENT_RECOVERY_AFTER_LOSS,
    EVENT_SAMPLE,
    EVENT_SAMPLE_ATTEMPT,
    EVENT_SAMPLE_LOSS,
    EVENT_SAMPLE_VALID,
    EVENT_TELEMETRY_LOSS_ABORT,
    PHASE_ABORT,
    RAW_CSV_FIELDS,
    RAW_SCHEMA_VERSION,
    TEST_TELEMETRY_PROBE,
    stamp_raw_event,
)
from acrobat.campaign.telemetry_loss import CONSECUTIVE_LOSS_ABORT, partition_observed_rejects
from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import REPLY_HOST_QUERY, build_read_multi_turn, payload_hex
from acrobat.runlog import (
    CsvLogger,
    collect_metadata,
    create_run_directory,
    utc_now_iso,
    write_config_snapshot,
    write_json,
)

PHASE_PROBE = "probe"
ALLOWED_TX = ("0x92",)
PROBE_WARNING = (
    "TELEMETRY PROBE — 0x92 queries only. This tool does not command motion "
    "and does not send stop 0x81, enable 0x88, or any other opcode. "
    "INTERNAL MOTOR ANGLE ONLY from 0x92. Not output-shaft/joint angle."
)
DURATION_MIN_S = 5.0
DURATION_MAX_S = 120.0
SAMPLE_HZ_MIN = 5.0
SAMPLE_HZ_MAX = 20.0
DEFAULT_SAMPLE_HZ = 10.0


def validate_probe_timing(*, duration_s: float, sample_hz: float) -> tuple[float, float]:
    duration = float(duration_s)
    rate = float(sample_hz)
    if not math.isfinite(duration) or not (DURATION_MIN_S <= duration <= DURATION_MAX_S):
        raise SafetyError(
            f"--duration-s must be a finite value in [{DURATION_MIN_S:g}, {DURATION_MAX_S:g}] s"
        )
    if not math.isfinite(rate) or not (SAMPLE_HZ_MIN <= rate <= SAMPLE_HZ_MAX):
        raise SafetyError(
            f"--sample-hz must be a finite value in [{SAMPLE_HZ_MIN:g}, {SAMPLE_HZ_MAX:g}] Hz"
        )
    return duration, rate


def print_probe_plan(
    config: BenchConfig,
    *,
    duration_s: float,
    sample_hz: float,
    dry_run: bool,
) -> None:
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
    print(f"  planned 0x92 rate: {sample_hz:g} Hz  duration: {duration_s:g} s")
    print(f"  consecutive-loss abort threshold: {CONSECUTIVE_LOSS_ABORT}")
    print(f"  allowed TX opcodes: {', '.join(ALLOWED_TX)} (never 0xA8/0x81/0x88/0xA0/0xA1/0xA2/0xA4)")
    print("  abort does not send 0x81: this tool never commands motion.")


def run_telemetry_probe(
    config: BenchConfig,
    *,
    duration_s: float,
    sample_hz: float,
    dry_run: bool,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
    utc_fn: Callable[[], str] = utc_now_iso,
) -> int:
    duration_s, sample_hz = validate_probe_timing(duration_s=duration_s, sample_hz=sample_hz)
    print_probe_plan(config, duration_s=duration_s, sample_hz=sample_hz, dry_run=dry_run)

    run = create_run_directory(config, TEST_TELEMETRY_PROBE)
    write_config_snapshot(run, config)
    config_hash = hashlib.sha256(
        json.dumps(config.raw, sort_keys=True).encode("utf-8")
    ).hexdigest()
    extra = {
        "allowed_tx": list(ALLOWED_TX),
        "duration_s": duration_s,
        "sample_hz": sample_hz,
        "consecutive_loss_abort_threshold": CONSECUTIVE_LOSS_ABORT,
        "warning": PROBE_WARNING,
        "never_sends_stop": True,
        "raw_schema_version": RAW_SCHEMA_VERSION,
        "config_hash_sha256": config_hash,
    }
    metadata = collect_metadata(
        config,
        test_name=TEST_TELEMETRY_PROBE,
        dry_run=dry_run,
        armed=False,
        extra=extra,
    )
    write_json(run.metadata_path, metadata)
    print(f"  run dir: {run.path}", flush=True)

    summary: dict[str, Any] = {
        "test_name": TEST_TELEMETRY_PROBE,
        "test_type": TEST_TELEMETRY_PROBE,
        "ok": False,
        "dry_run": dry_run,
        "run_dir": str(run.path),
        "run_id": run.path.name,
        "failures": [],
        "abort_reason": None,
        "disclaimer": PROBE_WARNING,
        "allowed_tx": list(ALLOWED_TX),
        "duration_s": duration_s,
        "sample_hz": sample_hz,
        "consecutive_loss_abort_threshold": CONSECUTIVE_LOSS_ABORT,
        "raw_schema_version": RAW_SCHEMA_VERSION,
        "schema_version": RAW_SCHEMA_VERSION,
        "git_commit": metadata.get("git_commit"),
        "config_hash_sha256": config_hash,
        "started_at_utc": utc_now_iso(),
        "motor_failure_inferred": False,
        "stop_issued_count": 0,
        "final_cleanup_stop_attempted": False,
        "can_interface_startup": None,
        "can_interface": None,
        "can_interface_abort": None,
        "state_voltage_v": {
            "available": False,
            "reason": "0x9A is not transmitted; TX allow-list is 0x92 only",
            "min": None,
            "mean": None,
            "max": None,
        },
        "internal_motor_angle_deg": {
            "label": "internal motor angle from 0x92; not output-shaft/joint angle",
            "available": False,
        },
        "telemetry_reliability": None,
    }

    if dry_run:
        summary["ok"] = True
        summary["note"] = "dry-run: no CAN open, no 0x92 transmit"
        summary["telemetry_reliability"] = _reliability(_empty_state())
        summary["finished_at_utc"] = utc_now_iso()
        CsvLogger(run.csv_path, RAW_CSV_FIELDS).close()
        write_json(run.summary_path, summary)
        print("  dry-run complete (no CAN)", flush=True)
        return 0

    csv_log = CsvLogger(run.csv_path, RAW_CSV_FIELDS)
    motor: MotorCAN | None = None
    state = _empty_state()
    abort_reason: str | None = None
    run_id = run.path.name
    interval = 1.0 / sample_hz
    timeout_s = float(config.can.timeout_s)

    def row(**fields: Any) -> None:
        payload = stamp_raw_event(
            fields,
            run_id=run_id,
            test_type=TEST_TELEMETRY_PROBE,
            monotonic_s=monotonic_fn(),
            timestamp_utc=utc_fn(),
            stop_issued=False,
        )
        csv_log.write(payload)

    try:
        motor = MotorCAN(config, armed=False, dry_run=False)
        motor._stop_on_exit = False
        motor.connect()
        motor._stop_on_exit = False
        try:
            summary["can_interface_startup"] = motor.interface_diagnostics()
        except Exception:
            summary["can_interface_startup"] = {"note": "interface diagnostics unavailable"}
        deadline = monotonic_fn() + duration_s
        while monotonic_fn() < deadline:
            t_loop = monotonic_fn()
            abort_reason = _sample_once(
                motor,
                state=state,
                row=row,
                monotonic_fn=monotonic_fn,
                utc_fn=utc_fn,
                timeout_s=timeout_s,
            )
            if abort_reason:
                break
            remaining = interval - (monotonic_fn() - t_loop)
            if remaining > 0:
                sleep_fn(min(remaining, max(0.0, deadline - monotonic_fn())))
    except KeyboardInterrupt:
        abort_reason = abort_reason or "interrupted"
    except (AcrobatError, OSError, TimeoutError) as exc:
        abort_reason = abort_reason or str(exc)
    except Exception as exc:  # noqa: BLE001
        abort_reason = abort_reason or f"unexpected: {exc}"
    finally:
        if motor is not None:
            try:
                summary["can_interface"] = motor.interface_diagnostics()
            except Exception:
                summary["can_interface"] = {"note": "interface diagnostics unavailable"}
            if abort_reason:
                summary["can_interface_abort"] = summary.get("can_interface")
            try:
                motor._stop_on_exit = False
                motor.disconnect()
            except Exception:
                pass
        if abort_reason:
            try:
                row(
                    phase=PHASE_ABORT,
                    event_type=EVENT_ABORT,
                    quality_flag=abort_reason,
                    stop_issued=False,
                )
            except Exception:
                pass
        csv_log.close()

    if abort_reason:
        summary["failures"] = [abort_reason]
        summary["motor_failure_inferred"] = False
        if "timed out" in abort_reason.lower() or "missed valid 0x92" in abort_reason.lower():
            summary["timeout_interpretation"] = (
                "A 0x92 communication timeout is not evidence of motor failure. "
                "No 0x81 was sent because this tool never commands motion."
            )

    angles = [float(v) for v in state["angles_deg"]]
    if angles:
        summary["internal_motor_angle_deg"] = {
            "label": "internal motor angle from 0x92; not output-shaft/joint angle",
            "available": True,
            "min": min(angles),
            "max": max(angles),
            "n": len(angles),
        }
    summary["telemetry_reliability"] = _reliability(state)
    summary["abort_reason"] = abort_reason
    summary["ok"] = abort_reason is None
    summary["finished_at_utc"] = utc_now_iso()
    write_json(run.summary_path, summary)
    print(f"  attempts: {state['total_attempts']}  valid: {state['valid_first_attempt_samples']}")
    if abort_reason:
        print(f"  abort: {abort_reason}", flush=True)
        return 1
    print(f"  csv: {run.csv_path}")
    print(f"  json: {run.summary_path}")
    return 0


def _empty_state() -> dict[str, Any]:
    return {
        "total_attempts": 0,
        "valid_first_attempt_samples": 0,
        "missed_valid_replies": 0,
        "invalid_candidates": 0,
        "invalid_by_reason": {},
        "host_echo_count": 0,
        "recovery_after_loss_events": 0,
        "consecutive_loss": 0,
        "max_consecutive_loss": 0,
        "loss_burst_histogram": {},
        "loss_by_phase": {PHASE_PROBE: 0},
        "valid_latencies_s": [],
        "angles_deg": [],
    }


def _note_burst(state: dict[str, Any], streak: int) -> None:
    if streak <= 0:
        return
    hist = state["loss_burst_histogram"]
    key = str(int(streak))
    hist[key] = int(hist.get(key) or 0) + 1


def _p95(ordered: list[float]) -> float | None:
    if not ordered:
        return None
    idx = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
    return float(ordered[idx])


def _reliability(state: dict[str, Any]) -> dict[str, Any]:
    attempts = int(state.get("total_attempts") or 0)
    missed = int(state.get("missed_valid_replies") or 0)
    valid = int(state.get("valid_first_attempt_samples") or 0)
    latencies = [float(v) for v in (state.get("valid_latencies_s") or [])]
    ordered = sorted(latencies)
    loss_rate = (missed / attempts) if attempts else 0.0
    return {
        "label": "internal motor-angle / CAN 0x92 telemetry reliability only",
        "not_a_production_control_policy": True,
        "consecutive_loss_abort_threshold": CONSECUTIVE_LOSS_ABORT,
        "total_sample_attempts": attempts,
        "valid_first_attempt_samples": valid,
        "missed_valid_replies": missed,
        "loss_rate": loss_rate,
        "recovery_after_loss_events": int(state.get("recovery_after_loss_events") or 0),
        "current_consecutive_loss_streak": int(state.get("consecutive_loss") or 0),
        "maximum_consecutive_loss_streak": int(state.get("max_consecutive_loss") or 0),
        "loss_burst_histogram": dict(state.get("loss_burst_histogram") or {}),
        "loss_count_by_phase": dict(state.get("loss_by_phase") or {}),
        "invalid_candidates": int(state.get("invalid_candidates") or 0),
        "invalid_candidates_by_reason": dict(state.get("invalid_by_reason") or {}),
        "host_echo_count": int(state.get("host_echo_count") or 0),
        "valid_reply_latency_s": {
            "n": len(ordered),
            "min": None if not ordered else ordered[0],
            "mean": None if not ordered else statistics.fmean(ordered),
            "median": None if not ordered else statistics.median(ordered),
            "p95": _p95(ordered),
            "max": None if not ordered else ordered[-1],
        },
    }


def _sample_once(
    motor: MotorCAN,
    *,
    state: dict[str, Any],
    row: Callable[..., None],
    monotonic_fn: Callable[[], float],
    utc_fn: Callable[[], str],
    timeout_s: float,
) -> str | None:
    t_req = monotonic_fn()
    utc_req = utc_fn()
    state["total_attempts"] = int(state["total_attempts"]) + 1
    row(
        phase=PHASE_PROBE,
        event_type=EVENT_SAMPLE_ATTEMPT,
        quality_flag="sample_attempt",
        timestamp_monotonic_s=t_req,
        timestamp_utc=utc_req,
        consecutive_loss_count=int(state["consecutive_loss"]),
        max_consecutive_loss=int(state["max_consecutive_loss"]),
        total_loss_count=int(state["missed_valid_replies"]),
        timeout_duration_s=timeout_s,
        command_hex=payload_hex(build_read_multi_turn()),
        command_issued=True,
        stop_issued=False,
    )
    attempt = motor.observe_multi_turn()
    host_echoes, candidates = partition_observed_rejects(attempt)
    state["host_echo_count"] = int(state["host_echo_count"]) + len(host_echoes)
    for item in host_echoes:
        reason = str(getattr(item, "reason", REPLY_HOST_QUERY))
        payload = bytes(getattr(item, "payload", b""))
        can_id = int(getattr(item, "can_id", 0))
        row(
            phase=PHASE_PROBE,
            event_type=EVENT_HOST_ECHO,
            quality_flag=reason,
            rejection_reason=reason,
            response_id=f"0x{can_id:03X}",
            response_hex=payload_hex(payload) if payload else "",
            timestamp_monotonic_s=monotonic_fn(),
            timestamp_utc=utc_fn(),
            consecutive_loss_count=int(state["consecutive_loss"]),
            max_consecutive_loss=int(state["max_consecutive_loss"]),
            total_loss_count=int(state["missed_valid_replies"]),
            candidate_count=len(candidates),
            host_echo_count=len(host_echoes),
            timeout_duration_s=timeout_s,
            stop_issued=False,
        )
    for item in candidates:
        state["invalid_candidates"] = int(state["invalid_candidates"]) + 1
        reason = str(getattr(item, "reason", "rejected_other"))
        by_reason = state["invalid_by_reason"]
        by_reason[reason] = int(by_reason.get(reason) or 0) + 1
        payload = bytes(getattr(item, "payload", b""))
        can_id = int(getattr(item, "can_id", 0))
        row(
            phase=PHASE_PROBE,
            event_type=EVENT_INVALID_CANDIDATE,
            quality_flag=reason,
            rejection_reason=reason,
            response_id=f"0x{can_id:03X}",
            response_hex=payload_hex(payload) if payload else "",
            timestamp_monotonic_s=monotonic_fn(),
            timestamp_utc=utc_fn(),
            consecutive_loss_count=int(state["consecutive_loss"]),
            max_consecutive_loss=int(state["max_consecutive_loss"]),
            total_loss_count=int(state["missed_valid_replies"]),
            candidate_count=len(candidates),
            host_echo_count=len(host_echoes),
            timeout_duration_s=timeout_s,
            stop_issued=False,
        )

    if getattr(attempt, "error_frame", False):
        row(
            phase=PHASE_ABORT,
            event_type=EVENT_TELEMETRY_LOSS_ABORT,
            quality_flag="error_frame",
            stop_issued=False,
        )
        return "CAN error frame during 0x92 receive"

    if getattr(attempt, "valid", False) and attempt.reading is not None:
        reading = attempt.reading
        recovered = int(state["consecutive_loss"]) > 0
        if recovered:
            _note_burst(state, int(state["consecutive_loss"]))
            state["recovery_after_loss_events"] = int(state["recovery_after_loss_events"]) + 1
            state["consecutive_loss"] = 0
            row(
                phase=PHASE_PROBE,
                event_type=EVENT_RECOVERY_AFTER_LOSS,
                quality_flag="recovery_after_loss",
                angle_deg=reading.angle_deg,
                response_hex=payload_hex(reading.payload),
                response_id=f"0x{motor.response_id:03X}",
                timestamp_monotonic_s=monotonic_fn(),
                timestamp_utc=utc_fn(),
                consecutive_loss_count=0,
                max_consecutive_loss=int(state["max_consecutive_loss"]),
                total_loss_count=int(state["missed_valid_replies"]),
                candidate_count=len(candidates),
                host_echo_count=len(host_echoes),
                reply_latency_s=attempt.latency_s if attempt.latency_s is not None else "",
                stop_issued=False,
            )
        state["valid_first_attempt_samples"] = int(state["valid_first_attempt_samples"]) + 1
        if attempt.latency_s is not None:
            state["valid_latencies_s"].append(float(attempt.latency_s))
        state["angles_deg"].append(float(reading.angle_deg))
        t_now = monotonic_fn()
        utc_now = utc_fn()
        row(
            phase=PHASE_PROBE,
            event_type=EVENT_SAMPLE_VALID,
            quality_flag="sample_valid",
            angle_deg=reading.angle_deg,
            response_id=f"0x{motor.response_id:03X}",
            response_hex=payload_hex(reading.payload),
            timestamp_monotonic_s=t_now,
            timestamp_utc=utc_now,
            consecutive_loss_count=0,
            max_consecutive_loss=int(state["max_consecutive_loss"]),
            total_loss_count=int(state["missed_valid_replies"]),
            candidate_count=len(candidates),
            host_echo_count=len(host_echoes),
            reply_latency_s=attempt.latency_s if attempt.latency_s is not None else "",
            timeout_duration_s=timeout_s,
            stop_issued=False,
        )
        row(
            phase=PHASE_PROBE,
            event_type=EVENT_SAMPLE,
            quality_flag="ok",
            angle_deg=reading.angle_deg,
            response_id=f"0x{motor.response_id:03X}",
            response_hex=payload_hex(reading.payload),
            timestamp_monotonic_s=t_now,
            timestamp_utc=utc_now,
            stop_issued=False,
        )
        return None

    state["missed_valid_replies"] = int(state["missed_valid_replies"]) + 1
    state["consecutive_loss"] = int(state["consecutive_loss"]) + 1
    if state["consecutive_loss"] > state["max_consecutive_loss"]:
        state["max_consecutive_loss"] = int(state["consecutive_loss"])
    state["loss_by_phase"][PHASE_PROBE] = int(state["loss_by_phase"].get(PHASE_PROBE) or 0) + 1
    row(
        phase=PHASE_PROBE,
        event_type=EVENT_SAMPLE_LOSS,
        quality_flag="sample_loss",
        timestamp_monotonic_s=t_req,
        timestamp_utc=utc_req,
        timeout_duration_s=float(getattr(attempt, "timeout_s", timeout_s) or timeout_s),
        consecutive_loss_count=int(state["consecutive_loss"]),
        max_consecutive_loss=int(state["max_consecutive_loss"]),
        total_loss_count=int(state["missed_valid_replies"]),
        candidate_count=len(candidates),
        host_echo_count=len(host_echoes),
        command_hex=payload_hex(build_read_multi_turn()),
        stop_issued=False,
    )
    if int(state["consecutive_loss"]) >= CONSECUTIVE_LOSS_ABORT:
        _note_burst(state, int(state["consecutive_loss"]))
        row(
            phase=PHASE_ABORT,
            event_type=EVENT_TELEMETRY_LOSS_ABORT,
            quality_flag="telemetry_loss_abort",
            consecutive_loss_count=int(state["consecutive_loss"]),
            max_consecutive_loss=int(state["max_consecutive_loss"]),
            total_loss_count=int(state["missed_valid_replies"]),
            timeout_duration_s=timeout_s,
            stop_issued=False,
        )
        return f"{CONSECUTIVE_LOSS_ABORT} consecutive missed valid 0x92 replies"
    return None
