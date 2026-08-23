"""Run-directory helpers: CSV logs, metadata, config snapshot, summary JSON."""

from __future__ import annotations

import csv
import json
import platform
import socket
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import yaml

from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError

ISO_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().strftime(ISO_FORMAT)


@dataclass
class RunDirectory:
    """On-disk location for one experiment run."""

    path: Path
    test_name: str
    started_at: datetime

    @property
    def csv_path(self) -> Path:
        return self.path / "raw.csv"

    @property
    def metadata_path(self) -> Path:
        return self.path / "metadata.json"

    @property
    def config_snapshot_path(self) -> Path:
        return self.path / "config_snapshot.yaml"

    @property
    def summary_path(self) -> Path:
        return self.path / "summary.json"


def create_run_directory(
    config: BenchConfig,
    test_name: str,
    *,
    now: datetime | None = None,
) -> RunDirectory:
    """Create ``data/YYYY-MM-DD/<test_name>_<HHMMSS>/``, adding a suffix on clash."""

    if not test_name.replace("_", "").replace("-", "").isalnum():
        raise AcrobatError(f"Invalid test_name {test_name!r}")
    stamp = now or datetime.now().astimezone()
    day = stamp.strftime("%Y-%m-%d")
    clock = stamp.strftime("%H%M%S")
    root = Path(config.logging.data_root)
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


def write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_config_snapshot(run: RunDirectory, config: BenchConfig) -> None:
    """Copy the original YAML mapping into the run directory."""

    with run.config_snapshot_path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(
            config.raw,
            handle,
            sort_keys=False,
            default_flow_style=False,
        )


def collect_metadata(
    config: BenchConfig,
    *,
    test_name: str,
    dry_run: bool,
    armed: bool,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a metadata dict: host, Python, git, motor IDs, flags."""

    metadata: dict[str, Any] = {
        "test_name": test_name,
        "created_at_utc": utc_now_iso(),
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "python": sys.version,
        "git_commit": _git_commit(),
        "dry_run": dry_run,
        "armed": armed,
        "motor": {
            "name": config.motor.name,
            "node_id": config.motor.node_id,
            "command_id": config.motor.command_id,
            "command_id_hex": f"0x{config.motor.command_id:03X}",
            "response_id": config.motor.response_id,
            "response_id_hex": f"0x{config.motor.response_id:03X}",
            "encoder_resolution": config.motor.encoder_resolution,
        },
        "can": {
            "interface": config.can.interface,
            "channel": config.can.channel,
            "bitrate": config.can.bitrate,
        },
        "config_source": str(config.source_path) if config.source_path else None,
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


class CsvLogger:
    """Append-only CSV writer for raw samples."""

    def __init__(self, path: Path, fieldnames: Sequence[str]) -> None:
        self.path = path
        self.fieldnames = list(fieldnames)
        self._handle = path.open("w", encoding="utf-8", newline="")
        self._writer = csv.DictWriter(self._handle, fieldnames=self.fieldnames)
        self._writer.writeheader()
        self.rows = 0

    def write(self, row: Mapping[str, Any]) -> None:
        self._writer.writerow({key: row.get(key, "") for key in self.fieldnames})
        self.rows += 1
        self._handle.flush()

    def close(self) -> None:
        self._handle.close()

    def __enter__(self) -> CsvLogger:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
