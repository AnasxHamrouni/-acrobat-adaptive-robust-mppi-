"""Load a prior offline analysis report directory (tables only; no CAN)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from acrobat.analyze.metrics import DISCLAIMER, finalize_bundle


def _read_json_rows(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        return [dict(item) for item in payload if isinstance(item, dict)]
    return []


def _read_csv_rows(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        rows: list[dict[str, Any]] = []
        for row in csv.DictReader(handle):
            coerced: dict[str, Any] = {}
            for key, value in row.items():
                if value is None or value == "":
                    coerced[key] = None
                    continue
                if value in {"True", "False"}:
                    coerced[key] = value == "True"
                    continue
                try:
                    if any(ch in value for ch in (".", "e", "E")):
                        coerced[key] = float(value)
                    else:
                        coerced[key] = int(value)
                except ValueError:
                    coerced[key] = value
            rows.append(coerced)
        return rows


def _prefer_rows(tables: Path, name: str) -> list[dict[str, Any]]:
    json_rows = _read_json_rows(tables / f"{name}.json")
    if json_rows:
        return json_rows
    return _read_csv_rows(tables / f"{name}.csv")


def load_bundle_from_prior_report(prior_dir: Path) -> dict[str, Any]:
    """Rebuild an analysis bundle from a previous report's ``tables/`` directory.

    Does not open CAN or modify ``prior_dir``.
    """

    prior = Path(prior_dir)
    tables = prior / "tables"
    if not tables.is_dir():
        raise FileNotFoundError(f"Prior report tables directory not found: {tables}")

    summary: dict[str, Any] = {}
    summary_path = tables / "analysis_summary.json"
    if summary_path.is_file():
        payload = json.loads(summary_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            summary = payload

    bundle = {
        "disclaimer": summary.get("disclaimer") or DISCLAIMER,
        "inventory": _prefer_rows(tables, "inventory"),
        "counts_by_experiment": summary.get("counts_by_experiment") or {},
        "post_stop_drift": _prefer_rows(tables, "post_stop_drift"),
        "post_stop_drift_by_command": _prefer_rows(tables, "post_stop_drift_by_command"),
        "encoder_noise": _prefer_rows(tables, "encoder_noise"),
        "actuator_characterize": _prefer_rows(tables, "actuator_characterize"),
        "incremental_position": _prefer_rows(tables, "incremental_position"),
        "health_and_angle": _prefer_rows(tables, "health_and_angle"),
        "campaign_inventory": _prefer_rows(tables, "campaign_inventory"),
        "campaign_trials": _prefer_rows(tables, "campaign_trials"),
        "campaign_coverage": _prefer_rows(tables, "campaign_coverage"),
        "operating_envelope": _prefer_rows(tables, "operating_envelope"),
        "validated_operating_envelope": _prefer_rows(tables, "validated_operating_envelope")
        or _prefer_rows(tables, "operating_envelope"),
        "estimated_velocity_samples": _prefer_rows(tables, "estimated_velocity_samples"),
        "live_run_count": summary.get("live_run_count", 0),
        "dry_run_count": summary.get("dry_run_count", 0),
        "parse_warning_count": summary.get("parse_warning_count", 0),
        "prior_report_dir": str(prior.resolve()),
    }
    bounds_path = prior / "derived" / "mppi_motor_bench_bounds.json"
    if bounds_path.is_file():
        bounds_payload = json.loads(bounds_path.read_text(encoding="utf-8"))
        if isinstance(bounds_payload, dict):
            bundle["mppi_motor_bench_bounds"] = bounds_payload
    if not bundle["counts_by_experiment"] and bundle["inventory"]:
        counts: dict[str, int] = {}
        for row in bundle["inventory"]:
            exp = str(row.get("experiment") or "unknown")
            counts[exp] = counts.get(exp, 0) + 1
        bundle["counts_by_experiment"] = counts
    if not bundle["live_run_count"] and bundle["inventory"]:
        bundle["live_run_count"] = sum(1 for r in bundle["inventory"] if not r.get("dry_run"))
        bundle["dry_run_count"] = sum(1 for r in bundle["inventory"] if r.get("dry_run"))
    return finalize_bundle(bundle)
