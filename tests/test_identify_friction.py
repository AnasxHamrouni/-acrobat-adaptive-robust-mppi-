"""Passive friction fit, holdout replay, excitation caps, and the torque gate."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from acrobat.config import load_config
from acrobat.exceptions import SafetyError
from acrobat.identify.excitation import (
    DEFAULT_TRAVEL_CAP_DEG,
    FIT_FREQ_HZ,
    HOLDOUT_FREQ_HZ,
    load_position_csv,
    make_current_reference,
    make_position_reference,
    write_iq_pair,
    write_reference_pair,
)
from acrobat.identify.friction import (
    apply_friction_to_plant_text,
    box_least_squares,
    continuous_rad,
    encode_counts,
    fit_friction,
    simulate_driven,
    simulate_passive,
    write_synthetic_csv,
)
from acrobat.identify.playback import (
    require_iq_feedback,
    schedule_current,
    schedule_one_shot,
    schedule_position,
)
from acrobat.plant import load_plant

ROOT = Path(__file__).resolve().parents[1]
PLANT = ROOT / "params" / "acrobat_plant.yaml"
CONFIG = ROOT / "configs" / "default.yaml"

B1, B2, FC1, FC2 = 0.02, 0.015, 0.04, 0.03


@pytest.fixture
def plant():
    return load_plant(PLANT)


def test_encode_roundtrip() -> None:
    for angle in (-0.4, 0.0, 0.2, 3.5, -6.0):
        mt, pos, _deg = encode_counts(angle)
        assert continuous_rad(mt, pos) == pytest.approx(angle, abs=1e-3)


def test_box_least_squares_clips() -> None:
    design = np.eye(2)
    theta = box_least_squares(
        design,
        np.array([0.2, -1.0]),
        np.array([0.0, 0.0]),
        np.array([0.05, 0.15]),
    )
    assert theta == pytest.approx([0.05, 0.0])


def test_passive_csv_recovers_friction(tmp_path: Path, plant) -> None:
    t, q = simulate_passive(
        plant,
        x0=np.array([0.45, -0.35, 0.0, 0.0]),
        duration_s=5.0,
        dt=0.01,
        b1=B1,
        b2=B2,
        fc1=FC1,
        fc2=FC2,
    )
    csv_path = tmp_path / "swing.csv"
    write_synthetic_csv(csv_path, t, q)
    t2, q2 = simulate_passive(
        plant,
        x0=np.array([0.3, 0.25, 0.0, 0.0]),
        duration_s=4.0,
        dt=0.01,
        b1=B1,
        b2=B2,
        fc1=FC1,
        fc2=FC2,
    )
    holdout = tmp_path / "swing2.csv"
    write_synthetic_csv(holdout, t2, q2)
    result = fit_friction(csv_path, plant, holdout_path=holdout, speed_floor_rad_s=0.05)
    assert result.k_tau is None
    assert result.b1 == pytest.approx(B1, abs=0.008)
    assert result.b2 == pytest.approx(B2, abs=0.008)
    assert result.fc1 == pytest.approx(FC1, abs=0.015)
    assert result.fc2 == pytest.approx(FC2, abs=0.015)
    assert result.holdout is not None
    assert result.holdout["passive_shoulder_rms_deg"] < 8.0
    assert result.holdout["passive_elbow_rms_deg"] < 8.0


def test_write_plant_friction_text() -> None:
    text = PLANT.read_text(encoding="utf-8")
    from acrobat.identify.friction import FrictionFit

    result = FrictionFit(
        b1=0.01,
        b2=0.02,
        fc1=0.03,
        fc2=0.04,
        k_tau=0.2,
        sample_count=10,
        residual_rms_nm=0.0,
        eps=0.05,
        speed_floor_rad_s=0.05,
    )
    updated = apply_friction_to_plant_text(text, result)
    assert "damping_shoulder_nms_rad: 0.01" in updated
    assert "damping_elbow_nms_rad: 0.02" in updated
    assert "coulomb_shoulder_nm: 0.03" in updated
    assert "coulomb_elbow_nm: 0.04" in updated
    assert "damping_nms_rad: {low: 0.0, high: 0.05, status: identified}" in updated
    assert "coulomb_nm: {low: 0.0, high: 0.15, status: identified}" in updated
    assert "torque_gain: 1.0" in updated


def test_position_references_stay_inside_cap(tmp_path: Path) -> None:
    fit_path, holdout_path = write_reference_pair(tmp_path, travel_cap_deg=30.0, max_speed_dps=2.0)
    fit = load_position_csv(fit_path)
    holdout = load_position_csv(holdout_path)
    assert FIT_FREQ_HZ != HOLDOUT_FREQ_HZ
    assert len(FIT_FREQ_HZ) >= 3
    for ref in (fit, holdout):
        position = ref.position_deg
        assert float(np.max(np.abs(position))) <= DEFAULT_TRAVEL_CAP_DEG + 1e-6
        assert np.any(position > 0.0) and np.any(position < 0.0)
        assert np.all(np.abs(ref.cmd_delta_deg) <= 1.0 + 1e-9)


def test_current_reference_both_signs_and_cap() -> None:
    ref = make_current_reference(iq_amplitude=8, duration_s=20.0)
    assert np.any(ref.iq_cmd > 0) and np.any(ref.iq_cmd < 0)
    assert int(np.max(np.abs(ref.iq_cmd))) <= 32


def test_one_shot_rejects_large_travel() -> None:
    safety = load_config(CONFIG).safety
    with pytest.raises(SafetyError):
        schedule_one_shot(delta_deg=30.0, speed_dps=2.0, safety=safety)
    events = schedule_one_shot(delta_deg=0.25, speed_dps=2.0, safety=safety)
    assert [event.kind for event in events] == ["a8", "stop"]
    assert events[0].delta_deg == pytest.approx(0.25)


def test_position_schedule_rejects_over_cap() -> None:
    ref = make_position_reference(travel_cap_deg=30.0, max_speed_dps=2.0, duration_s=10.0)
    with pytest.raises(SafetyError):
        schedule_position(
            ref,
            travel_cap_deg=1.0,
            min_speed_dps=2.0,
            max_speed_dps=2.0,
            max_step_deg=1.0,
        )


def test_iq_playback_requires_probe_verdict(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"support": {"verdict": "unsupported_or_unresponsive"}}), encoding="utf-8")
    with pytest.raises(SafetyError, match="iq_feedback_present"):
        require_iq_feedback(bad)
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"support": {"verdict": "iq_feedback_present"}}), encoding="utf-8")
    assert require_iq_feedback(good) == "iq_feedback_present"
    ref = make_current_reference(duration_s=5.0, iq_amplitude=8)
    events = schedule_current(ref)
    assert any(event.kind == "a1" and event.iq != 0 for event in events)
    assert events[-1].kind == "stop"
    assert all(event.iq != 0 for event in events if event.kind == "a1")


def test_k_tau_recovered_from_driven_csv(tmp_path: Path, plant) -> None:
    k_tau = 0.04
    t = np.arange(0.0, 6.0, 0.01)
    iq = 6.0 * np.sin(2.0 * np.pi * 0.25 * t)
    q = simulate_driven(
        plant,
        x0=np.array([0.2, -0.15, 0.0, 0.0]),
        t=t,
        iq=iq,
        k_tau=k_tau,
        b1=B1,
        b2=B2,
        fc1=FC1,
        fc2=FC2,
    )
    csv_path = tmp_path / "driven.csv"
    write_synthetic_csv(csv_path, t, q, iq=iq)
    result = fit_friction(csv_path, plant, speed_floor_rad_s=0.02)
    assert result.k_tau == pytest.approx(k_tau, abs=0.015)
    assert result.b2 == pytest.approx(B2, abs=0.01)
    assert result.fc2 == pytest.approx(FC2, abs=0.02)


def test_iq_pair_written(tmp_path: Path) -> None:
    fit_path, holdout_path = write_iq_pair(tmp_path, duration_s=8.0, iq_amplitude=8)
    assert fit_path.name == "fit_iq.csv"
    assert holdout_path.name == "holdout_iq.csv"
