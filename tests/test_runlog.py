"""Run-directory naming tests."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from acrobat.config import load_config
from acrobat.runlog import create_run_directory

ROOT = Path(__file__).resolve().parents[1]


def test_run_directory_layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    config = load_config(ROOT / "configs" / "example.yaml")
    stamp = datetime(2026, 8, 23, 9, 15, 0)
    run = create_run_directory(config, "health_check", now=stamp)
    assert run.path == tmp_path / "data" / "2026-08-23" / "health_check_091500"
    assert run.path.is_dir()

    again = create_run_directory(config, "health_check", now=stamp)
    assert again.path == tmp_path / "data" / "2026-08-23" / "health_check_091500_1"
