"""Configuration loading and validation tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from acrobat.config import load_config, parse_config
from acrobat.exceptions import ConfigError

ROOT = Path(__file__).resolve().parents[1]


def test_load_default_yaml() -> None:
    config = load_config(ROOT / "configs" / "default.yaml")
    assert config.can.interface == "socketcan"
    assert config.can.channel == "can0"
    assert config.can.bitrate == 1_000_000
    assert config.motor.node_id == 1
    assert config.motor.command_id == 0x141
    assert config.motor.response_id == 0x141
    assert config.motor.encoder_resolution == 16384
    assert config.motor.encoder_offset_hint == 11558
    assert config.safety.max_incremental_angle_deg == 1.0
    assert config.safety.max_speed_dps == 10.0
    assert config.safety.min_speed_dps == 2.0
    assert config.safety.send_stop_on_exit is True


def test_load_example_yaml() -> None:
    config = load_config(ROOT / "configs" / "example.yaml")
    assert config.can.interface == "virtual"
    assert config.motor.command_id == 0x141


def test_missing_section() -> None:
    raw = {
        "project": {"robot": "acrobat", "purpose": "test", "protocol": "V2.35"},
        "can": {
            "interface": "socketcan",
            "channel": "can0",
            "bitrate": 1000000,
            "timeout_s": 0.2,
            "receive_own_messages": False,
        },
    }
    with pytest.raises(ConfigError, match="Missing keys"):
        parse_config(raw)


def test_unknown_key_rejected() -> None:
    config = load_config(ROOT / "configs" / "example.yaml")
    raw = dict(config.raw)
    motor = dict(raw["motor"])
    motor["second_node_id"] = 2
    raw["motor"] = motor
    with pytest.raises(ConfigError, match="Unknown keys"):
        parse_config(raw)


def test_voltage_bounds_must_be_ordered() -> None:
    config = load_config(ROOT / "configs" / "example.yaml")
    raw = dict(config.raw)
    safety = dict(raw["safety"])
    safety["voltage_min_v"] = 30.0
    safety["voltage_max_v"] = 20.0
    raw["safety"] = safety
    with pytest.raises(ConfigError, match="voltage_min_v"):
        parse_config(raw)


def test_node_id_range() -> None:
    config = load_config(ROOT / "configs" / "example.yaml")
    raw = dict(config.raw)
    motor = dict(raw["motor"])
    motor["node_id"] = 0
    raw["motor"] = motor
    with pytest.raises(ConfigError, match="node_id"):
        parse_config(raw)


def test_countdown_minimum() -> None:
    config = load_config(ROOT / "configs" / "example.yaml")
    raw = dict(config.raw)
    safety = dict(raw["safety"])
    safety["motion_countdown_s"] = 1.0
    raw["safety"] = safety
    with pytest.raises(ConfigError, match="countdown"):
        parse_config(raw)


def test_missing_file() -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(ROOT / "configs" / "does-not-exist.yaml")


def test_load_extended_can0_yaml_is_socketcan() -> None:
    config = load_config(ROOT / "configs" / "extended_can0.yaml")
    assert config.can.interface == "socketcan"
    assert config.can.channel == "can0"
    assert config.can.bitrate == 1_000_000
    assert config.can.timeout_s == pytest.approx(0.25)
    assert config.can.receive_own_messages is False
    assert config.motor.node_id == 1
    assert config.motor.command_id == 0x141
    assert config.motor.response_id == 0x141
    assert config.safety.max_speed_dps == 120.0
    example = load_config(ROOT / "configs" / "extended_example.yaml")
    assert example.can.interface == "virtual"
    assert example.can.channel != "can0"
