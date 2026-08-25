"""Offline tables/bounds for pre-mount campaign runs (no CAN)."""

from __future__ import annotations

from typing import Any

from acrobat.analyze.models import RunRecord
from acrobat.campaign.schema import CAMPAIGN_TEST_TYPES

PRELIMINARY = "preliminary/internal-motor-angle only"


def campaign_inventory(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment not in CAMPAIGN_TEST_TYPES:
            continue
        s = run.summary
        planned = s.get("planned_trials")
        completed = s.get("completed_trials")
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
            }
        )
    return rows


def flatten_campaign_trials(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment not in CAMPAIGN_TEST_TYPES:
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
            row["run_name"] = run.paths.name
            row["date"] = run.paths.date
            row["test_type"] = run.experiment
            row["run_ok"] = run.ok
            rows.append(row)
    return rows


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


def operating_envelope_table(trials: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, Any], list[dict[str, Any]]] = {}
    for t in trials:
        amp = t.get("requested_delta_deg")
        speed = t.get("command_speed_dps")
        if amp is None or speed is None:
            continue
        groups.setdefault((abs(float(amp)), float(speed)), []).append(t)
    out = []
    for (amp, speed), items in sorted(groups.items()):
        errors = [i["active_error_deg"] for i in items if i.get("active_error_deg") is not None]
        delays = [i["motion_delay_s"] for i in items if i.get("motion_delay_s") is not None]
        vels = [
            i["achieved_mean_velocity_dps"]
            for i in items
            if i.get("achieved_mean_velocity_dps") is not None
        ]
        relax = [
            i.get("relaxation_at_10s_deg")
            for i in items
            if i.get("relaxation_at_10s_deg") is not None
        ]
        out.append(
            {
                "tested_amplitude_deg": amp,
                "tested_speed_dps": speed,
                "repetitions": len(items),
                "successful_n": len(items),
                "active_motion_error_mean_abs_deg": (
                    None if not errors else sum(abs(e) for e in errors) / len(errors)
                ),
                "delay_mean_s": None if not delays else sum(delays) / len(delays),
                "achieved_velocity_mean_dps": None if not vels else sum(vels) / len(vels),
                "post_stop_relaxation_mean_deg": None if not relax else sum(relax) / len(relax),
                "notes": "internal motor angle only; n from completed trials in this corpus",
            }
        )
    return out


def _bound(
    *,
    name: str,
    unit: str,
    values: list[float],
    source_run_ids: list[str],
    method: str,
) -> dict[str, Any]:
    if not values:
        return {
            "name": name,
            "unit": unit,
            "available": False,
            "n": 0,
            "min": None,
            "max": None,
            "mean": None,
            "source_run_ids": source_run_ids,
            "method": method,
            "flag": PRELIMINARY,
        }
    return {
        "name": name,
        "unit": unit,
        "available": True,
        "n": len(values),
        "min": min(values),
        "max": max(values),
        "mean": sum(values) / len(values),
        "source_run_ids": sorted(set(source_run_ids)),
        "method": method,
        "flag": PRELIMINARY,
    }


def mppi_bounds(runs: list[RunRecord], trials: list[dict[str, Any]]) -> dict[str, Any]:
    live = [r for r in runs if r.experiment in CAMPAIGN_TEST_TYPES and not r.dry_run]
    ids = [r.paths.name for r in live]
    delays = [t["motion_delay_s"] for t in trials if t.get("motion_delay_s") is not None]
    errors = [t["active_error_deg"] for t in trials if t.get("active_error_deg") is not None]
    vels = [
        t["achieved_mean_velocity_dps"]
        for t in trials
        if t.get("achieved_mean_velocity_dps") is not None
    ]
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
    return {
        "disclaimer": (
            "Preliminary internal-motor-angle bounds for later adaptive robust MPPI. "
            "Not torque, thermal, current, output-shaft, elbow-joint, or shoulder bounds."
        ),
        "can_opened": False,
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
                name="achieved_velocity_dps",
                unit="deg/s",
                values=vels,
                source_run_ids=ids,
                method="windowed OLS slope of 0x92 samples",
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
                    if t.get("test_type") == "reversal_cycle" and t.get("motion_delay_s") is not None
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
        ],
    }


def attach_campaign(bundle: dict[str, Any], runs: list[RunRecord]) -> dict[str, Any]:
    trials = flatten_campaign_trials(runs)
    bundle["campaign_inventory"] = campaign_inventory(runs)
    bundle["campaign_trials"] = trials
    bundle["campaign_coverage"] = coverage_table(trials)
    bundle["campaign_accuracy"] = accuracy_table(trials)
    bundle["campaign_delay_rise_settle"] = delay_rise_settle_table(trials)
    bundle["operating_envelope"] = operating_envelope_table(trials)
    bundle["mppi_motor_bench_bounds"] = mppi_bounds(runs, trials)
    return bundle
