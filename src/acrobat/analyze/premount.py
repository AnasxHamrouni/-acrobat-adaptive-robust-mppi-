"""Offline tables/bounds for pre-mount campaign runs (no CAN)."""

from __future__ import annotations

import statistics
from typing import Any

from acrobat.analyze.models import RunRecord
from acrobat.campaign.metrics import (
    TIMING_QUALITY_OK,
    VELOCITY_ESTIMATION_METHOD,
    VELOCITY_QUALITY_MISSING_TIMESTAMPS,
    VELOCITY_QUALITY_OK,
    trial_timing_from_csv_rows,
    trial_velocity_from_csv_rows,
)
from acrobat.campaign.schema import (
    CAMPAIGN_TEST_TYPES,
    RAW_SCHEMA_VERSION,
    RAW_SCHEMA_VERSION_LEGACY,
    TEST_EXTENDED_ENDURANCE,
    TEST_EXTENDED_LARGE_STEP,
    TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL,
    TEST_EXTENDED_REVERSAL,
    TEST_EXTENDED_STOP_RESPONSE,
    TEST_EXTENDED_TRAVEL_SPEED_SWEEP,
    TEST_MOTION_TELEMETRY_LOSS,
)
from acrobat.campaign.telemetry_loss import PERFORMANCE_EXCLUSION_STATEMENT

PRELIMINARY = "preliminary/internal-motor-angle only"
INVALID_PRIOR_SIGNED_COMBINED_DPS = -0.0013
SIGNED_BALANCE_NOTE = (
    "signed_directional_balance_mean_deg_s is not a speed-performance metric; "
    "opposite-direction signed velocities cancel when averaged together"
)

_EXTENDED_TYPES = frozenset(
    {
        TEST_EXTENDED_TRAVEL_SPEED_SWEEP,
        TEST_EXTENDED_LARGE_STEP,
        TEST_EXTENDED_REVERSAL,
        TEST_EXTENDED_STOP_RESPONSE,
        TEST_EXTENDED_ENDURANCE,
        TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL,
    }
)

UNSUPPORTED_EXTENDED_METRICS = (
    ("output_shaft_angle_deg", "not measured; internal motor angle only"),
    ("joint_angle_deg", "not measured; internal motor angle only"),
    ("torque_nm", "no torque sensing in this campaign"),
    ("power_w", "no electrical/mechanical power measurement"),
    ("efficiency", "no power measurement"),
    ("thermal_limit", "temperature is unvalidated and unused"),
    ("braking_performance", "0x81 is stop, not braking"),
    ("active_hold", "0x81 is stop, not active hold"),
)


