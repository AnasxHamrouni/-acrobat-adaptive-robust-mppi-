"""Load summary/metadata/CSV for discovered runs (read-only)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from acrobat.analyze.models import RunPaths, RunRecord


def load_run(paths: RunPaths) -> RunRecord:
    """Parse one run directory without modifying files."""

    warnings: list[str] = []
    summary = _load_json(paths.summary_path, warnings, "summary.json")
    metadata = _load_json(paths.metadata_path, warnings, "metadata.json")
    rows = _load_sample_rows(paths.csv_path, warnings)
    if paths.summary_path is None:
        warnings.append("missing summary.json")
    return RunRecord(
        paths=paths,
        summary=summary,
        metadata=metadata,
        csv_rows=rows,
        parse_warnings=warnings,
    )


def load_runs(paths_list: list[RunPaths]) -> list[RunRecord]:
    return [load_run(paths) for paths in paths_list]


def _load_json(
    path: Path | None, warnings: list[str], label: str
) -> dict[str, Any]:
    if path is None:
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        warnings.append(f"failed to parse {label}: {exc}")
        return {}
    if not isinstance(payload, dict):
        warnings.append(f"{label} is not a JSON object")
        return {}
    return payload


def _load_sample_rows(path: Path | None, warnings: list[str]) -> list[dict[str, str]]:
    """Load timestamped 0x92 samples from ``raw.csv`` or committed ``raw.json``.

    Live runs write CSV. Fixture CSVs are gitignored (``*.csv``), so tests ship
    the same rows as JSON. Analysis never modifies source files.
    """

    if path is None:
        return []
    suffix = path.suffix.lower()
    try:
        if suffix == ".json":
            payload = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(payload, list):
                warnings.append(f"{path.name} is not a JSON array of sample rows")
                return []
            rows: list[dict[str, str]] = []
            for item in payload:
                if not isinstance(item, dict):
                    continue
                rows.append(
                    {str(key): "" if value is None else str(value) for key, value in item.items()}
                )
            return rows
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            return [dict(row) for row in reader]
    except (OSError, json.JSONDecodeError, csv.Error) as exc:
        warnings.append(f"failed to read sample table {path.name}: {exc}")
        return []
