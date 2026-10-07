"""Degree-wheel error math. No GPIO."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "test_orbis_spi1.py"


def _load():
    spec = importlib.util.spec_from_file_location("orbis_spi_tools", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


spi = _load()


def test_marks_include_return_to_zero() -> None:
    assert spi.degree_marks(30.0) == [
        0.0, 30.0, 60.0, 90.0, 120.0, 150.0, 180.0,
        210.0, 240.0, 270.0, 300.0, 330.0, 360.0,
    ]


def test_error_is_encoder_change_minus_mark() -> None:
    continuous = [100.0, 130.4, 159.5, 460.2]
    errors = spi.pass_errors([0.0, 30.0, 60.0, 360.0], continuous)
    assert errors == pytest.approx([0.0, 0.4, -0.5, 0.2])


def test_hold_summary_drops_bad_frames() -> None:
    frames = [
        {"ok": True, "err": False, "multiturn": 17, "pos": 0},
        {"ok": False, "err": True, "multiturn": 17, "pos": 100},
        {"ok": True, "err": False, "multiturn": 17, "pos": 2},
    ]
    summary = spi.hold_summary(frames)
    assert summary["n_ok"] == 2
    assert summary["n_bad"] == 1
    assert summary["std_deg"] < 0.05


def test_spi0_pair_ceiling_is_the_orbis_limit() -> None:
    # 5-byte frame at 4 MHz is 10 µs, plus 9 µs tS and 20 µs tP, twice.
    assert spi.pair_read_ceiling_hz() == pytest.approx(1.0 / 78e-6, rel=1e-6)
    assert spi.ORBIS_MAX_SCK_HZ == 4_000_000


def test_once_per_turn_amplitude_of_a_known_wave() -> None:
    import math

    marks = [float(step) for step in range(0, 360, 30)]
    errors = [0.8 * math.sin(math.radians(mark)) for mark in marks]
    assert spi.once_per_turn_amplitude(marks, errors) == pytest.approx(0.8, abs=0.02)
