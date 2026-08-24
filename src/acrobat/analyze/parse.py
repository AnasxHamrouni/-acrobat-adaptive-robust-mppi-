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
    rows = _load_csv(paths.csv_path, warnings)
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


def _load_csv(path: Path | None, warnings: list[str]) -> list[dict[str, str]]:
    if path is None:
        return []
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            return [dict(row) for row in reader]
    except OSError as exc:
        warnings.append(f"failed to read raw.csv: {exc}")
        return []
