"""Provenance manifests for offline benchmark reports."""

from __future__ import annotations

import hashlib
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from acrobat.analyze.models import RunPaths
from acrobat.analyze.tables import write_json


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def git_commit(cwd: Path | None = None) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=cwd,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def build_provenance(
    *,
    input_root: Path,
    output_dir: Path,
    runs: Iterable[RunPaths],
    include_dates: list[str] | None,
    formats: list[str],
    written_artifacts: Mapping[str, Path],
) -> dict[str, Any]:
    source_files: list[dict[str, Any]] = []
    for run in runs:
        for label, path in (
            ("summary", run.summary_path),
            ("metadata", run.metadata_path),
            ("csv", run.csv_path),
            ("config", run.config_path),
        ):
            if path is None or not path.is_file():
                continue
            source_files.append(
                {
                    "run": run.name,
                    "date": run.date,
                    "experiment": run.experiment,
                    "role": label,
                    "path": str(path),
                    "sha256": sha256_file(path),
                    "bytes": path.stat().st_size,
                }
            )

    artifacts: list[dict[str, Any]] = []
    for role, path in sorted(written_artifacts.items()):
        if not path.is_file():
            continue
        artifacts.append(
            {
                "role": role,
                "path": str(path),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
        )

    return {
        "created_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "tool": "acrobat-analyze-benchmarks",
        "offline": True,
        "can_opened": False,
        "raw_inputs_modified": False,
        "input_root": str(input_root.resolve()),
        "output_dir": str(output_dir.resolve()),
        "include_dates": include_dates,
        "formats": formats,
        "git_commit": git_commit(),
        "python": sys.version,
        "platform": platform.platform(),
        "source_files": source_files,
        "artifacts": artifacts,
        "measurement_disclaimer": (
            "Derived from INTERNAL MOTOR ANGLE characterization only; "
            "not external output-shaft accuracy."
        ),
    }


def write_provenance(output_dir: Path, payload: Mapping[str, Any]) -> Path:
    path = output_dir / "provenance.json"
    write_json(path, payload)
    return path
