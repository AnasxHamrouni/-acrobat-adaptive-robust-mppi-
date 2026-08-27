"""Read-only trial timeline for one run directory (no CAN, no writes)."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

from acrobat.campaign.schema import (
    EVENT_COMMAND,
    EVENT_SAMPLE,
    EVENT_SAMPLE_LOSS,
    EVENT_SAMPLE_VALID,
    EVENT_STOP,
    PHASE_ABORT_CLEANUP,
    RAW_SCHEMA_VERSION,
)

NOT_PRESENT = "not present"
ANGLE_LABEL = (
    "internal motor angle from 0x92 only; not output-shaft/joint angle"
)
_TIMELINE_FIELDS = (
    "timestamp_monotonic_s",
    "phase",
    "event_type",
    "quality_flag",
    "command_hex",
    "response_hex",
    "angle_deg",
    "reply_latency_s",
    "consecutive_loss_count",
    "total_loss_count",
    "rejection_reason",
)
_VALID_ANGLE_EVENTS = frozenset({EVENT_SAMPLE_VALID, EVENT_SAMPLE})
_LOSS_EVENTS = frozenset({EVENT_SAMPLE_LOSS})
_SAMPLE_WINDOW = 20


class InspectRunError(Exception):
    """Run directory cannot be inspected."""


def inspect_run_directory(run_dir: Path, *, trial_id: int = 6) -> str:
    """Return a deterministic trial timeline. Never writes, never opens CAN."""

    if int(trial_id) < 1:
        raise InspectRunError("--trial-id must be a positive integer")
    path = Path(run_dir)
    if not path.exists():
        raise InspectRunError(f"run directory does not exist: {path}")
    if not path.is_dir():
        raise InspectRunError(f"not a directory: {path}")
    summary_path = path / "summary.json"
    raw_path = path / "raw.csv"
    if not summary_path.is_file() and not raw_path.is_file():
        raise InspectRunError(f"missing summary.json and raw.csv in {path}")

    summary = _load_summary(summary_path) if summary_path.is_file() else None
    csv_error: str | None = None
    fieldnames: list[str] = []
    rows: list[dict[str, str]] = []
    if raw_path.is_file():
        try:
            fieldnames, rows = _load_csv(raw_path)
        except InspectRunError as exc:
            csv_error = str(exc)
    fields = set(fieldnames)
    trial_rows = _trial_rows(rows, trial_id) if rows else []
    indexed = list(enumerate(trial_rows))
    ordered = _order_rows(indexed, fields)

    t_a8, a8_row = _find_a8(ordered, fields)
    t_stop, stop_index, stop_row = _find_normal_stop(ordered, fields)
    lines: list[str] = []
    _emit_header(lines, path, summary_path, raw_path, summary, trial_id, csv_error)
    _emit_condition(lines, trial_rows, summary, trial_id, fields)
    _emit_timeline(lines, ordered, fields, t_a8, t_stop)
    _emit_anchors(lines, a8_row, stop_row, t_a8, t_stop, fields)
    _emit_counts(lines, trial_rows, fields)
    _emit_angle_windows(lines, ordered, fields, stop_index, t_a8, t_stop)
    _emit_missing_replies(lines, ordered, fields, t_a8, t_stop)
    _emit_abort_cleanup(lines, rows, summary, fields)
    lines.append("")
    return "\n".join(lines)


def _load_summary(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise InspectRunError(f"failed to read summary.json: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InspectRunError(f"summary.json is not valid UTF-8 JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise InspectRunError("summary.json is not a JSON object")
    return payload


def _load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames or [])
            rows = [dict(row) for row in reader]
    except (OSError, csv.Error, UnicodeError) as exc:
        raise InspectRunError(f"failed to read raw.csv: {exc}") from exc
    return fieldnames, rows


def _trial_rows(rows: Sequence[Mapping[str, str]], trial_id: int) -> list[dict[str, str]]:
    matched: list[dict[str, str]] = []
    for row in rows:
        parsed = _parse_int(row.get("trial_id"))
        if parsed == trial_id:
            matched.append(dict(row))
    return matched


def _order_rows(
    indexed: Sequence[tuple[int, Mapping[str, str]]],
    fields: set[str],
) -> list[tuple[int, Mapping[str, str]]]:
    def key(item: tuple[int, Mapping[str, str]]) -> tuple[int, float, int]:
        index, row = item
        t = _row_time(row, fields)
        if t is None:
            return (1, 0.0, index)
        return (0, t, index)

    return sorted(indexed, key=key)


def _emit_header(
    lines: list[str],
    run_dir: Path,
    summary_path: Path,
    raw_path: Path,
    summary: Mapping[str, Any] | None,
    trial_id: int,
    csv_error: str | None,
) -> None:
    lines.append("Acrobat run inspect")
    lines.append(
        "INTERNAL MOTOR ANGLE ONLY — decoded from 0x92. "
        "Not output-shaft/joint angle, torque, power, efficiency, or braking."
    )
    lines.append("read_only: true (no CAN, no writes, no plots, no PDFs)")
    lines.append(f"run_directory: {run_dir.resolve()}")
    lines.append("summary.json: present" if summary_path.is_file() else "summary.json: not present")
    if csv_error:
        lines.append(f"raw.csv: present ({csv_error})")
    elif raw_path.is_file():
        lines.append("raw.csv: present")
    else:
        lines.append("raw.csv: not present")
    schema = None
    if summary is not None and "raw_schema_version" in summary:
        schema = summary.get("raw_schema_version")
    lines.append(f"raw_schema_version: {_fmt(schema)}")
    lines.append(f"inspect_supports_raw_schema_version: {RAW_SCHEMA_VERSION}")
    test_type = None
    if summary is not None:
        test_type = summary["test_type"] if "test_type" in summary else summary.get("test_name")
    lines.append(f"test_type: {_fmt(test_type)}")
    lines.append(f"ok: {_fmt(summary.get('ok') if summary is not None else None)}")
    lines.append(f"abort_reason: {_fmt(summary.get('abort_reason') if summary is not None else None)}")
    lines.append(f"trial_id: {trial_id}")
    lines.append(f"angle_label: {ANGLE_LABEL}")


def _emit_condition(
    lines: list[str],
    trial_rows: Sequence[Mapping[str, str]],
    summary: Mapping[str, Any] | None,
    trial_id: int,
    fields: set[str],
) -> None:
    lines.append("trial_condition:")
    delta = _first_numeric(trial_rows, "requested_delta_deg", fields)
    speed = _first_numeric(trial_rows, "command_speed_dps", fields)
    if delta is None or speed is None:
        from_summary = _summary_trial(summary, trial_id)
        if from_summary is not None:
            if delta is None:
                delta = _parse_float(from_summary.get("requested_delta_deg"))
            if speed is None:
                speed = _parse_float(from_summary.get("command_speed_dps"))
    lines.append(f"  requested_delta_deg: {_fmt(delta)}")
    lines.append(f"  command_speed_dps: {_fmt(speed)}")
    if not trial_rows:
        lines.append("  csv_rows: not present")
    else:
        lines.append(f"  csv_rows: {len(trial_rows)}")


def _emit_timeline(
    lines: list[str],
    ordered: Sequence[tuple[int, Mapping[str, str]]],
    fields: set[str],
    t_a8: float | None,
    t_stop: float | None,
) -> None:
    lines.append("event_timeline:")
    if not ordered:
        lines.append("  (none)")
        return
    for _index, row in ordered:
        t = _row_time(row, fields)
        parts = [f"{name}={_cell(row, name, fields)}" for name in _TIMELINE_FIELDS]
        parts.append(f"dt_from_0xA8_s={_fmt_dt(t, t_a8)}")
        parts.append(f"dt_from_normal_0x81_s={_fmt_dt(t, t_stop)}")
        lines.append("  " + " ".join(parts))


def _emit_anchors(
    lines: list[str],
    a8_row: Mapping[str, str] | None,
    stop_row: Mapping[str, str] | None,
    t_a8: float | None,
    t_stop: float | None,
    fields: set[str],
) -> None:
    lines.append("relative_timing:")
    if a8_row is None:
        lines.append("  command_0xA8: not present")
    else:
        lines.append(
            f"  command_0xA8: timestamp_monotonic_s={_fmt(t_a8)} "
            f"phase={_cell(a8_row, 'phase', fields)} "
            f"command_hex={_cell(a8_row, 'command_hex', fields)}"
        )
    if stop_row is None:
        lines.append("  normal_0x81: not present")
        lines.append("  dt_0xA8_to_normal_0x81_s: not present")
    else:
        lines.append(
            f"  normal_0x81: timestamp_monotonic_s={_fmt(t_stop)} "
            f"phase={_cell(stop_row, 'phase', fields)} "
            f"command_hex={_cell(stop_row, 'command_hex', fields)} "
            f"stop_attempt_status={_cell(stop_row, 'stop_attempt_status', fields)}"
        )
        lines.append(f"  dt_0xA8_to_normal_0x81_s: {_fmt_dt(t_stop, t_a8)}")
    lines.append("  note: 0x81 is stop, not active hold or braking")


def _emit_counts(
    lines: list[str],
    trial_rows: Sequence[Mapping[str, str]],
    fields: set[str],
) -> None:
    lines.append("counts:")
    if not trial_rows:
        for label in ("by_phase", "by_event_type", "by_quality_flag", "by_rejection_reason"):
            lines.append(f"  {label}: not present")
        return
    _count_line(lines, trial_rows, fields, "phase", "by_phase")
    _count_line(lines, trial_rows, fields, "event_type", "by_event_type")
    _count_line(lines, trial_rows, fields, "quality_flag", "by_quality_flag")
    _count_line(lines, trial_rows, fields, "rejection_reason", "by_rejection_reason")


def _count_line(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    fields: set[str],
    column: str,
    label: str,
) -> None:
    if column not in fields:
        lines.append(f"  {label}: not present")
        return
    counter: Counter[str] = Counter()
    for row in rows:
        value = (row.get(column) or "").strip()
        counter[value if value else "(blank)"] += 1
    parts = [f"{key}={counter[key]}" for key in sorted(counter)]
    lines.append(f"  {label}: {', '.join(parts) if parts else '(none)'}")


def _emit_angle_windows(
    lines: list[str],
    ordered: Sequence[tuple[int, Mapping[str, str]]],
    fields: set[str],
    stop_index: int | None,
    t_a8: float | None,
    t_stop: float | None,
) -> None:
    lines.append("internal_motor_angle_windows:")
    lines.append(f"  label: {ANGLE_LABEL}")
    valid = _valid_angle_rows(ordered, fields)
    if stop_index is None:
        lines.append("  before_normal_stop: not present (no normal 0x81)")
        lines.append("  after_normal_stop: not present (no normal 0x81)")
        return
    before = [item for item in valid if item[0] < stop_index]
    after = [item for item in valid if item[0] > stop_index]
    _emit_angle_list(lines, "before_normal_stop", before[-_SAMPLE_WINDOW:], fields, t_a8, t_stop)
    _emit_angle_list(lines, "after_normal_stop", after[:_SAMPLE_WINDOW], fields, t_a8, t_stop)


def _emit_angle_list(
    lines: list[str],
    label: str,
    items: Sequence[tuple[int, Mapping[str, str]]],
    fields: set[str],
    t_a8: float | None,
    t_stop: float | None,
) -> None:
    lines.append(f"  {label}_n: {len(items)}")
    if not items:
        lines.append(f"  {label}: (none)")
        return
    lines.append(f"  {label}:")
    for seq, (_index, row) in enumerate(items, start=1):
        t = _row_time(row, fields)
        lines.append(
            f"    {seq}. timestamp_monotonic_s={_cell(row, 'timestamp_monotonic_s', fields)} "
            f"phase={_cell(row, 'phase', fields)} "
            f"angle_deg={_cell(row, 'angle_deg', fields)} "
            f"({ANGLE_LABEL}) "
            f"dt_from_0xA8_s={_fmt_dt(t, t_a8)} "
            f"dt_from_normal_0x81_s={_fmt_dt(t, t_stop)}"
        )


def _emit_missing_replies(
    lines: list[str],
    ordered: Sequence[tuple[int, Mapping[str, str]]],
    fields: set[str],
    t_a8: float | None,
    t_stop: float | None,
) -> None:
    lines.append("missing_replies:")
    losses = [
        item
        for item in ordered
        if (item[1].get("event_type") or "").strip() in _LOSS_EVENTS
    ]
    lines.append(f"  n: {len(losses)}")
    if not losses:
        lines.append("  (none)")
        return
    for seq, (_index, row) in enumerate(losses, start=1):
        t = _row_time(row, fields)
        lines.append(
            f"  {seq}. timestamp_monotonic_s={_cell(row, 'timestamp_monotonic_s', fields)} "
            f"timestamp_utc={_cell(row, 'timestamp_utc', fields)} "
            f"phase={_cell(row, 'phase', fields)} "
            f"event_type={_cell(row, 'event_type', fields)} "
            f"quality_flag={_cell(row, 'quality_flag', fields)} "
            f"timeout_duration_s={_cell(row, 'timeout_duration_s', fields)} "
            f"consecutive_loss_count={_cell(row, 'consecutive_loss_count', fields)} "
            f"total_loss_count={_cell(row, 'total_loss_count', fields)} "
            f"candidate_count={_cell(row, 'candidate_count', fields)} "
            f"rejection_reason={_cell(row, 'rejection_reason', fields)} "
            f"command_hex={_cell(row, 'command_hex', fields)} "
            f"response_hex={_cell(row, 'response_hex', fields)} "
            f"dt_from_0xA8_s={_fmt_dt(t, t_a8)} "
            f"dt_from_normal_0x81_s={_fmt_dt(t, t_stop)}"
        )


def _emit_abort_cleanup(
    lines: list[str],
    rows: Sequence[Mapping[str, str]],
    summary: Mapping[str, Any] | None,
    fields: set[str],
) -> None:
    lines.append("abort_cleanup:")
    csv_rows = [
        row
        for row in rows
        if (row.get("phase") or "").strip() == PHASE_ABORT_CLEANUP
    ]
    attempted = summary.get("final_cleanup_stop_attempted") if summary is not None else None
    if attempted is None and summary is not None:
        attempted = summary.get("stop_cleanup_attempted")
    succeeded = summary.get("final_cleanup_stop_succeeded") if summary is not None else None
    if succeeded is None and summary is not None:
        succeeded = summary.get("stop_cleanup_succeeded")
    failure = summary.get("final_cleanup_stop_failure") if summary is not None else None
    if failure is None and summary is not None:
        failure = summary.get("stop_cleanup_failure")
    issued = bool(csv_rows) or bool(attempted)
    if summary is None and not csv_rows:
        lines.append("  issued: not present")
    else:
        lines.append(f"  issued: {_fmt(issued)}")
    if not csv_rows:
        lines.append("  csv_event: not present")
    else:
        row = csv_rows[0]
        lines.append(
            f"  csv_event: timestamp_monotonic_s={_cell(row, 'timestamp_monotonic_s', fields)} "
            f"timestamp_utc={_cell(row, 'timestamp_utc', fields)} "
            f"trial_id={_cell(row, 'trial_id', fields)} "
            f"event_type={_cell(row, 'event_type', fields)} "
            f"command_hex={_cell(row, 'command_hex', fields)} "
            f"stop_attempt_status={_cell(row, 'stop_attempt_status', fields)} "
            f"quality_flag={_cell(row, 'quality_flag', fields)}"
        )
        if len(csv_rows) > 1:
            lines.append(f"  csv_event_count: {len(csv_rows)}")
    lines.append(f"  summary.final_cleanup_stop_attempted: {_fmt(attempted)}")
    lines.append(f"  summary.final_cleanup_stop_succeeded: {_fmt(succeeded)}")
    lines.append(f"  summary.final_cleanup_stop_failure: {_fmt(failure)}")
    if csv_rows:
        status = (csv_rows[0].get("stop_attempt_status") or "").strip().lower()
        if status == "sent":
            outcome = "succeeded"
        elif status in {"failed", "attempted"}:
            outcome = "failed" if status == "failed" else "attempted"
        else:
            outcome = NOT_PRESENT
        lines.append(f"  outcome: {outcome}")
    elif succeeded is True:
        lines.append("  outcome: succeeded")
    elif succeeded is False:
        lines.append("  outcome: failed")
    elif issued:
        lines.append("  outcome: not present")
    else:
        lines.append("  outcome: not issued")
    lines.append("  note: abort cleanup 0x81 is session-level and is not a normal per-trial stop")


def _valid_angle_rows(
    ordered: Sequence[tuple[int, Mapping[str, str]]],
    fields: set[str],
) -> list[tuple[int, Mapping[str, str]]]:
    if "angle_deg" not in fields:
        return []
    valid = [
        item
        for item in ordered
        if (item[1].get("event_type") or "").strip() in _VALID_ANGLE_EVENTS
        and _parse_float(item[1].get("angle_deg")) is not None
    ]
    if any((item[1].get("event_type") or "").strip() == EVENT_SAMPLE_VALID for item in valid):
        valid = [
            item
            for item in valid
            if (item[1].get("event_type") or "").strip() == EVENT_SAMPLE_VALID
        ]
    return valid


def _find_a8(
    ordered: Sequence[tuple[int, Mapping[str, str]]],
    fields: set[str],
) -> tuple[float | None, Mapping[str, str] | None]:
    for _index, row in ordered:
        if (row.get("event_type") or "").strip() == EVENT_COMMAND:
            return _row_time(row, fields), row
    for _index, row in ordered:
        hex_value = (row.get("command_hex") or "").replace(" ", "").upper()
        if hex_value.startswith("A8"):
            return _row_time(row, fields), row
    t_cmd: float | None = None
    for _index, row in ordered:
        if "t_command_monotonic_s" not in fields:
            break
        t_cmd = _parse_float(row.get("t_command_monotonic_s"))
        if t_cmd is not None:
            return t_cmd, None
    return None, None


def _find_normal_stop(
    ordered: Sequence[tuple[int, Mapping[str, str]]],
    fields: set[str],
) -> tuple[float | None, int | None, Mapping[str, str] | None]:
    for index, row in ordered:
        if (row.get("event_type") or "").strip() != EVENT_STOP:
            continue
        if (row.get("phase") or "").strip() == PHASE_ABORT_CLEANUP:
            continue
        return _row_time(row, fields), index, row
    return None, None, None


def _summary_trial(summary: Mapping[str, Any] | None, trial_id: int) -> dict[str, Any] | None:
    if summary is None or "trials" not in summary:
        return None
    trials = summary.get("trials")
    if not isinstance(trials, list):
        return None
    for item in trials:
        if not isinstance(item, dict):
            continue
        if _parse_int(item.get("trial_id")) == trial_id:
            return item
    return None


def _first_numeric(
    rows: Sequence[Mapping[str, str]],
    column: str,
    fields: set[str],
) -> float | None:
    if column not in fields:
        return None
    for row in rows:
        value = _parse_float(row.get(column))
        if value is not None:
            return value
    return None


def _row_time(row: Mapping[str, str], fields: set[str]) -> float | None:
    if "timestamp_monotonic_s" not in fields:
        return None
    return _parse_float(row.get("timestamp_monotonic_s"))


def _cell(row: Mapping[str, str], column: str, fields: set[str]) -> str:
    if column not in fields:
        return NOT_PRESENT
    return _fmt(row.get(column))


def _fmt_dt(event_t: float | None, origin_t: float | None) -> str:
    if event_t is None or origin_t is None:
        return NOT_PRESENT
    return _fmt(event_t - origin_t)


def _parse_int(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return None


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


def _fmt(value: Any) -> str:
    if value is None:
        return NOT_PRESENT
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return format(value, ".10g")
    text = str(value).strip()
    return text if text else NOT_PRESENT
