"""Opt-in bench-only 0x92 telemetry-loss accounting (no MotorCAN retries)."""

from __future__ import annotations

from typing import Any, Callable, Mapping

from acrobat.exceptions import CommunicationError
from acrobat.campaign.schema import (
    EVENT_HOST_ECHO,
    EVENT_INVALID_CANDIDATE,
    EVENT_RECOVERY_AFTER_LOSS,
    EVENT_SAMPLE,
    EVENT_SAMPLE_ATTEMPT,
    EVENT_SAMPLE_LOSS,
    EVENT_SAMPLE_VALID,
    EVENT_TELEMETRY_LOSS_ABORT,
    PHASE_ABORT,
)
from acrobat.protocol import REPLY_HOST_QUERY, build_read_multi_turn, payload_hex

TELEMETRY_LOSS_WARNING = (
    "BENCH-ONLY TELEMETRY-LOSS CHARACTERIZATION. Internal motor angle only. "
    "This mode intentionally continues through isolated missing telemetry replies. "
    "0x81 is stop, not active hold or braking."
)
PERFORMANCE_EXCLUSION_STATEMENT = (
    "Trials with degraded telemetry are excluded from standard motor-performance metrics."
)
CONSECUTIVE_LOSS_ABORT = 5
TELEMETRY_LOSS_AMPLITUDE_DEG = 10.0
TELEMETRY_LOSS_SPEED_DPS = 2.0
TELEMETRY_LOSS_REPETITIONS = 3
TELEMETRY_LOSS_SAMPLE_HZ = 20.0
TELEMETRY_LOSS_SETTLE_S = 2.0
TELEMETRY_LOSS_POST_STOP_S = 10.0

_PHASE_KEYS = ("preflight", "motion", "settle", "post_stop")


def empty_telemetry_state() -> dict[str, Any]:
    return {
        "total_attempts": 0,
        "valid_first_attempt_samples": 0,
        "missed_valid_replies": 0,
        "invalid_candidates": 0,
        "host_echo_count": 0,
        "recovery_after_loss_events": 0,
        "consecutive_loss": 0,
        "max_consecutive_loss": 0,
        "loss_burst_histogram": {},
        "loss_by_trial": {},
        "loss_by_phase": {key: 0 for key in _PHASE_KEYS},
        "valid_latencies_s": [],
        "trials_degraded": [],
    }


def telemetry_summary(state: Mapping[str, Any]) -> dict[str, Any]:
    attempts = int(state.get("total_attempts") or 0)
    missed = int(state.get("missed_valid_replies") or 0)
    valid = int(state.get("valid_first_attempt_samples") or 0)
    latencies = [float(v) for v in (state.get("valid_latencies_s") or [])]
    loss_rate = (missed / attempts) if attempts else 0.0
    return {
        "label": "internal motor-angle / CAN 0x92 telemetry reliability only",
        "disclaimer": TELEMETRY_LOSS_WARNING,
        "performance_exclusion": PERFORMANCE_EXCLUSION_STATEMENT,
        "not_a_production_control_policy": True,
        "consecutive_loss_abort_threshold": CONSECUTIVE_LOSS_ABORT,
        "total_sample_attempts": attempts,
        "valid_first_attempt_samples": valid,
        "missed_valid_replies": missed,
        "loss_rate": loss_rate,
        "invalid_candidates": int(state.get("invalid_candidates") or 0),
        "host_echo_count": int(state.get("host_echo_count") or 0),
        "recovery_after_loss_events": int(state.get("recovery_after_loss_events") or 0),
        "current_consecutive_loss_streak": int(state.get("consecutive_loss") or 0),
        "maximum_consecutive_loss_streak": int(state.get("max_consecutive_loss") or 0),
        "loss_burst_histogram": dict(state.get("loss_burst_histogram") or {}),
        "loss_count_by_trial": dict(state.get("loss_by_trial") or {}),
        "loss_count_by_phase": dict(state.get("loss_by_phase") or {}),
        "trials_with_degraded_telemetry": list(state.get("trials_degraded") or []),
        "n_trials_with_degraded_telemetry": len(state.get("trials_degraded") or []),
        "valid_reply_latency_s": _latency_distribution(latencies),
    }


