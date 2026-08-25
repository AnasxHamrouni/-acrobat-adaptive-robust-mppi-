"""Derived metrics for offline motor-angle benchmark analysis."""

from __future__ import annotations

import statistics
from typing import Any

from acrobat.analyze.models import RunRecord
from acrobat.analyze.premount import attach_campaign


DISCLAIMER = (
    "All reported angles are internal motor angles decoded from 0x92. "
    "These results do not establish output-shaft or Acrobat joint accuracy."
)

SCOPE_STATEMENT = DISCLAIMER

REPORT_TITLE = "Acrobat MS12025 V3 Motor Bench Characterization"
REPORT_SUBTITLE = (
    "Internal motor-angle behavior during incremental commands and post-stop relaxation"
)

INTERPRETATION_FOR_CONTROL = (
    "0xA8 can be used as the tested low-speed incremental motion primitive for "
    "internal motor-angle experiments. After 0x81, subsequent control must assume "
    "that the observed angle can relax from the pre-stop settled value; use a "
    "validated active-hold command or closed-loop correction if position retention "
    "is required."
)

LIMITATIONS_BULLETS = (
    "internal motor angle only",
    "n=1 for each drift command",
    "no external output-shaft or joint reference",
    "no load/torque/current/temperature measurement",
    "no validated active-hold mode",
    "one completed six-step characterization run only",
)


def retained_increment_deg(
    settled_increment_deg: float | None, relaxation_deg: float | None
) -> float | None:
    """retained_increment = settled_increment + relaxation."""

    if settled_increment_deg is None or relaxation_deg is None:
        return None
    return float(settled_increment_deg) + float(relaxation_deg)


def retained_fraction(
    retained_increment: float | None, requested_increment_deg: float | None
) -> float | None:
    """retained_fraction = retained_increment / requested_increment."""

    if retained_increment is None or requested_increment_deg is None:
        return None
    if abs(float(requested_increment_deg)) < 1e-15:
        return None
    return float(retained_increment) / float(requested_increment_deg)


def enrich_post_stop_row(row: dict[str, Any]) -> dict[str, Any]:
    """Add retained_increment_deg and retained_fraction to one post-stop row."""

    out = dict(row)
    settled = _float(out.get("pre_stop_settled_delta_deg"))
    relax = _float(out.get("post_stop_relaxation_deg"))
    requested = _float(out.get("requested_delta_deg"))
    retained = retained_increment_deg(settled, relax)
    fraction = retained_fraction(retained, requested)
    out["retained_increment_deg"] = retained
    out["retained_fraction"] = fraction
    out["retained_fraction_pct"] = None if fraction is None else round(100.0 * fraction)
    return out


