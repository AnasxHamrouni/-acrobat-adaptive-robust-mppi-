"""Shared live/dry-run campaign session: sampling, one-shot 0x81, run logs."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from typing import Any, Callable, Sequence

from acrobat.campaign import CAMPAIGN_DISCLAIMER
from acrobat.campaign.envelope import TravelEnvelope, predicted_motion_duration_s
from acrobat.campaign.metrics import (
    RELAXATION_OFFSETS_S,
    first_detectable_motion_delay_s,
    hysteresis_proxy_deg,
    overshoot_deg,
    relaxation_timeline,
    rise_time_10_90_s,
    settling_time_s,
    still_time_s,
    trial_velocity_metrics,
)
from acrobat.campaign.plans import TrialPlan
from acrobat.campaign.schema import (
    EVENT_ABORT,
    EVENT_COMMAND,
    EVENT_NOTE,
    EVENT_SAMPLE,
    EVENT_STATE,
    EVENT_STOP,
    PHASE_ABORT,
    PHASE_ABORT_CLEANUP,
    PHASE_HEALTH,
    PHASE_INTER_TRIAL_DRAIN,
    PHASE_MOTION,
    PHASE_PAUSE,
    PHASE_POST_STOP,
    PHASE_PREFLIGHT,
    PHASE_REVERSAL_SETTLE,
    PHASE_SETTLE,
    RAW_CSV_FIELDS,
    RAW_SCHEMA_VERSION,
    stamp_raw_event,
)
from acrobat.campaign.run_report import maybe_write_extended_artifacts
from acrobat.campaign.telemetry_loss import (
    PERFORMANCE_EXCLUSION_STATEMENT,
    TELEMETRY_LOSS_WARNING,
    empty_telemetry_state,
    sample_telemetry_loss,
    telemetry_summary,
)
from acrobat.cli.actuator_characterize import (
    STARTUP_DRAIN_POLL_S,
    STARTUP_DRAIN_S,
    STOP_RESIDUE_DRAIN_S,
    is_expected_stop_residue,
)
from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError, CommunicationError, DryRunError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import build_incremental_angle, build_stop, payload_hex
from acrobat.runlog import (
    CsvLogger,
    collect_metadata,
    create_run_directory,
    utc_now_iso,
    write_config_snapshot,
    write_json,
)
from acrobat.safety import (
    OPERATOR_LIVE_CONFIRM,
    require_healthy_state1,
    should_emit_campaign_stop,
    warn_and_countdown,
)


def run_campaign(
    config: BenchConfig,
    *,
    test_type: str,
    plans: Sequence[TrialPlan],
    dry_run: bool,
    extra_metadata: dict[str, Any] | None = None,
    countdown_fn: Callable[..., None] | None = None,
    confirm_fn: Callable[[], str] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
    utc_fn: Callable[[], str] = utc_now_iso,
    telemetry_loss_mode: bool = False,
) -> int:
    """Execute a planned campaign. Default is dry-run; live opens CAN after CONFIRM."""

    if not plans:
        raise SafetyError("campaign plan is empty")

    envelope = TravelEnvelope(
        max_travel_deg=float((extra_metadata or {}).get("max_travel_deg") or 1e9)
    )
    for plan in plans:
        envelope.consume(plan.requested_delta_deg)

    command_hexes = [
        payload_hex(
            build_incremental_angle(
                angle_deg=plan.requested_delta_deg, speed_dps=plan.command_speed_dps
            )
        )
        for plan in plans
    ]

    run = create_run_directory(config, test_type)
    write_config_snapshot(run, config)
    config_hash = hashlib.sha256(
        json.dumps(config.raw, sort_keys=True).encode("utf-8")
    ).hexdigest()
    extra = {
        "measurement": CAMPAIGN_DISCLAIMER,
        "test_type": test_type,
        "planned_trials": len(plans),
        "command_hex": command_hexes,
        "predicted_travel_deg": envelope.predicted_travel_deg,
        "config_hash_sha256": config_hash,
        "raw_schema_version": RAW_SCHEMA_VERSION,
        **(extra_metadata or {}),
    }
    if telemetry_loss_mode:
        extra["telemetry_loss_mode"] = True
        extra["telemetry_loss_warning"] = TELEMETRY_LOSS_WARNING
        extra["performance_exclusion"] = PERFORMANCE_EXCLUSION_STATEMENT
    metadata = collect_metadata(
        config,
        test_name=test_type,
        dry_run=dry_run,
        armed=not dry_run,
        extra=extra,
    )
    write_json(run.metadata_path, metadata)

    summary: dict[str, Any] = {
        "test_name": test_type,
        "ok": False,
        "dry_run": dry_run,
        "run_dir": str(run.path),
        "run_id": run.path.name,
        "failures": [],
        "abort_reason": None,
        "disclaimer": CAMPAIGN_DISCLAIMER,
        "planned_trials": len(plans),
        "completed_trials": 0,
        "completed_cycles": 0,
        "command_hex": command_hexes,
        "predicted_travel_deg": envelope.predicted_travel_deg,
        "stop_issued_count": 0,
        "normal_trial_stop_issued_count": 0,
        "motion_started": False,
        "active_trial_id": None,
        "stop_cleanup_attempted": False,
        "stop_cleanup_succeeded": None,
        "stop_cleanup_failure": None,
        "final_cleanup_stop_attempted": False,
        "final_cleanup_stop_succeeded": None,
        "final_cleanup_stop_failure": None,
        "stop_field_semantics": (
            "normal_trial_stop_issued_count counts per-trial 0x81. "
            "final_cleanup_stop_* is the one session-level abort cleanup 0x81; "
            "a normal trial stop does not satisfy it. "
            "stop_cleanup_* is an alias of final_cleanup_stop_*. "
            "stop_issued_count is normal_trial_stop_issued_count plus one if "
            "the final cleanup 0x81 succeeded. 0x81 is stop, not active hold "
            "or braking."
        ),
        "abort_phase": None,
        "abort_event": None,
        "last_valid_0x92_monotonic_s": None,
        "last_valid_angle_deg": None,
        "timeout_duration_s": None,
        "time_since_last_valid_0x92_s": None,
        "can_interface": None,
        "motor_failure_inferred": False,
        "started_at_utc": utc_now_iso(),
        "git_commit": metadata.get("git_commit"),
        "config_hash_sha256": config_hash,
        "raw_schema_version": RAW_SCHEMA_VERSION,
        "trials": [],
        "derived": {},
        "telemetry_loss_mode": bool(telemetry_loss_mode),
        "telemetry_reliability": telemetry_summary(empty_telemetry_state()) if telemetry_loss_mode else None,
    }

    print(f"Acrobat {test_type} (pre-mount internal motor-angle campaign)", flush=True)
    print(f"  {CAMPAIGN_DISCLAIMER}", flush=True)
    print(f"  planned trials: {len(plans)}  predicted |travel|: {envelope.predicted_travel_deg:.2f} deg")
    print(f"  dry-run: {dry_run}  (default dry-run; --confirm-live required for CAN)")
    print(f"  packed 0xA8 count: {len(command_hexes)}")
    print("  verified TX only: 0x92, 0xA8, 0x81 (never 0x88/0xA0/0xA1/0xA2/0xA4)")
    if telemetry_loss_mode:
        print(f"  {TELEMETRY_LOSS_WARNING}", flush=True)
    print(f"  run dir: {run.path}", flush=True)

    if dry_run:
        summary["ok"] = True
        summary["note"] = "dry-run: no CAN open, no transmit, no countdown"
        if telemetry_loss_mode:
            summary["performance_exclusion"] = PERFORMANCE_EXCLUSION_STATEMENT
            summary["telemetry_reliability"] = telemetry_summary(empty_telemetry_state())
        summary["finished_at_utc"] = utc_now_iso()
        _write_empty_csv(run.csv_path)
        write_json(run.summary_path, summary)
        maybe_write_extended_artifacts(run, summary=summary, extra=extra, plans=plans)
        print("  dry-run complete (no CAN)", flush=True)
        return 0

    countdown_s = max(5.0, float(config.safety.motion_countdown_s))
    do_countdown = countdown_fn or warn_and_countdown
    do_countdown(
        countdown_s,
        message=(
            f"About to run {test_type}: {len(plans)} incremental 0xA8 commands, "
            f"predicted |travel| {envelope.predicted_travel_deg:.2f} deg. "
            "0x81 is a stop command, not active hold."
        ),
    )
    typed = (confirm_fn or (lambda: input(f"Type {OPERATOR_LIVE_CONFIRM} to proceed: ")))()
    if typed.strip() != OPERATOR_LIVE_CONFIRM:
        summary["abort_reason"] = "operator_did_not_confirm"
        summary["finished_at_utc"] = utc_now_iso()
        _write_empty_csv(run.csv_path)
        write_json(run.summary_path, summary)
        maybe_write_extended_artifacts(run, summary=summary, extra=extra, plans=plans)
        print("Aborted: operator did not type CONFIRM. No CAN opened.", file=sys.stderr)
        return 2

    csv_log = CsvLogger(run.csv_path, RAW_CSV_FIELDS)
    motor: MotorCAN | None = None
    abort_reason: str | None = None
    trials_out: list[dict[str, Any]] = []
    run_id = run.path.name
    initial_angle: float | None = None
    live_envelope = TravelEnvelope(max_travel_deg=envelope.max_travel_deg)
    session: dict[str, Any] = {
        "active_trial_id": None,
        "active_a8_sent": False,
        "active_trial_stop_issued": False,
        "active_trial_record": None,
        "t_command_s": None,
        "abort_phase": None,
        "abort_event": None,
        "last_valid_0x92_monotonic_s": None,
        "last_valid_angle_deg": None,
        "timeout_duration_s": None,
        "run_a8_issued": False,
        "stop_cleanup_attempted": False,
        "final_cleanup_stop_attempted": False,
        "telemetry": empty_telemetry_state() if telemetry_loss_mode else None,
    }

    def row(**fields: Any) -> None:
        payload = stamp_raw_event(
            fields,
            run_id=run_id,
            test_type=test_type,
            monotonic_s=monotonic_fn(),
            timestamp_utc=utc_fn(),
            stop_issued=bool(fields.get("stop_issued", False)),
        )
        csv_log.write(payload)

    def emit_cleanup_if_needed(*, abnormal: bool | None = None) -> None:
        """Session-level final 0x81 after any issued 0xA8 on abnormal exit.

        Historical per-trial logic suppressed cleanup when the *active* trial
        had already sent a normal 0x81 (``active_trial_stop_issued``). That is
        why a telemetry-loss abort in ``post_stop`` recorded
        ``stop_cleanup_attempted: False`` after several trial stops: the
        post-stop 0x81 was a normal trial stop, not the final cleanup stop.
        A normal trial 0x81 does not satisfy the abort cleanup requirement.
        """

        is_abnormal = abort_reason is not None if abnormal is None else bool(abnormal)
        if motor is None:
            return
        if session.get("final_cleanup_stop_attempted") or session.get("stop_cleanup_attempted"):
            return
        if not should_emit_campaign_stop(
            motion_started=bool(session.get("run_a8_issued")),
            stop_issued=bool(session.get("active_trial_stop_issued")),
            cleanup_attempted=bool(
                session.get("final_cleanup_stop_attempted")
                or session.get("stop_cleanup_attempted")
            ),
            abnormal_exit=is_abnormal,
        ):
            return
        _emit_cleanup_stop(
            motor,
            row=row,
            session=session,
            summary=summary,
            monotonic_fn=monotonic_fn,
            utc_fn=utc_fn,
        )

    try:
        motor = MotorCAN(config, armed=True, dry_run=False)
        motor.connect()
        motor._stop_on_exit = False
        if telemetry_loss_mode:
            try:
                summary["can_interface_startup"] = motor.interface_diagnostics()
            except Exception:
                summary["can_interface_startup"] = {"note": "interface diagnostics unavailable"}
        _startup_drain(motor, row)
        session_t0 = monotonic_fn()
        _ = session_t0

        previous_trial_completed = False
        for plan in plans:
            if not live_envelope.can_accept(plan.requested_delta_deg):
                raise SafetyError(
                    "live travel-bound breach before command "
                    f"{plan.trial_id}: remaining {live_envelope.remaining_deg():.4f} deg"
                )
            if previous_trial_completed:
                _inter_trial_drain(
                    motor,
                    row,
                    next_trial_id=plan.trial_id,
                    sleep_fn=sleep_fn,
                    monotonic_fn=monotonic_fn,
                )
            trial = _run_trial(
                motor,
                plan=plan,
                config=config,
                row=row,
                sleep_fn=sleep_fn,
                monotonic_fn=monotonic_fn,
                utc_fn=utc_fn,
                run_id=run_id,
                test_type=test_type,
                session=session,
                emit_cleanup_fn=emit_cleanup_if_needed,
                telemetry_loss_mode=telemetry_loss_mode,
            )
            if session.get("active_a8_sent"):
                live_envelope.consume(plan.requested_delta_deg)
                summary["motion_started"] = True
            if trial.get("stop_issued"):
                summary["normal_trial_stop_issued_count"] = (
                    int(summary.get("normal_trial_stop_issued_count") or 0) + 1
                )
                summary["stop_issued_count"] = int(summary["stop_issued_count"]) + 1
            if initial_angle is None:
                initial_angle = trial.get("start_angle_deg")
            trials_out.append(trial)
            summary["completed_trials"] = sum(
                1 for t in trials_out if not t.get("abort_reason")
            )
            summary["active_trial_id"] = plan.trial_id
            if plan.cycle_id is not None:
                summary["completed_cycles"] = plan.cycle_id
            previous_trial_completed = not trial.get("abort_reason")
            if trial.get("abort_reason"):
                abort_reason = str(trial["abort_reason"])
                summary["abort_phase"] = trial.get("abort_phase") or session.get("abort_phase")
                summary["abort_event"] = trial.get("abort_event") or session.get("abort_event")
                break

        if abort_reason is None:
            summary["ok"] = len(trials_out) == len(plans)
            if not summary["ok"]:
                abort_reason = "incomplete_plan"
    except KeyboardInterrupt:
        abort_reason = "interrupted"
        _append_active_trial(trials_out, session)
    except (AcrobatError, OSError, TimeoutError) as exc:
        abort_reason = str(exc)
        _append_active_trial(trials_out, session)
    except Exception as exc:  # noqa: BLE001
        abort_reason = f"unexpected: {exc}"
        _append_active_trial(trials_out, session)
    finally:
        emit_cleanup_if_needed()
        if motor is not None:
            try:
                summary["can_interface"] = motor.interface_diagnostics()
            except Exception:
                summary["can_interface"] = {"note": "interface diagnostics unavailable"}
        if abort_reason:
            row(
                phase=PHASE_ABORT,
                event_type=EVENT_ABORT,
                trial_id=session.get("active_trial_id") or "",
                quality_flag=abort_reason,
            )
        if motor is not None:
            try:
                motor.disconnect()
            except Exception:
                pass
        csv_log.close()

    summary["abort_reason"] = abort_reason
    summary["ok"] = abort_reason is None and len(
        [t for t in trials_out if not t.get("abort_reason")]
    ) == len(plans)
    summary["trials"] = trials_out
    summary["active_trial_id"] = session.get("active_trial_id")
    summary["motion_started"] = bool(summary.get("motion_started")) or bool(
        session.get("active_a8_sent")
    )
    summary["last_valid_0x92_monotonic_s"] = session.get("last_valid_0x92_monotonic_s")
    summary["last_valid_angle_deg"] = session.get("last_valid_angle_deg")
    summary["timeout_duration_s"] = session.get("timeout_duration_s")
    summary["time_since_last_valid_0x92_s"] = session.get("time_since_last_valid_0x92_s")
    summary["abort_phase"] = summary.get("abort_phase") or session.get("abort_phase")
    summary["abort_event"] = summary.get("abort_event") or session.get("abort_event")
    if abort_reason and "timed out" in str(abort_reason).lower():
        summary["motor_failure_inferred"] = False
        summary["timeout_interpretation"] = (
            "A 0x92 communication timeout is not evidence of motor failure."
        )
    if telemetry_loss_mode:
        tel = session.get("telemetry") or empty_telemetry_state()
        summary["telemetry_reliability"] = telemetry_summary(tel)
        summary["performance_exclusion"] = PERFORMANCE_EXCLUSION_STATEMENT
        if abort_reason:
            summary["can_interface_abort"] = summary.get("can_interface")
    summary["derived"] = derive_campaign_summary(test_type, trials_out, initial_angle)
    summary["finished_at_utc"] = utc_now_iso()
    if abort_reason:
        summary["failures"] = [abort_reason]
    write_json(run.summary_path, summary)
    maybe_write_extended_artifacts(run, summary=summary, extra=extra, plans=plans)
    print(f"  completed trials: {summary['completed_trials']} / {len(plans)}")
    if abort_reason:
        print(f"  abort: {abort_reason}", file=sys.stderr)
        return 1
    print(f"  csv: {run.csv_path}")
    print(f"  json: {run.summary_path}")
    return 0


def derive_campaign_summary(
    test_type: str,
    trials: list[dict[str, Any]],
    initial_angle: float | None,
) -> dict[str, Any]:
    usable = [t for t in trials if not t.get("degraded_telemetry")]
    errors = [
        t["active_error_deg"]
        for t in usable
        if t.get("active_error_deg") is not None
    ]
    delays = [t["motion_delay_s"] for t in usable if t.get("motion_delay_s") is not None]
    pos_err = [
        t["active_error_deg"]
        for t in usable
        if t.get("active_error_deg") is not None and float(t.get("requested_delta_deg") or 0) > 0
    ]
    neg_err = [
        t["active_error_deg"]
        for t in usable
        if t.get("active_error_deg") is not None and float(t.get("requested_delta_deg") or 0) < 0
    ]
    last_angle = None
    for trial in reversed(usable):
        if trial.get("final_angle_deg") is not None:
            last_angle = trial["final_angle_deg"]
            break
    drift = None
    if initial_angle is not None and last_angle is not None:
        drift = float(last_angle) - float(initial_angle)
    asymmetry = None
    if pos_err and neg_err:
        asymmetry = (sum(pos_err) / len(pos_err)) - (sum(neg_err) / len(neg_err))
    return {
        "test_type": test_type,
        "n_trials": len(usable),
        "n_trials_excluded_degraded_telemetry": sum(1 for t in trials if t.get("degraded_telemetry")),
        "performance_exclusion": PERFORMANCE_EXCLUSION_STATEMENT,
        "active_error_mean_deg": _mean(errors),
        "active_error_max_abs_deg": max((abs(v) for v in errors), default=None),
        "motion_delay_mean_s": _mean(delays),
        "direction_asymmetry_deg": asymmetry,
        "hysteresis_proxy_deg": hysteresis_proxy_deg(pos_err, neg_err),
        "hysteresis_proxy_label": (
            "internal motor-angle hysteresis/deadband proxy; "
            "not output-side backlash or friction"
        ),
        "accumulated_drift_deg": drift,
        "unresolved_delay_count": sum(1 for t in usable if t.get("motion_delay_s") is None),
        "unresolved_rise_count": sum(1 for t in usable if t.get("rise_time_10_90_s") is None),
        "unresolved_settle_count": sum(1 for t in usable if t.get("settling_time_s") is None),
    }


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _append_active_trial(trials_out: list[dict[str, Any]], session: dict[str, Any]) -> None:
    record = session.get("active_trial_record")
    if not isinstance(record, dict):
        return
    if trials_out and trials_out[-1] is record:
        return
    if any(t.get("trial_id") == record.get("trial_id") for t in trials_out):
        return
    trials_out.append(record)


def _emit_cleanup_stop(
    motor: MotorCAN,
    *,
    row: Callable[..., None],
    session: dict[str, Any],
    summary: dict[str, Any],
    monotonic_fn: Callable[[], float],
    utc_fn: Callable[[], str],
) -> None:
    """Exactly one session-level best-effort 0x81; do not wait for a reply.

    Distinct from a normal per-trial stop. 0x81 is stop, not hold/braking.
    """

    session["stop_cleanup_attempted"] = True
    session["final_cleanup_stop_attempted"] = True
    summary["stop_cleanup_attempted"] = True
    summary["final_cleanup_stop_attempted"] = True
    t_stop = monotonic_fn()
    t_stop_utc = utc_fn()
    status = "attempted"
    failure: str | None = None
    try:
        motor.stop()
        status = "sent"
        summary["stop_cleanup_succeeded"] = True
        summary["final_cleanup_stop_succeeded"] = True
        summary["stop_issued_count"] = int(summary.get("stop_issued_count") or 0) + 1
        session["active_trial_stop_issued"] = True
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        failure = f"{type(exc).__name__}: {exc}"
        summary["stop_cleanup_succeeded"] = False
        summary["final_cleanup_stop_succeeded"] = False
        summary["stop_cleanup_failure"] = failure
        summary["final_cleanup_stop_failure"] = failure
    row(
        phase=PHASE_ABORT_CLEANUP,
        event_type=EVENT_STOP,
        trial_id=session.get("active_trial_id") or "",
        cycle_id="",
        stop_issued=True,
        quality_flag="cleanup_sent" if status == "sent" else f"cleanup_failed:{failure}",
        command_hex=payload_hex(build_stop()),
        timestamp_monotonic_s=t_stop,
        timestamp_utc=t_stop_utc,
        t_command_monotonic_s=session.get("t_command_s") or "",
        t_stop_monotonic_s=t_stop,
        stop_attempt_status=status,
        angle_deg=session.get("last_valid_angle_deg")
        if session.get("last_valid_angle_deg") is not None
        else "",
    )


def _write_empty_csv(path) -> None:
    CsvLogger(path, RAW_CSV_FIELDS).close()


def _inter_trial_drain(
    motor: MotorCAN,
    row: Callable[..., None],
    *,
    next_trial_id: int,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
) -> None:
    """Read-only 80 ms RX drain before trial N>1. Exact 0x81 residue only."""

    leftover = motor.drain_receive_queue(
        window_s=STOP_RESIDUE_DRAIN_S,
        poll_s=STARTUP_DRAIN_POLL_S,
        monotonic_fn=monotonic_fn,
        sleep_fn=sleep_fn,
    )
    unexpected: list[tuple[int, bytes]] = []
    for can_id, payload in leftover:
        expected = is_expected_stop_residue(
            can_id=int(can_id),
            payload=payload,
            response_id=motor.response_id,
        )
        hex_payload = payload_hex(payload)
        row(
            phase=PHASE_INTER_TRIAL_DRAIN,
            event_type=EVENT_NOTE,
            trial_id=next_trial_id,
            quality_flag="expected_stop_residue" if expected else "unexpected_residue",
            response_id=f"0x{int(can_id):03X}",
            response_hex=hex_payload,
            command_hex=hex_payload,
        )
        if not expected:
            unexpected.append((int(can_id), bytes(payload)))
    if unexpected:
        can_id, payload = unexpected[0]
        raise CommunicationError(
            "Unexpected leftover CAN frame before trial "
            f"{next_trial_id}: 0x{can_id:03X} {payload_hex(payload)}"
        )


def _startup_drain(motor: MotorCAN, row: Callable[..., None]) -> None:
    leftover = motor.drain_receive_queue(window_s=STARTUP_DRAIN_S, poll_s=STARTUP_DRAIN_POLL_S)
    for can_id, payload in leftover:
        note = "startup_drain"
        if is_expected_stop_residue(
            can_id=int(can_id),
            payload=payload,
            response_id=motor.response_id,
        ):
            note = "startup_drain_stop_residue"
        row(
            phase=PHASE_PREFLIGHT,
            event_type=EVENT_NOTE,
            quality_flag=note,
            response_id=f"0x{can_id:03X}",
            response_hex=payload_hex(payload),
        )


def _run_trial(
    motor: MotorCAN,
    *,
    plan: TrialPlan,
    config: BenchConfig,
    row: Callable[..., None],
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    utc_fn: Callable[[], str],
    run_id: str,
    test_type: str,
    session: dict[str, Any],
    emit_cleanup_fn: Callable[..., None],
    telemetry_loss_mode: bool = False,
) -> dict[str, Any]:
    command = build_incremental_angle(
        angle_deg=plan.requested_delta_deg, speed_dps=plan.command_speed_dps
    )
    record: dict[str, Any] = {
        "trial_id": plan.trial_id,
        "cycle_id": plan.cycle_id,
        "requested_delta_deg": plan.requested_delta_deg,
        "command_speed_dps": plan.command_speed_dps,
        "command_hex": payload_hex(command),
        "stop_fraction": plan.stop_fraction,
        "abort_reason": None,
        "stop_issued": False,
        "degraded_telemetry": False,
    }
    session["active_trial_id"] = plan.trial_id
    session["active_a8_sent"] = False
    session["active_trial_stop_issued"] = False
    session["active_trial_record"] = record
    session["t_command_s"] = None
    session["abort_phase"] = None
    session["abort_event"] = None
    times: list[float] = []
    angles: list[float] = []
    phases: list[str] = []
    t_cmd: float | None = None
    t_stop: float | None = None

    def sample(phase: str, *, extra: dict[str, Any] | None = None) -> float | None:
        if telemetry_loss_mode:
            angle = sample_telemetry_loss(
                motor,
                phase=phase,
                plan=plan,
                session=session,
                record=record,
                row=row,
                monotonic_fn=monotonic_fn,
                utc_fn=utc_fn,
                timeout_s=float(config.can.timeout_s),
                t_cmd=t_cmd,
                t_stop=t_stop,
            )
            if angle is None:
                return None
            t = monotonic_fn()
            times.append(t)
            angles.append(angle)
            phases.append(phase)
            session["last_valid_0x92_monotonic_s"] = t
            session["last_valid_angle_deg"] = angle
            return angle
        try:
            reading = motor.read_multi_turn()
        except CommunicationError as exc:
            now = monotonic_fn()
            session["abort_phase"] = phase
            session["abort_event"] = EVENT_SAMPLE
            session["timeout_duration_s"] = float(config.can.timeout_s)
            last_valid = session.get("last_valid_0x92_monotonic_s")
            if last_valid is not None:
                elapsed = now - float(last_valid)
                session["time_since_last_valid_0x92_s"] = elapsed
                record["time_since_last_valid_0x92_s"] = elapsed
            record["abort_reason"] = str(exc)
            record["abort_phase"] = phase
            record["abort_event"] = EVENT_SAMPLE
            record["timeout_duration_s"] = float(config.can.timeout_s)
            record["last_valid_0x92_monotonic_s"] = last_valid
            record["last_valid_angle_deg"] = session.get("last_valid_angle_deg")
            record["motor_failure_inferred"] = False
            raise
        t = monotonic_fn()
        utc = utc_fn()
        times.append(t)
        angles.append(reading.angle_deg)
        phases.append(phase)
        session["last_valid_0x92_monotonic_s"] = t
        session["last_valid_angle_deg"] = reading.angle_deg
        payload = {
            "phase": phase,
            "event_type": EVENT_SAMPLE,
            "trial_id": plan.trial_id,
            "cycle_id": plan.cycle_id if plan.cycle_id is not None else "",
            "requested_delta_deg": plan.requested_delta_deg,
            "command_speed_dps": plan.command_speed_dps,
            "angle_deg": reading.angle_deg,
            "response_id": f"0x{motor.response_id:03X}",
            "response_hex": payload_hex(reading.payload),
            "quality_flag": "ok",
            "timestamp_monotonic_s": t,
            "timestamp_utc": utc,
        }
        if t_cmd is not None:
            payload["t_command_monotonic_s"] = t_cmd
        if t_stop is not None:
            payload["t_stop_monotonic_s"] = t_stop
        if extra:
            payload.update(extra)
        row(**payload)
        return reading.angle_deg

    start_angle: float | None = None
    try:
        if plan.health_read:
            state = motor.read_state1()
            require_healthy_state1(state, config.safety)
            row(
                phase=PHASE_HEALTH,
                event_type=EVENT_STATE,
                trial_id=plan.trial_id,
                cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
                state_voltage_v=state.voltage_v,
                state_error_byte=state.error_byte,
                quality_flag="ok",
            )

        state = motor.read_state1()
        require_healthy_state1(state, config.safety)
        row(
            phase=PHASE_PREFLIGHT,
            event_type=EVENT_STATE,
            trial_id=plan.trial_id,
            cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
            state_voltage_v=state.voltage_v,
            state_error_byte=state.error_byte,
            quality_flag="ok",
        )
        start_angle = sample(PHASE_PREFLIGHT)
        record["start_angle_deg"] = start_angle
        record["preflight_voltage_v"] = state.voltage_v
        record["preflight_error_byte"] = state.error_byte

        interval = 1.0 / max(float(plan.sample_hz), 1.0)
        motion_budget = predicted_motion_duration_s(plan.requested_delta_deg, plan.command_speed_dps)
        if plan.stop_fraction is not None:
            motion_budget = max(
                0.05,
                abs(plan.requested_delta_deg) / plan.command_speed_dps * float(plan.stop_fraction),
            )

        t_cmd = monotonic_fn()
        t_cmd_utc = utc_fn()
        try:
            reply = motor.send_payload(command, expect_reply=True)
        except CommunicationError as exc:
            if "timed out waiting for reply" in str(exc).lower():
                session["active_a8_sent"] = True
                session["run_a8_issued"] = True
            raise
        session["active_a8_sent"] = True
        session["run_a8_issued"] = True
        session["t_command_s"] = t_cmd
        row(
            phase=PHASE_MOTION,
            event_type=EVENT_COMMAND,
            trial_id=plan.trial_id,
            cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
            requested_delta_deg=plan.requested_delta_deg,
            command_speed_dps=plan.command_speed_dps,
            command_hex=payload_hex(command),
            command_issued=True,
            response_hex="" if reply is None else payload_hex(reply),
            quality_flag="ok",
            timestamp_monotonic_s=t_cmd,
            timestamp_utc=t_cmd_utc,
            t_command_monotonic_s=t_cmd,
        )
        record["t_command_s"] = t_cmd
        record["t_command_utc"] = t_cmd_utc

        deadline = t_cmd + motion_budget
        while monotonic_fn() < deadline:
            sample(PHASE_MOTION)
            sleep_fn(interval)

        settled_angle = angles[-1] if angles else start_angle
        if plan.issue_stop_after:
            if plan.settle_s > 0 and plan.stop_fraction is None:
                settle_deadline = monotonic_fn() + float(plan.settle_s)
                while monotonic_fn() < settle_deadline:
                    sample(PHASE_SETTLE)
                    sleep_fn(interval)
                settled_angle = angles[-1] if angles else start_angle
            t_stop = monotonic_fn()
            t_stop_utc = utc_fn()
            motor.stop()
            record["stop_issued"] = True
            session["active_trial_stop_issued"] = True
            record["t_stop_utc"] = t_stop_utc
            row(
                phase=PHASE_POST_STOP,
                event_type=EVENT_STOP,
                trial_id=plan.trial_id,
                cycle_id=plan.cycle_id if plan.cycle_id is not None else "",
                command_hex=payload_hex(build_stop()),
                stop_issued=True,
                quality_flag="ok",
                timestamp_monotonic_s=t_stop,
                timestamp_utc=t_stop_utc,
                t_command_monotonic_s=t_cmd,
                t_stop_monotonic_s=t_stop,
                stop_attempt_status="sent",
            )
            if plan.post_stop_s > 0:
                post_deadline = t_stop + float(plan.post_stop_s)
                while monotonic_fn() < post_deadline:
                    sample(PHASE_POST_STOP)
                    sleep_fn(interval)
        elif plan.settle_s > 0:
            settle_deadline = monotonic_fn() + float(plan.settle_s)
            while monotonic_fn() < settle_deadline:
                sample(PHASE_REVERSAL_SETTLE)
                sleep_fn(interval)
            settled_angle = angles[-1] if angles else start_angle

        if plan.pause_s > 0:
            row(
                phase=PHASE_PAUSE,
                event_type=EVENT_NOTE,
                trial_id=plan.trial_id,
                quality_flag="pause",
            )
            sleep_fn(plan.pause_s)

        if record.get("degraded_telemetry") or start_angle is None or t_cmd is None:
            record["performance_excluded"] = True
            record["performance_exclusion"] = PERFORMANCE_EXCLUSION_STATEMENT
            if angles:
                record["final_angle_deg"] = angles[-1]
        else:
            _complete_trial_metrics(
                record,
                plan=plan,
                times=times,
                angles=angles,
                phases=phases,
                t_cmd=t_cmd,
                t_stop=t_stop,
                start_angle=start_angle,
                settled_angle=settled_angle if settled_angle is not None else start_angle,
                motion_budget=motion_budget,
            )
        return record
    except KeyboardInterrupt:
        emit_cleanup_fn(abnormal=True)
        record["abort_reason"] = record.get("abort_reason") or "interrupted"
        session["abort_phase"] = session.get("abort_phase") or PHASE_MOTION
        session["abort_event"] = session.get("abort_event") or EVENT_ABORT
        _complete_partial_trial(record, plan, times, angles, phases, t_cmd, start_angle)
        return record
    except (CommunicationError, OSError, TimeoutError) as exc:
        emit_cleanup_fn(abnormal=True)
        record["abort_reason"] = record.get("abort_reason") or str(exc)
        if session.get("abort_phase") is None:
            session["abort_phase"] = PHASE_MOTION
            session["abort_event"] = EVENT_SAMPLE
            record["abort_phase"] = PHASE_MOTION
            record["abort_event"] = EVENT_SAMPLE
        _complete_partial_trial(record, plan, times, angles, phases, t_cmd, start_angle)
        return record


def _complete_partial_trial(
    record: dict[str, Any],
    plan: TrialPlan,
    times: list[float],
    angles: list[float],
    phases: list[str],
    t_cmd: float | None,
    start_angle: float | None,
) -> None:
    if angles:
        record["final_angle_deg"] = angles[-1]
    if start_angle is not None and angles:
        record["settled_angle_deg"] = angles[-1]
        record["settled_delta_deg"] = angles[-1] - start_angle
    if times and angles and t_cmd is not None and start_angle is not None:
        record.update(
            trial_velocity_metrics(
                times,
                angles,
                commanded_speed_dps=plan.command_speed_dps,
                requested_delta_deg=plan.requested_delta_deg,
                phases=phases,
            )
        )
    record.setdefault("relaxation_vs_settled_deg", {f"{o:g}": None for o in RELAXATION_OFFSETS_S})
    _ = CommunicationError, DryRunError


def _complete_trial_metrics(
    record: dict[str, Any],
    *,
    plan: TrialPlan,
    times: list[float],
    angles: list[float],
    phases: list[str],
    t_cmd: float,
    t_stop: float | None,
    start_angle: float,
    settled_angle: float,
    motion_budget: float,
) -> None:
    record["settled_angle_deg"] = settled_angle
    record["settled_delta_deg"] = settled_angle - start_angle
    record["active_error_deg"] = record["settled_delta_deg"] - plan.requested_delta_deg
    record["final_angle_deg"] = angles[-1] if angles else settled_angle
    record["motion_delay_s"] = first_detectable_motion_delay_s(
        times, angles, t_command_s=t_cmd, start_angle_deg=start_angle
    )
    record["rise_time_10_90_s"] = rise_time_10_90_s(
        times,
        angles,
        t_command_s=t_cmd,
        start_angle_deg=start_angle,
        requested_delta_deg=plan.requested_delta_deg,
    )
    record["overshoot_deg"] = overshoot_deg(
        angles, start_angle_deg=start_angle, requested_delta_deg=plan.requested_delta_deg
    )
    t_end = t_cmd + motion_budget + (plan.settle_s if plan.stop_fraction is None else 0.0)
    record["settling_time_s"] = settling_time_s(
        times,
        angles,
        t_command_s=t_cmd,
        start_angle_deg=start_angle,
        requested_delta_deg=plan.requested_delta_deg,
        t_end_s=t_end,
    )
    record.update(
        trial_velocity_metrics(
            times,
            angles,
            commanded_speed_dps=plan.command_speed_dps,
            requested_delta_deg=plan.requested_delta_deg,
            phases=phases,
        )
    )
    if t_stop is not None:
        record["t_stop_s"] = t_stop
        record["command_to_stop_s"] = t_stop - t_cmd
        record["angle_at_stop_deg"] = nearest_before(times, angles, t_stop) or settled_angle
        record["angle_after_stop_travel_deg"] = record["final_angle_deg"] - record["angle_at_stop_deg"]
        record["time_until_still_s"] = still_time_s(times, angles, t_stop_s=t_stop)
        record["relaxation_vs_settled_deg"] = relaxation_timeline(
            times, angles, t_stop_s=t_stop, settled_angle_deg=settled_angle
        )
        rec10 = (record["relaxation_vs_settled_deg"] or {}).get("10")
        record["relaxation_at_10s_deg"] = rec10
    else:
        record["relaxation_vs_settled_deg"] = {f"{o:g}": None for o in RELAXATION_OFFSETS_S}


def nearest_before(times: list[float], angles: list[float], t: float) -> float | None:
    best = None
    for ts, ang in zip(times, angles):
        if ts <= t + 1e-9:
            best = ang
    return best