def partition_observed_rejects(attempt: Any) -> tuple[list[Any], list[Any]]:
    """Split host-query echoes from invalid motor reply candidates."""

    echoes: list[Any] = list(getattr(attempt, "host_echoes", ()) or ())
    motor: list[Any] = []
    for item in getattr(attempt, "candidates", ()) or ():
        if str(getattr(item, "reason", "")) == REPLY_HOST_QUERY:
            echoes.append(item)
        else:
            motor.append(item)
    return echoes, motor


def _latency_distribution(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"n": 0, "min_s": None, "max_s": None, "mean_s": None}
    return {
        "n": len(values),
        "min_s": min(values),
        "max_s": max(values),
        "mean_s": sum(values) / len(values),
    }


def _note_burst(state: dict[str, Any], streak: int) -> None:
    if streak <= 0:
        return
    hist = state["loss_burst_histogram"]
    key = str(int(streak))
    hist[key] = int(hist.get(key) or 0) + 1


def _phase_key(phase: str) -> str:
    if phase in state_phase_keys():
        return phase
    if phase == "reversal_settle":
        return "settle"
    return phase


def state_phase_keys() -> tuple[str, ...]:
    return _PHASE_KEYS


def sample_telemetry_loss(
    motor: Any,
    *,
    phase: str,
    plan: Any,
    session: dict[str, Any],
    record: dict[str, Any],
    row: Callable[..., None],
    monotonic_fn: Callable[[], float],
    utc_fn: Callable[[], str],
    timeout_s: float,
    t_cmd: float | None,
    t_stop: float | None,
) -> float | None:
    """One scheduled 0x92 sample. Isolated losses continue; 5 consecutive abort."""

    tel = session.setdefault("telemetry", empty_telemetry_state())
    t_req = monotonic_fn()
    utc_req = utc_fn()
    tel["total_attempts"] = int(tel["total_attempts"]) + 1
    streak = int(tel["consecutive_loss"])
    max_streak = int(tel["max_consecutive_loss"])
    total_loss = int(tel["missed_valid_replies"])
    row(
        phase=phase,
        event_type=EVENT_SAMPLE_ATTEMPT,
        trial_id=plan.trial_id,
        cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
        requested_delta_deg=plan.requested_delta_deg,
        command_speed_dps=plan.command_speed_dps,
        quality_flag="sample_attempt",
        timestamp_monotonic_s=t_req,
        timestamp_utc=utc_req,
        t_command_monotonic_s=t_cmd if t_cmd is not None else "",
        t_stop_monotonic_s=t_stop if t_stop is not None else "",
        consecutive_loss_count=streak,
        max_consecutive_loss=max_streak,
        total_loss_count=total_loss,
        timeout_duration_s=timeout_s,
        command_hex=payload_hex(build_read_multi_turn()),
    )
    attempt = motor.observe_multi_turn()
    host_echoes, candidates = partition_observed_rejects(attempt)
    tel["host_echo_count"] = int(tel["host_echo_count"]) + len(host_echoes)
    for item in host_echoes:
        payload = bytes(getattr(item, "payload", b""))
        can_id = int(getattr(item, "can_id", 0))
        reason = str(getattr(item, "reason", REPLY_HOST_QUERY))
        row(
            phase=phase,
            event_type=EVENT_HOST_ECHO,
            trial_id=plan.trial_id,
            quality_flag=reason,
            rejection_reason=reason,
            response_id=f"0x{can_id:03X}",
            response_hex=payload_hex(payload) if payload else "",
            timestamp_monotonic_s=monotonic_fn(),
            timestamp_utc=utc_fn(),
            consecutive_loss_count=int(tel["consecutive_loss"]),
            max_consecutive_loss=int(tel["max_consecutive_loss"]),
            total_loss_count=int(tel["missed_valid_replies"]),
            candidate_count=len(candidates),
            host_echo_count=len(host_echoes),
            timeout_duration_s=timeout_s,
        )
    for item in candidates:
        tel["invalid_candidates"] = int(tel["invalid_candidates"]) + 1
        payload = bytes(getattr(item, "payload", b""))
        can_id = int(getattr(item, "can_id", 0))
        reason = str(getattr(item, "reason", "rejected_other"))
        row(
            phase=phase,
            event_type=EVENT_INVALID_CANDIDATE,
            trial_id=plan.trial_id,
            quality_flag=reason,
            rejection_reason=reason,
            response_id=f"0x{can_id:03X}",
            response_hex=payload_hex(payload) if payload else "",
            timestamp_monotonic_s=monotonic_fn(),
            timestamp_utc=utc_fn(),
            consecutive_loss_count=int(tel["consecutive_loss"]),
            max_consecutive_loss=int(tel["max_consecutive_loss"]),
            total_loss_count=int(tel["missed_valid_replies"]),
            candidate_count=len(candidates),
            host_echo_count=len(host_echoes),
            timeout_duration_s=timeout_s,
        )

    if getattr(attempt, "error_frame", False):
        session["abort_phase"] = phase
        session["abort_event"] = EVENT_INVALID_CANDIDATE
        record["abort_reason"] = "CAN error frame during 0x92 receive"
        record["abort_phase"] = phase
        raise CommunicationError("CAN error frame during 0x92 receive")

    if getattr(attempt, "valid", False) and attempt.reading is not None:
        reading = attempt.reading
        recovered = int(tel["consecutive_loss"]) > 0
        if recovered:
            _note_burst(tel, int(tel["consecutive_loss"]))
            tel["recovery_after_loss_events"] = int(tel["recovery_after_loss_events"]) + 1
            tel["consecutive_loss"] = 0
            row(
                phase=phase,
                event_type=EVENT_RECOVERY_AFTER_LOSS,
                trial_id=plan.trial_id,
                cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
                quality_flag="recovery_after_loss",
                angle_deg=reading.angle_deg,
                response_hex=payload_hex(reading.payload),
                response_id=f"0x{motor.response_id:03X}",
                timestamp_monotonic_s=monotonic_fn(),
                timestamp_utc=utc_fn(),
                consecutive_loss_count=0,
                max_consecutive_loss=int(tel["max_consecutive_loss"]),
                total_loss_count=int(tel["missed_valid_replies"]),
                candidate_count=len(candidates),
                host_echo_count=len(host_echoes),
                reply_latency_s=attempt.latency_s if attempt.latency_s is not None else "",
            )
            _print_progress(
                trial_id=plan.trial_id,
                phase=phase,
                streak=0,
                max_streak=int(tel["max_consecutive_loss"]),
                total=int(tel["missed_valid_replies"]),
                recovery=True,
            )
        tel["valid_first_attempt_samples"] = int(tel["valid_first_attempt_samples"]) + 1
        if attempt.latency_s is not None:
            tel["valid_latencies_s"].append(float(attempt.latency_s))
        t_now = monotonic_fn()
        utc_now = utc_fn()
        row(
            phase=phase,
            event_type=EVENT_SAMPLE_VALID,
            trial_id=plan.trial_id,
            cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
            requested_delta_deg=plan.requested_delta_deg,
            command_speed_dps=plan.command_speed_dps,
            angle_deg=reading.angle_deg,
            response_id=f"0x{motor.response_id:03X}",
            response_hex=payload_hex(reading.payload),
            quality_flag="sample_valid",
            timestamp_monotonic_s=t_now,
            timestamp_utc=utc_now,
            t_command_monotonic_s=t_cmd if t_cmd is not None else "",
            t_stop_monotonic_s=t_stop if t_stop is not None else "",
            consecutive_loss_count=0,
            max_consecutive_loss=int(tel["max_consecutive_loss"]),
            total_loss_count=int(tel["missed_valid_replies"]),
            candidate_count=len(candidates),
            host_echo_count=len(host_echoes),
            reply_latency_s=attempt.latency_s if attempt.latency_s is not None else "",
            timeout_duration_s=timeout_s,
        )
        row(
            phase=phase,
            event_type=EVENT_SAMPLE,
            trial_id=plan.trial_id,
            cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
            requested_delta_deg=plan.requested_delta_deg,
            command_speed_dps=plan.command_speed_dps,
            angle_deg=reading.angle_deg,
            response_id=f"0x{motor.response_id:03X}",
            response_hex=payload_hex(reading.payload),
            quality_flag="ok",
            timestamp_monotonic_s=t_now,
            timestamp_utc=utc_now,
            t_command_monotonic_s=t_cmd if t_cmd is not None else "",
            t_stop_monotonic_s=t_stop if t_stop is not None else "",
        )
        return float(reading.angle_deg)

    # Timeout without a valid accepted reply: one loss, no immediate retry TX.
    tel["missed_valid_replies"] = int(tel["missed_valid_replies"]) + 1
    tel["consecutive_loss"] = int(tel["consecutive_loss"]) + 1
    if tel["consecutive_loss"] > tel["max_consecutive_loss"]:
        tel["max_consecutive_loss"] = int(tel["consecutive_loss"])
    trial_key = str(plan.trial_id)
    by_trial = tel["loss_by_trial"]
    by_trial[trial_key] = int(by_trial.get(trial_key) or 0) + 1
    bucket = _phase_key(phase)
    by_phase = tel["loss_by_phase"]
    by_phase[bucket] = int(by_phase.get(bucket) or 0) + 1
    record["degraded_telemetry"] = True
    if plan.trial_id not in tel["trials_degraded"]:
        tel["trials_degraded"].append(plan.trial_id)
    session["timeout_duration_s"] = float(timeout_s)
    rejected_hex = ";".join(
        payload_hex(bytes(getattr(item, "payload", b""))) for item in candidates
    )
    rejected_reasons = ";".join(str(getattr(item, "reason", "")) for item in candidates)
    row(
        phase=phase,
        event_type=EVENT_SAMPLE_LOSS,
        trial_id=plan.trial_id,
        cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
        requested_delta_deg=plan.requested_delta_deg,
        command_speed_dps=plan.command_speed_dps,
        quality_flag="sample_loss",
        timestamp_monotonic_s=t_req,
        timestamp_utc=utc_req,
        t_command_monotonic_s=t_cmd if t_cmd is not None else "",
        t_stop_monotonic_s=t_stop if t_stop is not None else "",
        timeout_duration_s=float(getattr(attempt, "timeout_s", timeout_s) or timeout_s),
        candidate_count=len(candidates),
        host_echo_count=len(host_echoes),
        response_hex=rejected_hex,
        rejection_reason=rejected_reasons,
        consecutive_loss_count=int(tel["consecutive_loss"]),
        max_consecutive_loss=int(tel["max_consecutive_loss"]),
        total_loss_count=int(tel["missed_valid_replies"]),
        command_hex=payload_hex(build_read_multi_turn()),
    )
    _print_progress(
        trial_id=plan.trial_id,
        phase=phase,
        streak=int(tel["consecutive_loss"]),
        max_streak=int(tel["max_consecutive_loss"]),
        total=int(tel["missed_valid_replies"]),
        recovery=False,
    )
    if int(tel["consecutive_loss"]) >= CONSECUTIVE_LOSS_ABORT:
        _note_burst(tel, int(tel["consecutive_loss"]))
        session["abort_phase"] = phase
        session["abort_event"] = EVENT_TELEMETRY_LOSS_ABORT
        record["abort_reason"] = (
            f"{CONSECUTIVE_LOSS_ABORT} consecutive missed valid 0x92 replies"
        )
        record["abort_phase"] = phase
        record["abort_event"] = EVENT_TELEMETRY_LOSS_ABORT
        row(
            phase=PHASE_ABORT,
            event_type=EVENT_TELEMETRY_LOSS_ABORT,
            trial_id=plan.trial_id,
            quality_flag="telemetry_loss_abort",
            consecutive_loss_count=int(tel["consecutive_loss"]),
            max_consecutive_loss=int(tel["max_consecutive_loss"]),
            total_loss_count=int(tel["missed_valid_replies"]),
            timeout_duration_s=timeout_s,
        )
        raise CommunicationError(
            f"{CONSECUTIVE_LOSS_ABORT} consecutive missed valid 0x92 replies"
        )
    return None


def _print_progress(
    *,
    trial_id: int,
    phase: str,
    streak: int,
    max_streak: int,
    total: int,
    recovery: bool,
) -> None:
    status = "recovery" if recovery else "loss"
    print(
        f"  telemetry {status}: trial={trial_id} phase={phase} "
        f"streak={streak} max={max_streak} total_losses={total}",
        flush=True,
    )
