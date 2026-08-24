"""Safety interlock tests (no CAN hardware)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from acrobat.config import load_config, parse_config
from acrobat.exceptions import (
    MotorFaultError,
    MotorNotArmedError,
    SafetyError,
    VoltageOutOfRangeError,
)
from acrobat.protocol import parse_state1
from acrobat.safety import (
    evaluate_state1_health,
    require_armed,
    require_healthy_state1,
    validate_characterization_sequence,
    validate_characterization_step,
    validate_first_incremental_move,
    validate_incremental_move,
    validate_post_stop_drift_move,
)

ROOT = Path(__file__).resolve().parents[1]


def _safety():
    return load_config(ROOT / "configs" / "example.yaml").safety


def test_healthy_state1() -> None:
    state = parse_state1(bytes([0x9A, 0, 0, 0xF0, 0x00, 0, 0, 0]))
    assert evaluate_state1_health(state, _safety()) == []
    require_healthy_state1(state, _safety())


def test_error_byte_rejects() -> None:
    state = parse_state1(bytes([0x9A, 0, 0, 0xF0, 0x00, 0, 0, 0x01]))
    with pytest.raises(MotorFaultError, match="error byte"):
        require_healthy_state1(state, _safety())


def test_low_voltage_rejects() -> None:
    # 10.0 V = 100 LSB
    state = parse_state1(bytes([0x9A, 0, 0, 100, 0, 0, 0, 0]))
    with pytest.raises(VoltageOutOfRangeError, match="Supply"):
        require_healthy_state1(state, _safety())


def test_incremental_requires_arm() -> None:
    with pytest.raises(MotorNotArmedError):
        validate_incremental_move(
            angle_deg=0.25, speed_dps=2.0, safety=_safety(), armed=False
        )


def test_incremental_within_caps() -> None:
    validate_incremental_move(
        angle_deg=1.0, speed_dps=10.0, safety=_safety(), armed=True
    )


def test_incremental_angle_cap() -> None:
    with pytest.raises(SafetyError, match="angle"):
        validate_incremental_move(
            angle_deg=1.5, speed_dps=5.0, safety=_safety(), armed=True
        )


def test_incremental_speed_cap() -> None:
    with pytest.raises(SafetyError, match="speed"):
        validate_incremental_move(
            angle_deg=0.25, speed_dps=50.0, safety=_safety(), armed=True
        )


def test_incremental_speed_floor() -> None:
    with pytest.raises(SafetyError, match="below"):
        validate_incremental_move(
            angle_deg=0.25, speed_dps=1.0, safety=_safety(), armed=True
        )


def test_require_armed() -> None:
    require_armed(True, action="test")
    with pytest.raises(MotorNotArmedError):
        require_armed(False, action="enable")


def test_first_incremental_window_accepts_quarter_degree_at_two_dps() -> None:
    validate_first_incremental_move(
        angle_deg=0.25, speed_dps=2.0, safety=_safety(), armed=True
    )
    validate_first_incremental_move(
        angle_deg=-0.25, speed_dps=2.0, safety=_safety(), armed=True
    )


def test_first_incremental_rejects_outside_quarter_degree() -> None:
    with pytest.raises(SafetyError, match="first-version"):
        validate_first_incremental_move(
            angle_deg=0.26, speed_dps=2.0, safety=_safety(), armed=True
        )


def test_first_incremental_rejects_speed_other_than_two() -> None:
    with pytest.raises(SafetyError, match="first-version"):
        validate_first_incremental_move(
            angle_deg=0.25, speed_dps=2.1, safety=_safety(), armed=True
        )


def test_characterization_allows_tenth_and_quarter() -> None:
    validate_characterization_step(
        angle_deg=0.10, speed_dps=2.0, safety=_safety(), armed=True
    )
    validate_characterization_step(
        angle_deg=-0.25, speed_dps=2.0, safety=_safety(), armed=True
    )


def test_characterization_rejects_other_magnitudes_and_over_six() -> None:
    with pytest.raises(SafetyError, match="magnitude"):
        validate_characterization_step(
            angle_deg=0.15, speed_dps=2.0, safety=_safety(), armed=True
        )
    with pytest.raises(SafetyError, match="first-version"):
        validate_characterization_step(
            angle_deg=0.10, speed_dps=2.1, safety=_safety(), armed=True
        )
    with pytest.raises(SafetyError, match="cap"):
        validate_characterization_sequence(
            (0.25,) * 7, _safety(), armed=True
        )


def test_characterization_yaml_cap_rejects_quarter_degree() -> None:
    raw = copy.deepcopy(load_config(ROOT / "configs" / "example.yaml").raw)
    raw["safety"]["max_incremental_angle_deg"] = 0.05
    safety = parse_config(raw).safety
    with pytest.raises(SafetyError, match="angle"):
        validate_characterization_sequence(
            (0.10, -0.10), safety, armed=True
        )


def test_post_stop_drift_move_allows_tenth_and_quarter() -> None:
    validate_post_stop_drift_move(
        angle_deg=0.10, speed_dps=2.0, safety=_safety(), armed=True
    )
    validate_post_stop_drift_move(
        angle_deg=-0.25, speed_dps=2.0, safety=_safety(), armed=True
    )


def test_post_stop_drift_rejects_half_without_extended() -> None:
    with pytest.raises(SafetyError, match="extended-range"):
        validate_post_stop_drift_move(
            angle_deg=0.50, speed_dps=2.0, safety=_safety(), armed=True
        )
    with pytest.raises(SafetyError, match="extended-range"):
        validate_post_stop_drift_move(
            angle_deg=-0.50, speed_dps=2.0, safety=_safety(), armed=True
        )


def test_post_stop_drift_extended_allows_half() -> None:
    validate_post_stop_drift_move(
        angle_deg=0.50,
        speed_dps=2.0,
        safety=_safety(),
        armed=True,
        extended_range=True,
    )
    validate_post_stop_drift_move(
        angle_deg=-0.50,
        speed_dps=2.0,
        safety=_safety(),
        armed=True,
        extended_range=True,
    )


def test_post_stop_drift_extended_rejects_above_half() -> None:
    with pytest.raises(SafetyError, match="extended-range"):
        validate_post_stop_drift_move(
            angle_deg=0.51,
            speed_dps=2.0,
            safety=_safety(),
            armed=True,
            extended_range=True,
        )


def test_post_stop_drift_rejects_other_magnitude() -> None:
    with pytest.raises(SafetyError, match="magnitude"):
        validate_post_stop_drift_move(
            angle_deg=0.20, speed_dps=2.0, safety=_safety(), armed=True
        )


def test_yaml_cap_still_applies_inside_first_window() -> None:
    raw = copy.deepcopy(load_config(ROOT / "configs" / "example.yaml").raw)
    raw["safety"]["max_incremental_angle_deg"] = 0.1
    safety = parse_config(raw).safety
    with pytest.raises(SafetyError, match="angle"):
        validate_first_incremental_move(
            angle_deg=0.25, speed_dps=2.0, safety=safety, armed=True
        )
