"""Read-only stdout summary of one completed run directory (no CAN, no writes)."""

from __future__ import annotations

import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

NOT_PRESENT = "not present"

_TELEMETRY_KEYS = (
    "total_sample_attempts",
    "valid_first_attempt_samples",
    "missed_valid_replies",
    "loss_rate",
    "recovery_after_loss_events",
    "current_consecutive_loss_streak",
    "maximum_consecutive_loss_streak",
    "loss_burst_histogram",
    "loss_count_by_trial",
    "loss_count_by_phase",
    "invalid_candidates",
    "host_echo_count",
    "n_trials_with_degraded_telemetry",
)

_TIMING_KEYS = (
    "started_at_utc",
    "finished_at_utc",
    "last_valid_0x92_monotonic_s",
    "time_since_last_valid_0x92_s",
    "timeout_duration_s",
    "t_command_monotonic_s",
    "t_stop_monotonic_s",
)

_CAN_KEYS = (
    "can_interface_startup",
    "can_interface",
    "can_interface_abort",
)

_SAMPLE_EVENTS = frozenset({"sample", "sample_valid", "sample_attempt"})
_VALID_EVENTS = frozenset({"sample", "sample_valid"})
_LOSS_EVENTS = frozenset({"sample_loss", "telemetry_loss_abort"})
_INVALID_EVENTS = frozenset({"invalid_candidate"})
_HOST_ECHO_EVENTS = frozenset({"host_query_echo"})

# Numeric CSV columns whose names justify the metric (no unit guessing).
_NUMERIC_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("internal_motor_angle_deg", ("angle_deg",)),
    ("commanded_speed_dps", ("command_speed_dps",)),
    ("reply_latency_s", ("reply_latency_s", "latency_s")),
    ("timeout_duration_s", ("timeout_duration_s", "duration_s")),
    ("motion_error_deg", ("active_error_deg", "motion_error_deg")),
    ("timestamp_monotonic_s", ("timestamp_monotonic_s",)),
    ("t_command_monotonic_s", ("t_command_monotonic_s",)),
    ("t_stop_monotonic_s", ("t_stop_monotonic_s",)),
)


class SummarizeRunError(Exception):
    """Run directory cannot be summarized (missing/invalid summary.json)."""


def summarize_run_directory(run_dir: Path) -> str:
    """Return a deterministic text report. Never writes, never opens CAN."""

    path = Path(run_dir)
    if not path.exists():
        raise SummarizeRunError(f"run directory does not exist: {path}")
    if not path.is_dir():
        raise SummarizeRunError(f"not a directory: {path}")
    summary_path = path / "summary.json"
    if not summary_path.is_file():
        raise SummarizeRunError(f"missing summary.json in {path}")
    summary = _load_summary(summary_path)
    raw_path = path / "raw.csv"
    lines: list[str] = []
    _emit_header(lines, path, summary_path, raw_path, summary)
    _emit_identity(lines, summary)
    _emit_timing(lines, summary)
    _emit_can(lines, summary)
    _emit_telemetry(lines, summary)
    _emit_derived_and_trials(lines, summary)
    if raw_path.is_file():
        _emit_csv(lines, raw_path)
    else:
        lines.append("raw.csv: not present")
        lines.append("csv_metrics: not present")
    lines.append("")
    return "\n".join(lines)