def campaign_inventory(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment not in CAMPAIGN_TEST_TYPES:
            continue
        s = run.summary
        planned = s.get("planned_trials")
        completed = s.get("completed_trials")
        schema = s.get("raw_schema_version")
        if schema is None:
            extra = run.metadata.get("extra") if isinstance(run.metadata.get("extra"), dict) else {}
            schema = extra.get("raw_schema_version")
        if schema is None:
            schema = (
                RAW_SCHEMA_VERSION
                if _csv_has_monotonic_timestamps(run.csv_rows)
                else RAW_SCHEMA_VERSION_LEGACY
            )
        rows.append(
            {
                "date": run.paths.date,
                "run_name": run.paths.name,
                "test_type": run.experiment,
                "dry_run": run.dry_run,
                "ok": run.ok,
                "planned_trials": planned,
                "completed_trials": completed,
                "completed_cycles": s.get("completed_cycles"),
                "abort_reason": s.get("abort_reason"),
                "predicted_travel_deg": s.get("predicted_travel_deg"),
                "raw_schema_version": schema,
                "timestamps_present": _csv_has_monotonic_timestamps(run.csv_rows),
            }
        )
    return rows


def _csv_has_monotonic_timestamps(csv_rows: list[dict[str, str]]) -> bool:
    for row in csv_rows:
        value = str(row.get("timestamp_monotonic_s") or "").strip()
        if value:
            try:
                float(value)
                return True
            except ValueError:
                continue
    return False


def _enrich_trial_from_csv(trial: dict[str, Any], csv_rows: list[dict[str, str]]) -> dict[str, Any]:
    """Overlay CSV-derived velocity/timing. Missing clocks => angle-only metrics."""

    requested = trial.get("requested_delta_deg")
    speed = trial.get("command_speed_dps")
    if requested is None or speed is None:
        return trial
    out = dict(trial)
    metrics = trial_velocity_from_csv_rows(
        csv_rows,
        trial.get("trial_id"),
        commanded_speed_dps=float(speed),
        requested_delta_deg=float(requested),
    )
    out.update(metrics)
    timing = trial_timing_from_csv_rows(
        csv_rows,
        trial.get("trial_id"),
        requested_delta_deg=float(requested),
    )
    if timing.get("timing_quality_flag") == TIMING_QUALITY_OK:
        out["motion_delay_s"] = timing["motion_delay_s"]
        out["rise_time_10_90_s"] = timing["rise_time_10_90_s"]
        out["settling_time_s"] = timing["settling_time_s"]
        out["t_command_monotonic_s"] = timing.get("t_command_monotonic_s")
        out["t_stop_monotonic_s"] = timing.get("t_stop_monotonic_s")
        out["timing_quality_flag"] = TIMING_QUALITY_OK
    elif metrics.get("velocity_quality_flag") == VELOCITY_QUALITY_MISSING_TIMESTAMPS:
        out["motion_delay_s"] = None
        out["rise_time_10_90_s"] = None
        out["settling_time_s"] = None
        out["timing_quality_flag"] = VELOCITY_QUALITY_MISSING_TIMESTAMPS
        out["raw_schema_version"] = RAW_SCHEMA_VERSION_LEGACY
    else:
        out["timing_quality_flag"] = timing.get("timing_quality_flag")
    return out


def flatten_campaign_trials(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment not in CAMPAIGN_TEST_TYPES:
            continue
        if run.experiment == TEST_MOTION_TELEMETRY_LOSS:
            continue
        if run.dry_run:
            continue
        trials = run.summary.get("trials") or []
        if not isinstance(trials, list):
            continue
        for trial in trials:
            if not isinstance(trial, dict):
                continue
            row = dict(trial)
            if row.get("degraded_telemetry"):
                continue
            row["run_name"] = run.paths.name
            row["date"] = run.paths.date
            row["test_type"] = run.experiment
            row["run_ok"] = run.ok
            row = _enrich_trial_from_csv(row, run.csv_rows)
            rows.append(row)
    return rows


def estimated_velocity_sample_rows(trials: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-window signed velocity from 0x92; derived table only (raw data untouched)."""

    out: list[dict[str, Any]] = []
    for trial in trials:
        values = trial.get("estimated_velocity_signed_deg_s") or []
        times = trial.get("estimated_velocity_window_times_s") or []
        if not isinstance(values, list):
            continue
        for i, vel in enumerate(values):
            t = times[i] if i < len(times) else None
            out.append(
                {
                    "run_name": trial.get("run_name"),
                    "trial_id": trial.get("trial_id"),
                    "test_type": trial.get("test_type"),
                    "motion_direction": trial.get("motion_direction"),
                    "window_index": i,
                    "window_center_s": t,
                    "estimated_velocity_signed_deg_s": vel,
                    "velocity_estimation_method": trial.get("velocity_estimation_method")
                    or VELOCITY_ESTIMATION_METHOD,
                    "units": "deg/s",
                    "source": "timestamped 0x92 internal motor-angle samples",
                    "note": "clockwise positive; not output-shaft speed",
                }
            )
    return out


def coverage_table(trials: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, Any, str], int] = {}
    for t in trials:
        amp = t.get("requested_delta_deg")
        speed = t.get("command_speed_dps")
        if amp is None or speed is None:
            continue
        direction = "positive" if float(amp) >= 0 else "negative"
        key = (abs(float(amp)), float(speed), direction)
        groups[key] = groups.get(key, 0) + 1
    out = []
    for (amp, speed, direction), n in sorted(groups.items()):
        out.append(
            {
                "amplitude_abs_deg": amp,
                "speed_dps": speed,
                "direction": direction,
                "n": n,
            }
        )
    return out


def accuracy_table(trials: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, Any], list[float]] = {}
    for t in trials:
        err = t.get("active_error_deg")
        amp = t.get("requested_delta_deg")
        speed = t.get("command_speed_dps")
        if err is None or amp is None or speed is None:
            continue
        key = (abs(float(amp)), float(speed))
        groups.setdefault(key, []).append(float(err))
    out = []
    for (amp, speed), errs in sorted(groups.items()):
        abs_err = [abs(e) for e in errs]
        out.append(
            {
                "amplitude_abs_deg": amp,
                "speed_dps": speed,
                "n": len(errs),
                "error_mean_deg": sum(errs) / len(errs),
                "error_mean_abs_deg": sum(abs_err) / len(abs_err),
                "error_max_abs_deg": max(abs_err),
            }
        )
    return out


def delay_rise_settle_table(trials: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for t in trials:
        rows.append(
            {
                "run_name": t.get("run_name"),
                "trial_id": t.get("trial_id"),
                "requested_delta_deg": t.get("requested_delta_deg"),
                "command_speed_dps": t.get("command_speed_dps"),
                "motion_delay_s": t.get("motion_delay_s"),
                "rise_time_10_90_s": t.get("rise_time_10_90_s"),
                "settling_time_s": t.get("settling_time_s"),
                "delay_resolved": t.get("motion_delay_s") is not None,
                "rise_resolved": t.get("rise_time_10_90_s") is not None,
                "settle_resolved": t.get("settling_time_s") is not None,
            }
        )
    return rows


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def _stdev(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    return statistics.stdev(values)


def _velocity_ok(trial: dict[str, Any]) -> bool:
    return (
        trial.get("velocity_quality_flag") == VELOCITY_QUALITY_OK
        and trial.get("achieved_velocity_magnitude_mean_deg_s") is not None
    )


def _envelope_base(
    items: list[dict[str, Any]],
    *,
    amp: float,
    speed: float,
    row_kind: str,
    direction: str,
) -> dict[str, Any]:
    errors = [i["active_error_deg"] for i in items if i.get("active_error_deg") is not None]
    delays = [i["motion_delay_s"] for i in items if i.get("motion_delay_s") is not None]
    relax = [
        i.get("relaxation_at_10s_deg")
        for i in items
        if i.get("relaxation_at_10s_deg") is not None
    ]
    flags = sorted({str(i.get("velocity_quality_flag") or "unavailable") for i in items})
    return {
        "row_kind": row_kind,
        "motion_direction": direction,
        "tested_amplitude_deg": amp,
        "tested_speed_dps": speed,
        "repetitions": len(items),
        "successful_n": len(items),
        "active_motion_error_mean_abs_deg": (
            None if not errors else sum(abs(e) for e in errors) / len(errors)
        ),
        "delay_mean_s": _mean([float(d) for d in delays]),
        "post_stop_relaxation_mean_deg": _mean([float(r) for r in relax]),
        "velocity_quality_flag": ",".join(flags),
        "velocity_estimation_method": VELOCITY_ESTIMATION_METHOD,
        "signed_directional_balance_is_speed_metric": False,
        "units": "deg and deg/s; internal motor angle only",
    }


def operating_envelope_table(trials: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Magnitude-based combined rows plus direction-stratified rows.

    Never reports a sign-cancelled signed average as achieved motor speed.
    """

    groups: dict[tuple[Any, Any], list[dict[str, Any]]] = {}
    for t in trials:
        amp = t.get("requested_delta_deg")
        speed = t.get("command_speed_dps")
        if amp is None or speed is None:
            continue
        groups.setdefault((abs(float(amp)), float(speed)), []).append(t)
    out: list[dict[str, Any]] = []
    for (amp, speed), items in sorted(groups.items()):
        ok_vel = [i for i in items if _velocity_ok(i)]
        pos = [i for i in ok_vel if i.get("motion_direction") == "positive"]
        neg = [i for i in ok_vel if i.get("motion_direction") == "negative"]
        mag = [float(i["achieved_velocity_magnitude_mean_deg_s"]) for i in ok_vel]
        mag_err = [
            float(i["velocity_tracking_error_magnitude_deg_s"])
            for i in ok_vel
            if i.get("velocity_tracking_error_magnitude_deg_s") is not None
        ]
        pos_signed = [
            float(i["achieved_velocity_signed_mean_deg_s"])
            for i in pos
            if i.get("achieved_velocity_signed_mean_deg_s") is not None
        ]
        neg_signed = [
            float(i["achieved_velocity_signed_mean_deg_s"])
            for i in neg
            if i.get("achieved_velocity_signed_mean_deg_s") is not None
        ]
        all_signed = pos_signed + neg_signed
        combined = _envelope_base(
            items, amp=amp, speed=speed, row_kind="combined_magnitude", direction="combined"
        )
        combined.update(
            {
                "n_positive": len(pos),
                "n_negative": len(neg),
                "n_velocity_ok": len(ok_vel),
                "achieved_speed_magnitude_mean_deg_s": _mean(mag),
                "achieved_speed_magnitude_stdev_deg_s": _stdev(mag),
                "positive_achieved_velocity_mean_deg_s": _mean(pos_signed),
                "negative_achieved_velocity_mean_deg_s": _mean(neg_signed),
                "speed_magnitude_tracking_error_mean_deg_s": _mean(mag_err),
                "signed_directional_balance_mean_deg_s": _mean(all_signed),
                "notes": (
                    "internal motor angle only; achieved speed is mean(|v|) over "
                    "active-motion 0x92 windows. " + SIGNED_BALANCE_NOTE
                ),
            }
        )
        out.append(combined)
        for direction, subset, signed_vals in (
            ("positive", pos, pos_signed),
            ("negative", neg, neg_signed),
        ):
            if not subset:
                continue
            mags = [float(i["achieved_velocity_magnitude_mean_deg_s"]) for i in subset]
            mag_errs = [
                float(i["velocity_tracking_error_magnitude_deg_s"])
                for i in subset
                if i.get("velocity_tracking_error_magnitude_deg_s") is not None
            ]
            row = _envelope_base(
                subset, amp=amp, speed=speed, row_kind="direction", direction=direction
            )
            row.update(
                {
                    "n_positive": len(subset) if direction == "positive" else 0,
                    "n_negative": len(subset) if direction == "negative" else 0,
                    "n_velocity_ok": len(subset),
                    "achieved_velocity_signed_mean_deg_s": _mean(signed_vals),
                    "achieved_speed_magnitude_mean_deg_s": _mean(mags),
                    "achieved_speed_magnitude_stdev_deg_s": _stdev(mags),
                    "positive_achieved_velocity_mean_deg_s": (
                        _mean(signed_vals) if direction == "positive" else None
                    ),
                    "negative_achieved_velocity_mean_deg_s": (
                        _mean(signed_vals) if direction == "negative" else None
                    ),
                    "speed_magnitude_tracking_error_mean_deg_s": _mean(mag_errs),
                    "signed_directional_balance_mean_deg_s": None,
                    "notes": (
                        f"direction-stratified {direction} signed velocity; "
                        "internal motor angle only; not output-shaft speed"
                    ),
                }
            )
            out.append(row)
    return out


def _bound(
    *,
    name: str,
    unit: str,
    values: list[float],
    source_run_ids: list[str],
    method: str,
    quality_flag: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": name,
        "unit": unit,
        "available": bool(values),
        "n": len(values),
        "min": None if not values else min(values),
        "max": None if not values else max(values),
        "mean": None if not values else sum(values) / len(values),
        "source_run_ids": sorted(set(source_run_ids)),
        "method": method,
        "flag": PRELIMINARY,
        "quality_flag": quality_flag
        or ("ok" if values else "insufficient_active_motion_sampling"),
        "do_not_fabricate": not bool(values),
        "internal_motor_angle_only": True,
        "preliminary": True,
    }
    if extra:
        payload.update(extra)
    if not values:
        payload["available"] = False
    return payload


def mppi_bounds(runs: list[RunRecord], trials: list[dict[str, Any]]) -> dict[str, Any]:
    live = [r for r in runs if r.experiment in CAMPAIGN_TEST_TYPES and not r.dry_run]
    ids = [r.paths.name for r in live]
    delays = [t["motion_delay_s"] for t in trials if t.get("motion_delay_s") is not None]
    errors = [t["active_error_deg"] for t in trials if t.get("active_error_deg") is not None]
    ok_vel = [t for t in trials if _velocity_ok(t)]
    pos_vel = [
        float(t["achieved_velocity_signed_mean_deg_s"])
        for t in ok_vel
        if t.get("motion_direction") == "positive"
        and t.get("achieved_velocity_signed_mean_deg_s") is not None
    ]
    neg_vel = [
        float(t["achieved_velocity_signed_mean_deg_s"])
        for t in ok_vel
        if t.get("motion_direction") == "negative"
        and t.get("achieved_velocity_signed_mean_deg_s") is not None
    ]
    mag_vel = [float(t["achieved_velocity_magnitude_mean_deg_s"]) for t in ok_vel]
    mag_err = [
        float(t["velocity_tracking_error_magnitude_deg_s"])
        for t in ok_vel
        if t.get("velocity_tracking_error_magnitude_deg_s") is not None
    ]
    vel_run_ids = sorted({str(t.get("run_name")) for t in ok_vel if t.get("run_name")})
    acc = [
        t["peak_estimated_acceleration_dps2"]
        for t in trials
        if t.get("peak_estimated_acceleration_dps2") is not None
    ]
    relax = [
        t["relaxation_at_10s_deg"]
        for t in trials
        if t.get("relaxation_at_10s_deg") is not None
    ]
    pos_err = [
        float(t["active_error_deg"])
        for t in trials
        if t.get("active_error_deg") is not None and float(t.get("requested_delta_deg") or 0) > 0
    ]
    neg_err = [
        float(t["active_error_deg"])
        for t in trials
        if t.get("active_error_deg") is not None and float(t.get("requested_delta_deg") or 0) < 0
    ]
    asymmetry = []
    if pos_err and neg_err:
        asymmetry = [sum(pos_err) / len(pos_err) - sum(neg_err) / len(neg_err)]
    aborts = [1 for r in live if r.ok is False]
    vel_method = VELOCITY_ESTIMATION_METHOD
    return {
        "disclaimer": (
            "Preliminary internal-motor-angle bounds for later adaptive robust MPPI. "
            "Not torque, thermal, current, output-shaft, elbow-joint, or shoulder bounds."
        ),
        "can_opened": False,
        "velocity_aggregation_note": (
            "Velocity is directional (clockwise positive). Mixing positive and negative "
            "signed velocities into one combined average can cancel to near zero and is "
            "not a speed-performance metric. Speed summaries use magnitude and "
            "direction-stratified signed values from active-motion 0x92 windows only."
        ),
        "invalid_prior_signed_combined_achieved_velocity_dps": {
            "example_value": INVALID_PRIOR_SIGNED_COMBINED_DPS,
            "unit": "deg/s",
            "valid_as_speed_performance_metric": False,
            "valid_as_mppi_bound": False,
            "reason": (
                "The prior operating-envelope field Achieved vel. (deg/s) ≈ -0.0013 "
                "came from averaging signed velocities of opposite directions and "
                "must not be used as motor speed or as an MPPI bound."
            ),
        },
        "bounds": [
            _bound(
                name="internal_angle_delay_s",
                unit="s",
                values=delays,
                source_run_ids=ids,
                method="first |dangle|>=0.02 deg after 0xA8",
            ),
            _bound(
                name="active_command_error_deg",
                unit="deg",
                values=errors,
                source_run_ids=ids,
                method="settled_delta - requested_delta",
            ),
            _bound(
                name="achieved_velocity_signed_positive_dps",
                unit="deg/s",
                values=pos_vel,
                source_run_ids=vel_run_ids or ids,
                method=vel_method,
                extra={"direction": "positive", "clockwise_positive": True},
            ),
            _bound(
                name="achieved_velocity_signed_negative_dps",
                unit="deg/s",
                values=neg_vel,
                source_run_ids=vel_run_ids or ids,
                method=vel_method,
                extra={"direction": "negative", "clockwise_positive": True},
            ),
            _bound(
                name="achieved_speed_magnitude_dps",
                unit="deg/s",
                values=mag_vel,
                source_run_ids=vel_run_ids or ids,
                method=vel_method + "; mean(|v|) over valid active-motion windows",
            ),
            _bound(
                name="speed_magnitude_tracking_error_dps",
                unit="deg/s",
                values=mag_err,
                source_run_ids=vel_run_ids or ids,
                method="mean(|v|) - commanded_speed_dps; active-motion 0x92 only",
            ),
            _bound(
                name="acceleration_proxy_dps2",
                unit="deg/s^2",
                values=acc,
                source_run_ids=ids,
                method="finite difference of windowed velocity; estimated from 0x92",
            ),
            _bound(
                name="direction_asymmetry_deg",
                unit="deg",
                values=asymmetry,
                source_run_ids=ids,
                method="mean(pos active error) - mean(neg active error)",
            ),
            _bound(
                name="reversal_delay_s",
                unit="s",
                values=[
                    t["motion_delay_s"]
                    for t in trials
                    if t.get("test_type")
                    in (
                        "reversal_cycle",
                        TEST_EXTENDED_REVERSAL,
                        TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL,
                    )
                    and t.get("motion_delay_s") is not None
                ],
                source_run_ids=[i for i in ids if "reversal" in i],
                method="first-detectable-motion delay on reversal legs",
            ),
            _bound(
                name="stop_relaxation_deg",
                unit="deg",
                values=relax,
                source_run_ids=ids,
                method="angle at +10 s after 0x81 minus pre-stop settled",
            ),
            _bound(
                name="reliability_abort_count",
                unit="count",
                values=aborts if aborts else [0],
                source_run_ids=ids,
                method="count of live campaign runs with ok=false",
            ),
        ],
        "never_emitted": [
            "torque bounds",
            "thermal bounds",
            "current bounds",
            "output-shaft bounds",
            "combined signed achieved-speed bound (invalid; opposite directions cancel)",
        ],
    }


def attach_campaign(bundle: dict[str, Any], runs: list[RunRecord]) -> dict[str, Any]:
    trials = flatten_campaign_trials(runs)
    envelope = operating_envelope_table(trials)
    bundle["campaign_inventory"] = campaign_inventory(runs)
    bundle["campaign_trials"] = trials
    bundle["campaign_coverage"] = coverage_table(trials)
    bundle["campaign_accuracy"] = accuracy_table(trials)
    bundle["campaign_delay_rise_settle"] = delay_rise_settle_table(trials)
    bundle["operating_envelope"] = envelope
    bundle["validated_operating_envelope"] = envelope
    bundle["estimated_velocity_samples"] = estimated_velocity_sample_rows(trials)
    bundle["mppi_motor_bench_bounds"] = mppi_bounds(runs, trials)
    bundle["telemetry_loss_reliability"] = telemetry_loss_reliability_rows(runs)
    bundle["extended_motor_benchmark"] = extended_motor_benchmark_tables(runs, trials)
    return bundle


def telemetry_loss_reliability_rows(runs: list[RunRecord]) -> list[dict[str, Any]]:
    """Dedicated 0x92 reliability summary; not mixed into motor-performance tables."""

    rows: list[dict[str, Any]] = []
    for run in runs:
        tel = run.summary.get("telemetry_reliability") or {}
        if run.experiment != TEST_MOTION_TELEMETRY_LOSS and run.experiment not in _EXTENDED_TYPES:
            continue
        if not isinstance(tel, dict):
            tel = {}
        latency = tel.get("valid_reply_latency_s") or {}
        rows.append(
            {
                "date": run.paths.date,
                "run_name": run.paths.name,
                "test_type": run.experiment,
                "dry_run": run.dry_run,
                "ok": run.ok,
                "label": tel.get("label")
                or "internal motor-angle / CAN 0x92 telemetry reliability only",
                "performance_exclusion": tel.get("performance_exclusion")
                or PERFORMANCE_EXCLUSION_STATEMENT,
                "not_a_production_control_policy": True,
                "total_sample_attempts": tel.get("total_sample_attempts"),
                "valid_first_attempt_samples": tel.get("valid_first_attempt_samples"),
                "missed_valid_replies": tel.get("missed_valid_replies"),
                "loss_rate": tel.get("loss_rate"),
                "invalid_candidates": tel.get("invalid_candidates"),
                "host_echo_count": tel.get("host_echo_count"),
                "recovery_after_loss_events": tel.get("recovery_after_loss_events"),
                "maximum_consecutive_loss_streak": tel.get("maximum_consecutive_loss_streak"),
                "n_trials_with_degraded_telemetry": tel.get("n_trials_with_degraded_telemetry"),
                "loss_count_by_trial": tel.get("loss_count_by_trial") or {},
                "loss_count_by_phase": tel.get("loss_count_by_phase") or {},
                "loss_burst_histogram": tel.get("loss_burst_histogram") or {},
                "valid_reply_latency_n": (latency or {}).get("n") if isinstance(latency, dict) else None,
                "valid_reply_latency_min_s": (latency or {}).get("min_s") if isinstance(latency, dict) else None,
                "valid_reply_latency_max_s": (latency or {}).get("max_s") if isinstance(latency, dict) else None,
                "valid_reply_latency_mean_s": (latency or {}).get("mean_s") if isinstance(latency, dict) else None,
                "abort_reason": run.summary.get("abort_reason"),
            }
        )
    return rows


def _extended_bound(name: str, values: list[float], *, method: str, unit: str) -> dict[str, Any]:
    return {
        "name": name,
        "unit": unit,
        "available": bool(values),
        "n": len(values),
        "mean": None if not values else sum(values) / len(values),
        "min": None if not values else min(values),
        "max": None if not values else max(values),
        "method": method,
        "internal_motor_angle_only": True,
        "do_not_fabricate": not bool(values),
    }


def extended_motor_benchmark_tables(
    runs: list[RunRecord],
    trials: list[dict[str, Any]],
) -> dict[str, Any]:
    """Internal-angle metrics for the extended suite. Never fabricates values."""

    ext_runs = [r for r in runs if r.experiment in _EXTENDED_TYPES]
    ext_trials = [t for t in trials if t.get("test_type") in _EXTENDED_TYPES]
    increments = [
        float(t["settled_delta_deg"])
        for t in ext_trials
        if t.get("settled_delta_deg") is not None
    ]
    delays = [float(t["motion_delay_s"]) for t in ext_trials if t.get("motion_delay_s") is not None]
    speeds = [
        float(t["achieved_velocity_magnitude_mean_deg_s"])
        for t in ext_trials
        if t.get("achieved_velocity_magnitude_mean_deg_s") is not None
        and t.get("velocity_quality_flag") == VELOCITY_QUALITY_OK
    ]
    settle_err = [float(t["active_error_deg"]) for t in ext_trials if t.get("active_error_deg") is not None]
    pos_err = [
        float(t["active_error_deg"])
        for t in ext_trials
        if t.get("active_error_deg") is not None and float(t.get("requested_delta_deg") or 0) > 0
    ]
    neg_err = [
        float(t["active_error_deg"])
        for t in ext_trials
        if t.get("active_error_deg") is not None and float(t.get("requested_delta_deg") or 0) < 0
    ]
    reversal = [
        float(t["active_error_deg"])
        for t in ext_trials
        if t.get("test_type")
        in (TEST_EXTENDED_REVERSAL, TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL)
        and t.get("active_error_deg") is not None
    ]
    drift = [
        float(t["relaxation_at_10s_deg"])
        for t in ext_trials
        if t.get("relaxation_at_10s_deg") is not None
    ]
    directional = None
    if pos_err and neg_err:
        directional = (sum(pos_err) / len(pos_err)) - (sum(neg_err) / len(neg_err))
    reliability = telemetry_loss_reliability_rows(ext_runs)
    return {
        "disclaimer": (
            "INTERNAL MOTOR ANGLE ONLY. Finite-difference speed and delay use "
            "timestamped 0x92 samples when present. Unsupported claims are unavailable."
        ),
        "n_runs": len(ext_runs),
        "n_trials": len(ext_trials),
        "metrics": [
            _extended_bound(
                "internal_angle_increment_deg",
                increments,
                method="settled internal-angle delta from 0x92",
                unit="deg",
            ),
            _extended_bound(
                "internal_angle_delay_s",
                delays,
                method="first-detectable-motion delay when timestamps exist",
                unit="s",
            ),
            _extended_bound(
                "finite_difference_speed_magnitude_dps",
                speeds,
                method="active-motion windowed slope of timestamped 0x92",
                unit="deg/s",
            ),
            _extended_bound(
                "settling_final_error_deg",
                settle_err,
                method="settled_delta - requested_delta",
                unit="deg",
            ),
            {
                "name": "directional_comparison_deg",
                "unit": "deg",
                "available": directional is not None,
                "mean": directional,
                "n": 1 if directional is not None else 0,
                "method": "mean(pos active error) - mean(neg active error)",
                "internal_motor_angle_only": True,
                "do_not_fabricate": directional is None,
            },
            _extended_bound(
                "reversal_repeatability_error_deg",
                reversal,
                method="active error on extended reversal legs",
                unit="deg",
            ),
            _extended_bound(
                "post_stop_drift_deg",
                drift,
                method="angle at +10 s after 0x81 minus pre-stop settled",
                unit="deg",
            ),
        ],
        "telemetry_reliability": reliability,
        "unavailable": [
            {
                "name": name,
                "available": False,
                "reason": reason,
                "do_not_fabricate": True,
            }
            for name, reason in UNSUPPORTED_EXTENDED_METRICS
        ],
    }