def build_inventory(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        rows.append(
            {
                "date": run.paths.date,
                "run_name": run.paths.name,
                "experiment": run.experiment,
                "path": str(run.paths.path),
                "dry_run": run.dry_run,
                "ok": run.ok,
                "has_summary": run.paths.summary_path is not None,
                "has_csv": run.paths.csv_path is not None,
                "warnings": "; ".join(run.parse_warnings),
                "git_commit": run.metadata.get("git_commit")
                or run.summary.get("git_commit"),
            }
        )
    return rows


def post_stop_drift_table(runs: list[RunRecord]) -> list[dict[str, Any]]:
    """One row per post-stop-drift run with settled delta, relaxation, and retention."""

    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment != "post_stop_drift":
            continue
        s = run.summary
        if not s:
            continue
        requested = _float(s.get("requested_delta_deg", s.get("delta_deg")))
        pre_settled_delta = _float(s.get("pre_stop_settled_delta_deg"))
        move_error = _float(s.get("move_error_deg"))
        drifts = s.get("drift_vs_pre_stop_deg") or {}
        relaxation = None
        if isinstance(drifts, dict) and drifts:
            if "10" in drifts:
                relaxation = _float(drifts["10"])
            else:
                last_key = sorted(drifts.keys(), key=_offset_key)[-1]
                relaxation = _float(drifts[last_key])
        row = {
            "date": run.paths.date,
            "run_name": run.paths.name,
            "dry_run": run.dry_run,
            "ok": run.ok,
            "range_level": s.get("range_level", "baseline"),
            "extended_range": bool(s.get("extended_range", False)),
            "requested_delta_deg": requested,
            "speed_dps": _float(s.get("speed_dps")),
            "command_hex": s.get("command_hex"),
            "start_angle_deg": _float(s.get("start_angle_deg")),
            "pre_stop_settled_angle_deg": _float(s.get("pre_stop_settled_angle_deg")),
            "pre_stop_settled_delta_deg": pre_settled_delta,
            "move_error_deg": move_error,
            "post_stop_relaxation_deg": relaxation,
            "stop_sent": s.get("stop_sent"),
            "preflight_voltage_v": _float(s.get("preflight_voltage_v")),
            "final_voltage_v": _float(s.get("final_voltage_v")),
            "abort_reason": s.get("abort_reason"),
        }
        if isinstance(drifts, dict):
            for key, value in drifts.items():
                row[f"drift_vs_pre_stop_t{key}_deg"] = _float(value)
        rows.append(enrich_post_stop_row(row))
    return rows


def post_stop_drift_by_command(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate live successful post-stop rows by requested delta."""

    groups: dict[float, list[dict[str, Any]]] = {}
    for row in rows:
        if row.get("dry_run") or row.get("ok") is False:
            continue
        requested = row.get("requested_delta_deg")
        if requested is None:
            continue
        groups.setdefault(float(requested), []).append(enrich_post_stop_row(row))

    out: list[dict[str, Any]] = []
    for requested in sorted(groups):
        items = groups[requested]
        settled = [
            r["pre_stop_settled_delta_deg"]
            for r in items
            if r.get("pre_stop_settled_delta_deg") is not None
        ]
        errors = [r["move_error_deg"] for r in items if r.get("move_error_deg") is not None]
        relax = [
            r["post_stop_relaxation_deg"]
            for r in items
            if r.get("post_stop_relaxation_deg") is not None
        ]
        retained = [
            r["retained_increment_deg"]
            for r in items
            if r.get("retained_increment_deg") is not None
        ]
        fractions = [
            r["retained_fraction"] for r in items if r.get("retained_fraction") is not None
        ]
        out.append(
            {
                "requested_delta_deg": requested,
                "n": len(items),
                "settled_delta_mean_deg": _mean(settled),
                "settled_delta_stdev_deg": _stdev(settled),
                "move_error_mean_deg": _mean(errors),
                "move_error_mean_abs_deg": _mean([abs(v) for v in errors]),
                "relaxation_mean_deg": _mean(relax),
                "relaxation_stdev_deg": _stdev(relax),
                "relaxation_mean_abs_deg": _mean([abs(v) for v in relax]),
                "retained_increment_mean_deg": _mean(retained),
                "retained_fraction_mean": _mean(fractions),
                "retained_fraction_pct_mean": (
                    None if not fractions else round(100.0 * float(_mean(fractions) or 0.0))
                ),
            }
        )
    return out


def successful_post_stop_results_table(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Table 2 rows: successful post-stop-drift with retention metrics."""

    out: list[dict[str, Any]] = []
    for row in rows:
        if row.get("dry_run") or row.get("ok") is not True:
            continue
        enriched = enrich_post_stop_row(row)
        out.append(
            {
                "requested_delta_deg": enriched.get("requested_delta_deg"),
                "settled_increment_deg": enriched.get("pre_stop_settled_delta_deg"),
                "command_error_deg": enriched.get("move_error_deg"),
                "relaxation_at_10s_deg": enriched.get("post_stop_relaxation_deg"),
                "retained_increment_deg": enriched.get("retained_increment_deg"),
                "retained_fraction": enriched.get("retained_fraction"),
                "retained_fraction_pct": enriched.get("retained_fraction_pct"),
                "n": 1,
                "run_name": enriched.get("run_name"),
                "date": enriched.get("date"),
            }
        )
    out.sort(key=lambda r: (r.get("requested_delta_deg") is None, r.get("requested_delta_deg")))
    return out


def dataset_quality_table(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    """Table 3: counts, exclusions, and abort reasons."""

    rows: list[dict[str, Any]] = []
    counts = bundle.get("counts_by_experiment") or {}
    for name in sorted(counts):
        rows.append(
            {
                "category": "experiment_count",
                "item": name,
                "n": counts[name],
                "status": "included",
                "reason": "",
            }
        )
    rows.append(
        {
            "category": "dataset",
            "item": "live_runs",
            "n": bundle.get("live_run_count", 0),
            "status": "included",
            "reason": "",
        }
    )
    rows.append(
        {
            "category": "dataset",
            "item": "dry_runs",
            "n": bundle.get("dry_run_count", 0),
            "status": "included" if bundle.get("dry_run_count") else "none",
            "reason": "",
        }
    )
    rows.append(
        {
            "category": "dataset",
            "item": "parse_warnings",
            "n": bundle.get("parse_warning_count", 0),
            "status": "none" if not bundle.get("parse_warning_count") else "warning",
            "reason": "",
        }
    )

    for row in bundle.get("post_stop_drift") or []:
        if row.get("ok") is True:
            continue
        rows.append(
            {
                "category": "exclusion",
                "item": f"post_stop_drift/{row.get('run_name')}",
                "n": 1,
                "status": "excluded",
                "reason": row.get("abort_reason") or "aborted",
            }
        )

    for row in bundle.get("actuator_characterize") or []:
        ok = row.get("ok")
        reason = row.get("abort_reason") or ""
        if ok is True:
            continue
        status = "excluded"
        if reason == "operator_did_not_confirm":
            label = "not operator-confirmed"
        elif reason and "81 00 00 00 00 00 00 00" in str(reason):
            label = "unexpected 0x81 frame"
        else:
            label = reason or "incomplete"
        rows.append(
            {
                "category": "exclusion",
                "item": f"actuator_characterize/{row.get('run_name')}",
                "n": 1,
                "status": status,
                "reason": label if not reason else f"{label}: {reason}" if label != reason else reason,
            }
        )
    return rows


def encoder_noise_table(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment != "encoder_noise":
            continue
        s = run.summary
        corrected = s.get("corrected") if isinstance(s.get("corrected"), dict) else {}
        rows.append(
            {
                "date": run.paths.date,
                "run_name": run.paths.name,
                "dry_run": run.dry_run,
                "ok": run.ok,
                "samples_requested": s.get("samples_requested"),
                "samples_recorded": s.get("samples_recorded"),
                "interval_s": s.get("interval_s"),
                "corrected_mean": corrected.get("mean"),
                "corrected_stdev": corrected.get("stdev"),
                "corrected_min": corrected.get("min"),
                "corrected_max": corrected.get("max"),
                "corrected_unique": corrected.get("unique"),
                "precheck_voltage_v": s.get("precheck_voltage_v"),
                "precheck_error_byte": s.get("precheck_error_byte"),
            }
        )
    return rows


def characterize_table(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment != "actuator_characterize":
            continue
        s = run.summary
        rows.append(
            {
                "date": run.paths.date,
                "run_name": run.paths.name,
                "dry_run": run.dry_run,
                "ok": s.get("ok"),
                "mode": s.get("mode"),
                "planned_steps": s.get("planned_steps"),
                "completed_steps": s.get("completed_steps"),
                "aborted_steps": s.get("aborted_steps"),
                "abort_reason": s.get("abort_reason"),
                "asymmetry_plus_minus_0_25": s.get("asymmetry_plus_minus_0_25"),
                "net_final_angle_drift_deg": s.get("net_final_angle_drift_deg"),
                "command_error_mean_abs": (
                    (s.get("command_error_deg") or {}).get("mean_abs")
                    if isinstance(s.get("command_error_deg"), dict)
                    else None
                ),
                "command_error_max_abs": (
                    (s.get("command_error_deg") or {}).get("max_abs")
                    if isinstance(s.get("command_error_deg"), dict)
                    else None
                ),
            }
        )
    return rows


def incremental_table(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment != "incremental_position":
            continue
        s = run.summary
        rows.append(
            {
                "date": run.paths.date,
                "run_name": run.paths.name,
                "dry_run": run.dry_run,
                "ok": run.ok,
                "delta_deg": s.get("delta_deg"),
                "speed_dps": s.get("speed_dps"),
                "command_hex": s.get("command_hex"),
                "angle_before_deg": s.get("angle_before_deg"),
                "settled_delta_deg": s.get("settled_delta_deg"),
                "preflight_voltage_v": s.get("preflight_voltage_v"),
                "postflight_voltage_v": s.get("postflight_voltage_v"),
                "failures": "; ".join(s.get("failures") or []),
            }
        )
    return rows


def health_angle_table(runs: list[RunRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for run in runs:
        if run.experiment not in {"health_check", "angle_read"}:
            continue
        s = run.summary
        rows.append(
            {
                "date": run.paths.date,
                "run_name": run.paths.name,
                "experiment": run.experiment,
                "dry_run": run.dry_run,
                "ok": run.ok,
                "failures": "; ".join(s.get("failures") or []),
                "voltage_v": s.get("voltage_v") or s.get("state1_voltage_v"),
                "error_byte": s.get("error_byte") or s.get("state1_error_byte"),
                "angle_deg": s.get("angle_deg") or s.get("multi_turn_angle_deg"),
            }
        )
    return rows


def finalize_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Ensure derived retention tables and quality summary exist on a bundle."""

    out = dict(bundle)
    out["disclaimer"] = out.get("disclaimer") or DISCLAIMER
    post_rows = [enrich_post_stop_row(r) for r in (out.get("post_stop_drift") or [])]
    out["post_stop_drift"] = post_rows
    out["post_stop_drift_by_command"] = post_stop_drift_by_command(post_rows)
    out["post_stop_drift_successful"] = successful_post_stop_results_table(post_rows)
    out["dataset_quality"] = dataset_quality_table(out)
    return out


def build_analysis_bundle(runs: list[RunRecord]) -> dict[str, Any]:
    inventory = build_inventory(runs)
    post_rows = post_stop_drift_table(runs)
    base = {
        "disclaimer": DISCLAIMER,
        "inventory": inventory,
        "counts_by_experiment": _counts(runs),
        "post_stop_drift": post_rows,
        "post_stop_drift_by_command": post_stop_drift_by_command(post_rows),
        "encoder_noise": encoder_noise_table(runs),
        "actuator_characterize": characterize_table(runs),
        "incremental_position": incremental_table(runs),
        "health_and_angle": health_angle_table(runs),
        "live_run_count": sum(1 for r in runs if not r.dry_run),
        "dry_run_count": sum(1 for r in runs if r.dry_run),
        "parse_warning_count": sum(len(r.parse_warnings) for r in runs),
    }
    return attach_campaign(finalize_bundle(base), runs)


def _counts(runs: list[RunRecord]) -> dict[str, int]:
    out: dict[str, int] = {}
    for run in runs:
        out[run.experiment] = out.get(run.experiment, 0) + 1
    return out


def _float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _mean(values: list[float]) -> float | None:
    return statistics.mean(values) if values else None


def _stdev(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    return statistics.stdev(values)


def _offset_key(key: str) -> float:
    try:
        return float(key)
    except ValueError:
        return 0.0