def _load_summary(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise SummarizeRunError(f"failed to read summary.json: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise SummarizeRunError(f"summary.json is not valid UTF-8 JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise SummarizeRunError("summary.json is not a JSON object")
    return payload


def _emit_header(
    lines: list[str],
    run_dir: Path,
    summary_path: Path,
    raw_path: Path,
    summary: Mapping[str, Any],
) -> None:
    lines.append("Acrobat run summary")
    lines.append(
        "INTERNAL MOTOR ANGLE ONLY — decoded from 0x92. "
        "Not output-shaft/joint angle, torque, power, efficiency, or braking."
    )
    lines.append(f"run_directory: {run_dir.resolve()}")
    lines.append("summary.json: present")
    lines.append("raw.csv: present" if raw_path.is_file() else "raw.csv: not present")
    lines.append(f"disclaimer: {_fmt(summary.get('disclaimer'))}")
    lines.append(f"dry_run: {_fmt(summary.get('dry_run'))}")


def _emit_identity(lines: list[str], summary: Mapping[str, Any]) -> None:
    test_type = summary["test_type"] if "test_type" in summary else summary.get("test_name")
    lines.append(f"test_type: {_fmt(test_type)}")
    lines.append(f"mode: {_fmt(summary.get('mode'))}")
    lines.append(f"run_id: {_fmt(summary.get('run_id'))}")
    lines.append(f"run_dir: {_fmt(summary.get('run_dir'))}")
    lines.append(f"ok: {_fmt(summary.get('ok'))}")
    lines.append(f"abort_reason: {_fmt(summary.get('abort_reason'))}")
    lines.append(f"failures: {_fmt_json(summary['failures']) if 'failures' in summary else NOT_PRESENT}")
    lines.append(f"planned_trials: {_fmt(summary.get('planned_trials'))}")
    lines.append(f"completed_trials: {_fmt(summary.get('completed_trials'))}")
    lines.append(f"predicted_travel_deg: {_fmt(summary.get('predicted_travel_deg'))}")
    lines.append(f"raw_schema_version: {_fmt(summary.get('raw_schema_version'))}")
    lines.append(f"git_commit: {_fmt(summary.get('git_commit'))}")
    lines.append(f"config_hash_sha256: {_fmt(summary.get('config_hash_sha256'))}")


def _emit_timing(lines: list[str], summary: Mapping[str, Any]) -> None:
    lines.append("timing:")
    for key in _TIMING_KEYS:
        lines.append(f"  {key}: {_fmt(summary[key]) if key in summary else NOT_PRESENT}")


def _emit_can(lines: list[str], summary: Mapping[str, Any]) -> None:
    lines.append("can:")
    for key in _CAN_KEYS:
        if key not in summary:
            lines.append(f"  {key}: {NOT_PRESENT}")
        else:
            lines.append(f"  {key}: {_fmt_json(summary[key])}")


def _emit_telemetry(lines: list[str], summary: Mapping[str, Any]) -> None:
    tel = summary.get("telemetry_reliability")
    if "telemetry_reliability" not in summary or tel is None:
        lines.append("telemetry_reliability: not present")
        for key in _TELEMETRY_KEYS:
            lines.append(f"  {key}: not present")
        return
    if not isinstance(tel, dict):
        lines.append("telemetry_reliability: not a JSON object")
        for key in _TELEMETRY_KEYS:
            lines.append(f"  {key}: not present")
        return
    lines.append("telemetry_reliability:")
    for key in _TELEMETRY_KEYS:
        if key not in tel:
            lines.append(f"  {key}: not present")
        else:
            lines.append(f"  {key}: {_fmt_json(tel[key]) if _is_nested(tel[key]) else _fmt(tel[key])}")


def _emit_derived_and_trials(lines: list[str], summary: Mapping[str, Any]) -> None:
    lines.append(f"derived: {_fmt_json(summary['derived']) if 'derived' in summary else NOT_PRESENT}")
    if "trials" not in summary:
        lines.append("trials: not present")
        return
    trials = summary["trials"]
    if not isinstance(trials, list):
        lines.append("trials: not a JSON array")
        return
    lines.append(f"trials_n: {len(trials)}")
    for index, trial in enumerate(trials):
        if not isinstance(trial, dict):
            lines.append(f"  trial[{index}]: not a JSON object")
            continue
        tid = _fmt(trial.get("trial_id"))
        delta = _fmt(trial.get("requested_delta_deg"))
        speed = _fmt(trial.get("command_speed_dps"))
        abort = _fmt(trial.get("abort_reason"))
        degraded = _fmt(trial.get("degraded_telemetry"))
        err = _fmt(trial.get("active_error_deg"))
        lines.append(
            f"  trial_id={tid} requested_delta_deg={delta} "
            f"command_speed_dps={speed} active_error_deg={err} "
            f"degraded_telemetry={degraded} abort_reason={abort}"
        )


def _emit_csv(lines: list[str], raw_path: Path) -> None:
    try:
        with raw_path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames or [])
            rows = [dict(row) for row in reader]
    except (OSError, csv.Error, UnicodeError) as exc:
        lines.append(f"raw.csv: present (failed to parse: {exc})")
        lines.append("csv_metrics: not present")
        return
    fields = set(fieldnames)
    lines.append("raw.csv: present")
    lines.append(f"csv.row_count: {len(rows)}")
    lines.append(f"csv.field_names: {', '.join(fieldnames) if fieldnames else NOT_PRESENT}")
    _emit_counts(lines, rows, fields, "trial_id", "csv.counts_by_trial")
    _emit_counts(lines, rows, fields, "phase", "csv.counts_by_phase")
    _emit_counts(lines, rows, fields, "event_type", "csv.counts_by_event_type")
    _emit_counts(lines, rows, fields, "command_hex", "csv.counts_by_command_hex")
    _emit_counts(lines, rows, fields, "quality_flag", "csv.counts_by_quality_flag")
    _emit_counts(lines, rows, fields, "stop_attempt_status", "csv.counts_by_stop_attempt_status")
    if "event_type" in fields:
        lines.append(f"csv.sample_rows: {_count_event(rows, _SAMPLE_EVENTS)}")
        lines.append(f"csv.valid_telemetry_rows: {_count_valid_telemetry(rows)}")
        lines.append(f"csv.timeout_loss_rows: {_count_event(rows, _LOSS_EVENTS)}")
        lines.append(f"csv.invalid_candidate_rows: {_count_event(rows, _INVALID_EVENTS)}")
        lines.append(f"csv.host_query_echo_rows: {_count_event(rows, _HOST_ECHO_EVENTS)}")
        _emit_loss_by(lines, rows, "trial_id", "csv.loss_counts_by_trial")
        _emit_loss_by(lines, rows, "phase", "csv.loss_counts_by_phase")
    else:
        lines.append("csv.sample_rows: not present")
        lines.append("csv.valid_telemetry_rows: not present")
        lines.append("csv.timeout_loss_rows: not present")
        lines.append("csv.invalid_candidate_rows: not present")
        lines.append("csv.host_query_echo_rows: not present")
        lines.append("csv.loss_counts_by_trial: not present")
        lines.append("csv.loss_counts_by_phase: not present")
    _emit_motion_conditions(lines, rows, fields)
    _emit_angle_stats(lines, rows, fields)
    _emit_voltage_stats(lines, rows, fields)
    _emit_latency_stats(lines, rows, fields)
    _emit_timeout_stats(lines, rows, fields)
    _emit_stop_stats(lines, rows, fields)
    for label, names in _NUMERIC_GROUPS:
        column = next((name for name in names if name in fields), None)
        if column is None:
            lines.append(f"csv.{label}: not present")
            continue
        values = _numeric_column(rows, column)
        lines.append(f"csv.{label}: {_fmt_stats(values)} (column={column})")


def _emit_counts(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    fields: set[str],
    column: str,
    label: str,
) -> None:
    if column not in fields:
        lines.append(f"{label}: not present")
        return
    counter: Counter[str] = Counter()
    for row in rows:
        value = (row.get(column) or "").strip()
        key = value if value else "(blank)"
        counter[key] += 1
    parts = [f"{key}={counter[key]}" for key in sorted(counter)]
    lines.append(f"{label}: {', '.join(parts) if parts else '(none)'}")


def _count_event(rows: Sequence[Mapping[str, str]], names: frozenset[str]) -> int:
    return sum(1 for row in rows if (row.get("event_type") or "").strip() in names)


def _count_valid_telemetry(rows: Sequence[Mapping[str, str]]) -> int:
    n = 0
    for row in rows:
        if (row.get("event_type") or "").strip() not in _VALID_EVENTS:
            continue
        if _parse_float(row.get("angle_deg")) is None:
            continue
        n += 1
    return n


def _emit_loss_by(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    column: str,
    label: str,
) -> None:
    counter: Counter[str] = Counter()
    for row in rows:
        if (row.get("event_type") or "").strip() not in _LOSS_EVENTS:
            continue
        value = (row.get(column) or "").strip() or "(blank)"
        counter[value] += 1
    if not counter:
        lines.append(f"{label}: (none)")
        return
    parts = [f"{key}={counter[key]}" for key in sorted(counter)]
    lines.append(f"{label}: {', '.join(parts)}")


def _emit_motion_conditions(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    fields: set[str],
) -> None:
    if "trial_id" not in fields:
        lines.append("csv.motion_conditions_by_trial: not present")
        return
    if "requested_delta_deg" not in fields and "command_speed_dps" not in fields:
        lines.append("csv.motion_conditions_by_trial: not present")
        return
    seen: dict[str, dict[str, str]] = {}
    for row in rows:
        tid = (row.get("trial_id") or "").strip() or "(blank)"
        if tid in seen:
            continue
        delta = _fmt(_parse_float(row.get("requested_delta_deg"))) if "requested_delta_deg" in fields else NOT_PRESENT
        speed = _fmt(_parse_float(row.get("command_speed_dps"))) if "command_speed_dps" in fields else NOT_PRESENT
        if delta == NOT_PRESENT and speed == NOT_PRESENT:
            if not (row.get("requested_delta_deg") or "").strip() and not (row.get("command_speed_dps") or "").strip():
                continue
        seen[tid] = {"delta": delta, "speed": speed}
    if not seen:
        lines.append("csv.motion_conditions_by_trial: not present")
        return
    lines.append("csv.motion_conditions_by_trial:")
    for tid in sorted(seen, key=_trial_sort_key):
        item = seen[tid]
        lines.append(
            f"  trial_id={tid} requested_delta_deg={item['delta']} "
            f"command_speed_dps={item['speed']}"
        )


def _emit_angle_stats(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    fields: set[str],
) -> None:
    if "angle_deg" not in fields:
        lines.append("csv.internal_motor_angle_min_deg: not present")
        lines.append("csv.internal_motor_angle_max_deg: not present")
        lines.append("csv.internal_motor_angle_net_change_deg: not present")
        return
    series: list[tuple[float | None, float]] = []
    for row in rows:
        angle = _parse_float(row.get("angle_deg"))
        if angle is None:
            continue
        t = _parse_float(row.get("timestamp_monotonic_s")) if "timestamp_monotonic_s" in fields else None
        series.append((t, angle))
    if not series:
        lines.append("csv.internal_motor_angle_min_deg: not present")
        lines.append("csv.internal_motor_angle_max_deg: not present")
        lines.append("csv.internal_motor_angle_net_change_deg: not present")
        return
    if all(item[0] is not None for item in series):
        series.sort(key=lambda item: float(item[0]))
    angles = [item[1] for item in series]
    lines.append(
        f"csv.internal_motor_angle_min_deg: {_fmt(min(angles))} "
        "(internal motor angle from 0x92; not output-shaft/joint angle)"
    )
    lines.append(
        f"csv.internal_motor_angle_max_deg: {_fmt(max(angles))} "
        "(internal motor angle from 0x92; not output-shaft/joint angle)"
    )
    if len(angles) < 2:
        lines.append("csv.internal_motor_angle_net_change_deg: not present")
    else:
        net = angles[-1] - angles[0]
        lines.append(
            f"csv.internal_motor_angle_net_change_deg: {_fmt(net)} "
            "(last minus first valid internal motor angle; not output-shaft/joint motion)"
        )


def _emit_voltage_stats(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    fields: set[str],
) -> None:
    if "state_voltage_v" not in fields:
        lines.append("csv.state_voltage_v: not present")
        return
    values = _numeric_column(rows, "state_voltage_v")
    if not values:
        lines.append("csv.state_voltage_v: not present")
        return
    lines.append(
        f"csv.state_voltage_v: min={_fmt(min(values))} mean={_fmt(statistics.fmean(values))} "
        f"max={_fmt(max(values))}"
    )


def _emit_latency_stats(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    fields: set[str],
) -> None:
    if "reply_latency_s" not in fields:
        lines.append("csv.reply_latency_s: not present")
        return
    values = _numeric_column(rows, "reply_latency_s")
    if not values:
        lines.append("csv.reply_latency_s: not present")
        return
    ordered = sorted(values)
    lines.append(
        f"csv.reply_latency_s: n={len(ordered)} min={_fmt(ordered[0])} "
        f"median={_fmt(statistics.median(ordered))} p95={_fmt(_p95(ordered))} "
        f"max={_fmt(ordered[-1])}"
    )


def _emit_timeout_stats(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    fields: set[str],
) -> None:
    if "timeout_duration_s" not in fields:
        lines.append("csv.timeout_duration_s: not present")
        return
    values = _numeric_column(rows, "timeout_duration_s")
    lines.append(f"csv.timeout_duration_s_count: {len(values)}")
    if not values:
        lines.append("csv.timeout_duration_s: not present")
        return
    counter: Counter[str] = Counter(_fmt(v) for v in values)
    dist = ", ".join(f"{key}={counter[key]}" for key in sorted(counter))
    lines.append(f"csv.timeout_duration_s_distribution: {dist}")
    lines.append(f"csv.timeout_duration_s: {_fmt_stats(values)}")


def _emit_stop_stats(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    fields: set[str],
) -> None:
    if "stop_issued" not in fields:
        lines.append("csv.stop_issued_count: not present")
    else:
        n = sum(1 for row in rows if _truthy(row.get("stop_issued")))
        lines.append(f"csv.stop_issued_count: {n}")
    if "stop_attempt_status" not in fields:
        lines.append("csv.stop_attempt_status_counts: not present")


def _numeric_column(rows: Sequence[Mapping[str, str]], column: str) -> list[float]:
    out: list[float] = []
    for row in rows:
        value = _parse_float(row.get(column))
        if value is not None:
            out.append(value)
    return out


def _fmt_stats(values: Sequence[float]) -> str:
    if not values:
        return NOT_PRESENT
    return (
        f"n={len(values)} min={_fmt(min(values))} mean={_fmt(statistics.fmean(values))} "
        f"median={_fmt(statistics.median(values))} max={_fmt(max(values))}"
    )


def _p95(ordered: Sequence[float]) -> float:
    n = len(ordered)
    idx = max(0, min(n - 1, math.ceil(0.95 * n) - 1))
    return float(ordered[idx])


def _parse_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _truthy(value: Any) -> bool:
    text = str(value or "").strip().lower()
    return text in {"1", "true", "yes", "y"}


def _trial_sort_key(tid: str) -> tuple[int, str | int]:
    try:
        return (0, int(tid))
    except ValueError:
        return (1, tid)


def _is_nested(value: Any) -> bool:
    return isinstance(value, (dict, list))


def _fmt(value: Any) -> str:
    if value is None:
        return NOT_PRESENT
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return format(value, ".10g")
    text = str(value)
    return text if text != "" else NOT_PRESENT


def _fmt_json(value: Any) -> str:
    if value is None:
        return NOT_PRESENT
    return json.dumps(value, sort_keys=True, default=str, ensure_ascii=True)
