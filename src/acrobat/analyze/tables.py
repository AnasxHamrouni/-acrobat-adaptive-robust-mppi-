"""Write derived CSV/JSON tables without modifying source runs."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Mapping, Sequence


def _scalar_rows(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Drop list/dict fields so CSV stays scalar (JSON tables keep full rows)."""

    out: list[dict[str, Any]] = []
    for row in rows:
        out.append({k: v for k, v in row.items() if not isinstance(v, (list, dict, tuple))})
    return out


def write_json(path: Path, payload: Mapping[str, Any] | Sequence[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def write_tables(output_dir: Path, bundle: Mapping[str, Any]) -> dict[str, Path]:
    """Write standard derived tables under ``output_dir/tables/``."""

    tables = output_dir / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    mapping = {
        "inventory": bundle.get("inventory") or [],
        "post_stop_drift": bundle.get("post_stop_drift") or [],
        "post_stop_drift_by_command": bundle.get("post_stop_drift_by_command") or [],
        "post_stop_drift_successful": bundle.get("post_stop_drift_successful") or [],
        "dataset_quality": bundle.get("dataset_quality") or [],
        "encoder_noise": bundle.get("encoder_noise") or [],
        "actuator_characterize": bundle.get("actuator_characterize") or [],
        "incremental_position": bundle.get("incremental_position") or [],
        "health_and_angle": bundle.get("health_and_angle") or [],
        "campaign_inventory": bundle.get("campaign_inventory") or [],
        "campaign_coverage": bundle.get("campaign_coverage") or [],
        "campaign_accuracy": bundle.get("campaign_accuracy") or [],
        "campaign_delay_rise_settle": bundle.get("campaign_delay_rise_settle") or [],
        "operating_envelope": bundle.get("operating_envelope") or [],
        "validated_operating_envelope": bundle.get("validated_operating_envelope")
        or bundle.get("operating_envelope")
        or [],
        "campaign_trials": bundle.get("campaign_trials") or [],
        "estimated_velocity_samples": bundle.get("estimated_velocity_samples") or [],
        "telemetry_loss_reliability": bundle.get("telemetry_loss_reliability") or [],
    }
    for name, rows in mapping.items():
        csv_path = tables / f"{name}.csv"
        json_path = tables / f"{name}.json"
        write_csv(csv_path, _scalar_rows(rows))
        write_json(json_path, rows)
        written[f"{name}_csv"] = csv_path
        written[f"{name}_json"] = json_path

    summary_path = tables / "analysis_summary.json"
    write_json(
        summary_path,
        {
            "disclaimer": bundle.get("disclaimer"),
            "counts_by_experiment": bundle.get("counts_by_experiment"),
            "live_run_count": bundle.get("live_run_count"),
            "dry_run_count": bundle.get("dry_run_count"),
            "parse_warning_count": bundle.get("parse_warning_count"),
        },
    )
    written["analysis_summary"] = summary_path
    return written
