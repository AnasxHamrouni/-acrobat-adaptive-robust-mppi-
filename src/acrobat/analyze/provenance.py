"""Provenance manifests for offline benchmark reports."""

from __future__ import annotations

import hashlib
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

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


def git_dirty(cwd: Path | None = None) -> bool | None:
    try:
        out = subprocess.check_output(
            ["git", "status", "--porcelain"],
            cwd=cwd,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return bool(out.strip())


def package_versions() -> dict[str, str]:
    # Do not list live CAN transport package names here; analysis stays offline.
    names = ("acrobat-bench", "matplotlib", "PyYAML", "pytest")
    out: dict[str, str] = {}
    for name in names:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return out


def build_provenance(
    *,
    input_root: Path | None,
    output_dir: Path,
    runs: Iterable[RunPaths] | None,
    include_dates: list[str] | None,
    formats: list[str],
    written_artifacts: Mapping[str, Path],
    analysis_command: Sequence[str] | None = None,
    prior_report_dir: Path | None = None,
    report_style: str = "high_fidelity",
    extra_source_files: Sequence[Path] | None = None,
) -> dict[str, Any]:
    source_files: list[dict[str, Any]] = []
    if runs is not None:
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

    if extra_source_files:
        for path in extra_source_files:
            if not path.is_file():
                continue
            source_files.append(
                {
                    "run": None,
                    "date": None,
                    "experiment": None,
                    "role": "prior_artifact",
                    "path": str(path.resolve()),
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
        "analysis_command": list(analysis_command) if analysis_command else None,
        "report_style": report_style,
        "offline": True,
        "can_opened": False,
        "raw_inputs_modified": False,
        "input_root": None if input_root is None else str(Path(input_root).resolve()),
        "prior_report_dir": (
            None if prior_report_dir is None else str(Path(prior_report_dir).resolve())
        ),
        "output_dir": str(Path(output_dir).resolve()),
        "include_dates": include_dates,
        "formats": formats,
        "git_commit": git_commit(),
        "git_dirty": git_dirty(),
        "python": sys.version,
        "platform": platform.platform(),
        "package_versions": package_versions(),
        "source_files": source_files,
        "artifacts": artifacts,
        "measurement_disclaimer": (
            "All reported angles are internal motor angles decoded from 0x92. "
            "These results do not establish output-shaft or Acrobat joint accuracy."
        ),
    }


def write_provenance(output_dir: Path, payload: Mapping[str, Any]) -> Path:
    path = output_dir / "provenance.json"
    write_json(path, payload)
    return path
