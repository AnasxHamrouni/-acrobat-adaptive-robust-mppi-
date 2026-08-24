"""Derived metrics from loaded run records (internal motor-angle only)."""

from __future__ import annotations

import statistics
from typing import Any

from acrobat.analyze.models import RunRecord


DISCLAIMER = (
    "INTERNAL MOTOR ANGLE ONLY — not output-shaft or Acrobat joint accuracy. "
    "MS12025 V3 multi-turn 0x92 uses signed little-endian DATA[1:7] at 0.01 deg/LSB; "
    "clockwise is positive. Motion uses incremental 0xA8 at 2.0 deg/s; stop is 0x81."
)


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
    """One row per live post-stop-drift run with settled delta and relaxation."""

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
        # Prefer +10 s drift vs pre-stop settled as net relaxation; fall back to last.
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
        rows.append(row)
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
        groups.setdefault(float(requested), []).append(row)

    out: list[dict[str, Any]] = []
    for requested in sorted(groups):
        items = groups[requested]
        settled = [r["pre_stop_settled_delta_deg"] for r in items if r.get("pre_stop_settled_delta_deg") is not None]
        errors = [r["move_error_deg"] for r in items if r.get("move_error_deg") is not None]
        relax = [
            r["post_stop_relaxation_deg"]
            for r in items
            if r.get("post_stop_relaxation_deg") is not None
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
            }
        )
    return out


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


def build_analysis_bundle(runs: list[RunRecord]) -> dict[str, Any]:
    inventory = build_inventory(runs)
    post_rows = post_stop_drift_table(runs)
    return {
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
