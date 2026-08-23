"""MotorCAN allow-list and session guards without SocketCAN hardware."""

from __future__ import annotations

from pathlib import Path

import can
import pytest

from acrobat.config import load_config
from acrobat.exceptions import (
    BlockedCommandError,
    DryRunError,
    MotionNotImplementedError,
    MotorNotArmedError,
)
from acrobat.motor import MotorCAN
from acrobat.protocol import build_enable, build_incremental_angle, build_stop, parse_state1

ROOT = Path(__file__).resolve().parents[1]


def _config():
    return load_config(ROOT / "configs" / "example.yaml")


class FakeBus:
    """Minimal python-can stand-in for unit tests."""

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.sent: list[can.Message] = []
        self.replies: list[can.Message] = []
        self.shutdown_calls = 0

    def send(self, msg: can.Message, timeout: float | None = None) -> None:
        self.sent.append(msg)

    def recv(self, timeout: float | None = None) -> can.Message | None:
        # timeout==0 is the RX flush path in MotorCAN; keep replies for after send.
        if timeout is not None and timeout <= 0:
            return None
        if not self.replies:
            return None
        return self.replies.pop(0)

    def shutdown(self) -> None:
        self.shutdown_calls += 1


def test_import_does_not_connect(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_bus(**kwargs: object) -> None:
        raise AssertionError("can.Bus must not be called on import or construct")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    motor = MotorCAN(_config(), armed=False, dry_run=False)
    assert motor.connected is False
    assert motor.armed is False


def test_dry_run_skips_bus(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("acrobat.motor.can.Bus", FakeBus)
    with MotorCAN(_config(), dry_run=True) as motor:
        motor.stop()
        with pytest.raises(DryRunError):
            motor.read_state1()
    # FakeBus must not have been constructed
    assert motor.connected is False


def test_enable_requires_arm(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    monkeypatch.setattr("acrobat.motor.can.Bus", lambda **kwargs: bus)
    with MotorCAN(_config(), armed=False, dry_run=False) as motor:
        with pytest.raises(MotorNotArmedError):
            motor.enable(countdown=False)
        assert bus.sent == []
        with pytest.raises(MotorNotArmedError):
            motor.send_payload(build_enable())


def test_stop_allowed_unarmed(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    monkeypatch.setattr("acrobat.motor.can.Bus", lambda **kwargs: bus)
    with MotorCAN(_config(), armed=False, dry_run=False) as motor:
        motor.stop()
    assert bytes(bus.sent[0].data) == build_stop()
    assert bus.sent[0].arbitration_id == 0x141
    assert bus.sent[0].is_extended_id is False
    # context manager sends stop again on exit
    assert all(bytes(msg.data)[0] == 0x81 for msg in bus.sent)


def test_a8_not_transmitted_even_if_armed(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    monkeypatch.setattr("acrobat.motor.can.Bus", lambda **kwargs: bus)
    payload = build_incremental_angle(angle_deg=0.25, speed_dps=2.0)
    with MotorCAN(_config(), armed=True, dry_run=False) as motor:
        with pytest.raises(MotionNotImplementedError):
            motor.send_payload(payload)
    assert not any(bytes(msg.data)[0] == 0xA8 for msg in bus.sent)


def test_blocked_open_loop_a0(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    monkeypatch.setattr("acrobat.motor.can.Bus", lambda **kwargs: bus)
    with MotorCAN(_config(), armed=True, dry_run=False) as motor:
        with pytest.raises(BlockedCommandError):
            motor.send_payload(bytes([0xA0, 0, 0, 0, 0, 0, 0, 0]))


def test_read_state1_matches_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    reply = can.Message(
        arbitration_id=0x241,
        data=[0x9A, 0, 0, 0xF0, 0x00, 0, 0, 0],
        is_extended_id=False,
    )
    bus.replies.append(reply)
    monkeypatch.setattr("acrobat.motor.can.Bus", lambda **kwargs: bus)
    # Disable stop-on-exit so the extra 0x81 does not drain the reply queue.
    config = _config()
    motor = MotorCAN(config, armed=False, dry_run=False)
    motor._stop_on_exit = False
    motor.connect()
    try:
        state = motor.read_state1()
    finally:
        motor.disconnect()
    assert parse_state1(reply.data).voltage_v == pytest.approx(state.voltage_v)
    assert state.voltage_v == pytest.approx(24.0)
    assert bytes(bus.sent[0].data)[0] == 0x9A
