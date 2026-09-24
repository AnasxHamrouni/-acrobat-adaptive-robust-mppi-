"""Simulation run directories. Not coupled to CAN BenchConfig."""

from __future__ import annotations

import json
import platform
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

import yaml

from acrobat.exceptions import AcrobatError
from acrobat.runlog import CsvLogger, RunDirectory, utc_now_iso, write_json

DEFAULT_SIM_DATA_ROOT = "data/sim"


def create_sim_run_directory(
    test_name: str,
    *,
    data_root: str | Path = DEFAULT_SIM_DATA_ROOT,
    now: datetime | None = None,
) -> RunDirectory:
    """Create ``data/sim/YYYY-MM-DD/<test_name>_HHMMSS/``."""
    if not test_name.replace("_", "").replace("-", "").isalnum():
        raise AcrobatError(f"Invalid test_name {test_name!r}")
    stamp = now or datetime.now().astimezone()
    day = stamp.strftime("%Y-%m-%d")
    clock = stamp.strftime("%H%M%S")
    root = Path(data_root)
    if not root.is_absolute():
        root = Path.cwd() / root
    base = root / day / f"{test_name}_{clock}"
    path = base
    suffix = 1
    while path.exists():
        path = Path(f"{base}_{suffix}")
        suffix += 1
    path.mkdir(parents=True, exist_ok=False)
    return RunDirectory(path=path, test_name=test_name, started_at=stamp)


def write_sim_config_snapshot(run: RunDirectory, payload: Mapping[str, Any]) -> None:
    with run.config_snapshot_path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(dict(payload), handle, sort_keys=False, default_flow_style=False)


def sim_metadata(test_name: str, extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "test_name": test_name,
        "created_at_utc": utc_now_iso(),
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "python": sys.version,
        "git_commit": _git_commit(),
        "kind": "simulation",
    }
    if extra:
        metadata["extra"] = dict(extra)
    return metadata


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


__all__ = [
    "CsvLogger",
    "DEFAULT_SIM_DATA_ROOT",
    "RunDirectory",
    "create_sim_run_directory",
    "sim_metadata",
    "write_json",
    "write_sim_config_snapshot",
]
