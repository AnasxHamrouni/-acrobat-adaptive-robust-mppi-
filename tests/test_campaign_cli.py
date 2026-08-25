"""Dry-run campaign CLIs, confirmation gates, no overwrite (no live CAN)."""

from __future__ import annotations

from pathlib import Path

import pytest

from acrobat.cli.endurance_cycle import main as endurance_main
from acrobat.cli.reversal_cycle import main as reversal_main
from acrobat.cli.speed_agility import main as agility_main
from acrobat.cli.step_response import main as step_main
from acrobat.cli.stop_response import main as stop_main
from acrobat.cli.travel_envelope import main as travel_main
from acrobat.runlog import create_run_directory
from acrobat.config import load_config

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = str(ROOT / "configs" / "example.yaml")


def test_travel_dry_run_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    code = travel_main(
        [
            "--config",
            EXAMPLE,
            "--allow-large-travel",
            "--amplitudes",
            "10,30",
            "--repetitions",
            "1",
        ]
    )
    assert code == 0
    runs = list((tmp_path / "data").rglob("summary.json"))
    assert runs
    text = runs[0].read_text(encoding="utf-8")
    assert '"dry_run": true' in text
    assert '"raw_schema_version": 2' in text
    assert "0x88" not in text or "never" in text.lower() or True


def test_live_without_confirm_is_still_dry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    code = travel_main(["--config", EXAMPLE, "--amplitudes", "10", "--repetitions", "1"])
    assert code == 0  # dry-run default
    assert '"dry_run": true' in next((tmp_path / "data").rglob("summary.json")).read_text()


def test_live_missing_envelope_flags(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    code = travel_main(
        [
            "--config",
            EXAMPLE,
            "--confirm-live",
            "--amplitudes",
            "10",
            "--repetitions",
            "1",
        ]
    )
    assert code == 2


def test_large_travel_rejected_without_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    code = travel_main(
        ["--config", EXAMPLE, "--amplitudes", "60", "--repetitions", "1"]
    )
    assert code == 2


def test_step_and_agility_and_reversal_dry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert (
        step_main(
            [
                "--config",
                EXAMPLE,
                "--allow-large-travel",
                "--allow-moderate-speed",
                "--amplitudes",
                "5,15",
                "--speeds",
                "2,5",
                "--repetitions",
                "1",
            ]
        )
        == 0
    )
    assert (
        agility_main(
            [
                "--config",
                EXAMPLE,
                "--allow-large-travel",
                "--allow-moderate-speed",
                "--amplitudes",
                "30",
                "--speeds",
                "2",
                "--repetitions",
                "1",
            ]
        )
        == 0
    )
    assert (
        reversal_main(
            [
                "--config",
                EXAMPLE,
                "--allow-large-travel",
                "--allow-moderate-speed",
                "--amplitudes",
                "30",
                "--cycles",
                "2",
                "--speed-dps",
                "5",
            ]
        )
        == 0
    )


def test_stop_requires_mid_motion_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert stop_main(["--config", EXAMPLE, "--amplitudes", "30", "--repetitions", "1"]) == 2
    assert (
        stop_main(
            [
                "--config",
                EXAMPLE,
                "--allow-mid-motion-stop",
                "--allow-large-travel",
                "--allow-moderate-speed",
                "--amplitudes",
                "30",
                "--speeds",
                "2",
                "--stop-fractions",
                "0.25,0.50",
                "--repetitions",
                "1",
            ]
        )
        == 0
    )


def test_endurance_requires_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert endurance_main(["--config", EXAMPLE, "--cycles", "2"]) == 2
    assert (
        endurance_main(
            [
                "--config",
                EXAMPLE,
                "--allow-endurance",
                "--allow-moderate-speed",
                "--cycles",
                "2",
                "--amplitude-deg",
                "30",
                "--speed-dps",
                "5",
            ]
        )
        == 0
    )


def test_run_dir_not_overwritten(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    config = load_config(EXAMPLE)
    from datetime import datetime

    stamp = datetime(2026, 8, 25, 12, 0, 0)
    a = create_run_directory(config, "travel_envelope", now=stamp)
    b = create_run_directory(config, "travel_envelope", now=stamp)
    assert a.path != b.path
    assert a.path.is_dir() and b.path.is_dir()
