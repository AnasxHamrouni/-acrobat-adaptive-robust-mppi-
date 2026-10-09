"""Gate E2 alignment: motor angle against both Orbis joint angles (synthetic logs)."""

from __future__ import annotations

import csv
import importlib.util
import math
import sys
from pathlib import Path

import pytest

from acrobat.campaign.can_rtt import RAW_FIELDS

ROOT = Path(__file__).resolve().parents[1]
T0_NS = 1_760_000_000_000_000_000


def _load(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


align = _load("align_motor_orbis")
stream = _load("orbis_stream")


def _shoulder(t: float) -> float:
    return 30.0 * math.sin(2 * math.pi * 0.2 * t)


def _elbow(t: float) -> float:
    return 40.0 * math.sin(2 * math.pi * 0.31 * t + 1.0)


def _write_orbis(path: Path, *, elbow_fn=_elbow, duration_s: float = 20.0, rate_hz: float = 1000.0) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=stream.CSV_FIELDS)
        w.writeheader()
        for i in range(int(duration_s * rate_hz)):
            t = i / rate_hz
            w.writerow({
                "seq": i, "t_real_ns": T0_NS + int(t * 1e9), "t_mono_ns": int(t * 1e9),
                "read_us": "150", "sched_late_us": "1",
                "elbow_ok": 1, "elbow_err": 0, "elbow_warn": 0, "elbow_mt": 0, "elbow_pos": 0,
                "elbow_deg": f"{elbow_fn(t):.5f}",
                "shoulder_ok": 1, "shoulder_err": 0, "shoulder_warn": 0, "shoulder_mt": 0, "shoulder_pos": 0,
                "shoulder_deg": f"{_shoulder(t):.5f}",
            })


def _write_motor(path: Path, motor_fn, *, delay_s: float = 0.0, duration_s: float = 20.0,
                 rate_hz: float = 200.0, hyst_deg: float = 0.0) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=RAW_FIELDS)
        w.writeheader()
        dt = 1e-4
        for i in range(int(duration_s * rate_hz)):
            t = 0.05 + i / rate_hz
            if t > duration_s - 0.05:
                break
            angle = motor_fn(t)
            slope = (motor_fn(t + dt) - motor_fn(t - dt)) / (2 * dt)
            angle += hyst_deg * (1.0 if slope > 0 else -1.0)
            t_req = T0_NS + int((t + delay_s - 0.00015) * 1e9)
            w.writerow({
                "rate_hz": f"{rate_hz:g}", "seq": i, "t_request_mono_s": f"{t:.6f}",
                "t_request_real_ns": t_req, "t_reply_real_ns": t_req + 300_000,
                "latency_us": "300.0", "valid": 1, "timed_out": 0, "error_frame": 0,
                "angle_deg": f"{angle:.2f}", "host_echoes": 0, "candidates": 0, "sched_late_us": "0",
            })


def test_remote_drive_detected(tmp_path: Path) -> None:
    _write_orbis(tmp_path / "o.csv")
    _write_motor(tmp_path / "m.csv", lambda t: -(_shoulder(t) + _elbow(t)) + 12.0)
    rep = align.analyze(tmp_path / "m.csv", tmp_path / "o.csv")
    assert rep["verdict"] == "remote_drive"
    assert rep["c1_shoulder"] == pytest.approx(-1.0, abs=0.002)
    assert rep["c2_elbow"] == pytest.approx(-1.0, abs=0.002)
    assert rep["c0_deg"] == pytest.approx(12.0, abs=0.05)
    assert rep["residual_rms_deg"] < 0.01


def test_direct_drive_detected(tmp_path: Path) -> None:
    _write_orbis(tmp_path / "o.csv")
    _write_motor(tmp_path / "m.csv", lambda t: _elbow(t) + 5.0)
    rep = align.analyze(tmp_path / "m.csv", tmp_path / "o.csv")
    assert rep["verdict"] == "direct_drive"
    assert abs(rep["c1_shoulder"]) < 0.01


def test_hysteresis_reported(tmp_path: Path) -> None:
    _write_orbis(tmp_path / "o.csv")
    _write_motor(tmp_path / "m.csv", lambda t: _shoulder(t) + _elbow(t), hyst_deg=0.25)
    rep = align.analyze(tmp_path / "m.csv", tmp_path / "o.csv")
    assert rep["verdict"] == "remote_drive"
    assert rep["hysteresis"]["hysteresis_deg"] == pytest.approx(0.5, abs=0.05)


def test_time_shift_search_recovers_offset(tmp_path: Path) -> None:
    _write_orbis(tmp_path / "o.csv")
    _write_motor(tmp_path / "m.csv", lambda t: _shoulder(t) + _elbow(t), delay_s=0.006)
    unshifted = align.analyze(tmp_path / "m.csv", tmp_path / "o.csv")
    searched = align.analyze(tmp_path / "m.csv", tmp_path / "o.csv", search_ms=10.0)
    assert searched["shift_ms"] == pytest.approx(-6.0, abs=0.5)
    assert searched["residual_rms_deg"] < unshifted["residual_rms_deg"]


def test_collinear_motion_is_insufficient(tmp_path: Path) -> None:
    _write_orbis(tmp_path / "o.csv", elbow_fn=_shoulder)
    _write_motor(tmp_path / "m.csv", lambda t: 2 * _shoulder(t))
    rep = align.analyze(tmp_path / "m.csv", tmp_path / "o.csv")
    assert rep["verdict"] == "insufficient_excitation"


def test_no_overlap(tmp_path: Path) -> None:
    _write_orbis(tmp_path / "o.csv", duration_s=1.0)
    _write_motor(tmp_path / "m.csv", lambda t: _shoulder(t), delay_s=100.0, duration_s=2.0)
    rep = align.analyze(tmp_path / "m.csv", tmp_path / "o.csv")
    assert rep["verdict"] == "no_overlap"


def test_cli_writes_report(tmp_path: Path) -> None:
    _write_orbis(tmp_path / "o.csv", duration_s=5.0)
    _write_motor(tmp_path / "m.csv", lambda t: _shoulder(t) - _elbow(t), duration_s=5.0)
    out = tmp_path / "e2.json"
    code = align.main(["--motor", str(tmp_path / "m.csv"), "--orbis", str(tmp_path / "o.csv"), "--out", str(out)])
    assert code == 0
    assert '"verdict": "remote_drive"' in out.read_text(encoding="utf-8")
