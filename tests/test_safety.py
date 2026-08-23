"""Safety interlock tests (no CAN hardware)."""

from __future__ import annotations

from pathlib import Path

import pytest

from acrobat.config import load_config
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
    validate_incremental_move,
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
