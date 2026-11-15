"""MotorCAN allow-list and session guards without SocketCAN hardware."""

from __future__ import annotations

import copy
import struct
from pathlib import Path

import can
import pytest

from acrobat.config import load_config, parse_config
from acrobat.exceptions import (
    BlockedCommandError,
    CommunicationError,
    ConfigError,
    DryRunError,
    MotorNotArmedError,
)
from acrobat.motor import MotorCAN, MultiTurnAttempt
from acrobat.protocol import (
    build_enable,
    build_incremental_angle,
    build_read_multi_turn,
    build_read_state1,
    build_stop,
    parse_state1,
)
from fixtures.ms12025_v3_0x92 import (
    MS12025_V3_0X92_AFTER_CW,
    MS12025_V3_0X92_AFTER_CW_DEG,
    MS12025_V3_0X92_AFTER_CW_LSB,
)

ROOT = Path(__file__).resolve().parents[1]

# Observed MS12025 V3 State 1 reply on can0 141.
_STATE1_REPLY = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
_MULTI_TURN_REPLY = MS12025_V3_0X92_AFTER_CW


def _config():
    return load_config(ROOT / "configs" / "example.yaml")


def _config_with(
    *,
    response_id: int | None = None,
    timeout_s: float | None = None,
    receive_own_messages: bool | None = None,
):
    raw = copy.deepcopy(_config().raw)
    if response_id is not None:
        raw["motor"]["response_id"] = response_id
    if timeout_s is not None:
        raw["can"]["timeout_s"] = timeout_s
    if receive_own_messages is not None:
        raw["can"]["receive_own_messages"] = receive_own_messages
    return parse_config(raw)


class FakeBus:
    """Minimal python-can stand-in for unit tests."""

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.sent: list[can.Message] = []
        self.pending: list[can.Message] = []
        self.replies: list[can.Message] = []
        self.shutdown_calls = 0

    def send(self, msg: can.Message, timeout: float | None = None) -> None:
        self.sent.append(msg)

    def recv(self, timeout: float | None = None) -> can.Message | None:
        # timeout==0 is non-blocking drain/flush. Leftover SocketCAN residue is
        # modeled on ``pending``; ``replies`` are only delivered after a send.
        if timeout is not None and timeout <= 0:
            if self.pending:
                return self.pending.pop(0)
            return None
        if self.pending:
            return self.pending.pop(0)
        if not self.replies:
            return None
        return self.replies.pop(0)

    def shutdown(self) -> None:
        self.shutdown_calls += 1


def _install_bus(monkeypatch: pytest.MonkeyPatch, bus: FakeBus) -> None:
    def factory(**kwargs: object) -> FakeBus:
        bus.kwargs = kwargs
        return bus

    monkeypatch.setattr("acrobat.motor.can.Bus", factory)


def _open_motor(monkeypatch: pytest.MonkeyPatch, bus: FakeBus, config=None) -> MotorCAN:
    _install_bus(monkeypatch, bus)
    motor = MotorCAN(config or _config(), armed=False, dry_run=False)
    motor._stop_on_exit = False
    motor.connect()
    return motor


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
    assert motor.connected is False


def test_enable_requires_arm(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    _install_bus(monkeypatch, bus)
    with MotorCAN(_config(), armed=False, dry_run=False) as motor:
        with pytest.raises(MotorNotArmedError):
            motor.enable(countdown=False)
        assert bus.sent == []
        with pytest.raises(MotorNotArmedError):
            motor.send_payload(build_enable())


def test_stop_allowed_unarmed(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    _install_bus(monkeypatch, bus)
    with MotorCAN(_config(), armed=False, dry_run=False) as motor:
        motor.stop()
    assert bytes(bus.sent[0].data) == build_stop()
    assert bus.sent[0].arbitration_id == 0x141
    assert bus.sent[0].is_extended_id is False
    assert all(bytes(msg.data)[0] == 0x81 for msg in bus.sent)


def test_a8_rejected_when_unarmed(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    _install_bus(monkeypatch, bus)
    payload = build_incremental_angle(angle_deg=0.25, speed_dps=2.0)
    with MotorCAN(_config(), armed=False, dry_run=False) as motor:
        with pytest.raises(MotorNotArmedError):
            motor.send_payload(payload)
        with pytest.raises(MotorNotArmedError):
            motor.incremental_move(angle_deg=0.25, speed_dps=2.0)
    assert not any(bytes(msg.data)[0] == 0xA8 for msg in bus.sent)


def test_a8_transmitted_when_armed(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    payload = build_incremental_angle(angle_deg=0.25, speed_dps=2.0)
    status = bytes([0xA8, 0x20, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
    bus.replies.append(
        can.Message(arbitration_id=0x141, data=status, is_extended_id=False)
    )
    motor = _open_motor(monkeypatch, bus)
    motor.armed = True
    try:
        reply = motor.incremental_move(angle_deg=0.25, speed_dps=2.0)
    finally:
        motor.disconnect()
    assert bytes(bus.sent[0].data) == payload
    assert reply == status
    assert not any(bytes(msg.data)[0] == 0x88 for msg in bus.sent)


def test_drain_receive_queue_does_not_transmit_or_trace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    leftover = build_stop()
    bus.pending.append(
        can.Message(arbitration_id=0x141, data=leftover, is_extended_id=False)
    )
    motor = _open_motor(monkeypatch, bus)
    try:
        frames = motor.drain_receive_queue(window_s=0.0)
    finally:
        motor.disconnect()
    assert frames == [(0x141, leftover)]
    assert bus.sent == []
    assert motor.trace == []


def test_blocked_open_loop_a0(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    _install_bus(monkeypatch, bus)
    with MotorCAN(_config(), armed=True, dry_run=False) as motor:
        with pytest.raises(BlockedCommandError):
            motor.send_payload(bytes([0xA0, 0, 0, 0, 0, 0, 0, 0]))


def test_a1_blocked_without_torque_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    from acrobat.protocol import build_torque_closed_loop

    bus = FakeBus()
    _install_bus(monkeypatch, bus)
    payload = build_torque_closed_loop(8)
    with MotorCAN(_config(), armed=True, dry_run=False) as motor:
        with pytest.raises(BlockedCommandError):
            motor.send_payload(payload)
        with pytest.raises(BlockedCommandError):
            motor.send_torque_closed_loop(8)
    assert not any(bytes(msg.data)[0] == 0xA1 for msg in bus.sent)


def test_a1_requires_armed_even_with_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    from acrobat.protocol import build_torque_closed_loop

    bus = FakeBus()
    _install_bus(monkeypatch, bus)
    with MotorCAN(
        _config(), armed=False, dry_run=False, allow_torque_closed_loop=True
    ) as motor:
        motor._stop_on_exit = False
        with pytest.raises(MotorNotArmedError):
            motor.send_payload(build_torque_closed_loop(8))
    assert not any(bytes(msg.data)[0] == 0xA1 for msg in bus.sent)


def test_a1_probe_cap_and_zero_iq(monkeypatch: pytest.MonkeyPatch) -> None:
    from acrobat.exceptions import SafetyError
    from acrobat.protocol import build_torque_closed_loop

    bus = FakeBus()
    _install_bus(monkeypatch, bus)
    with MotorCAN(
        _config(), armed=True, dry_run=False, allow_torque_closed_loop=True
    ) as motor:
        with pytest.raises(SafetyError):
            motor.send_payload(build_torque_closed_loop(0))
        with pytest.raises(SafetyError):
            motor.send_payload(build_torque_closed_loop(2048))
        with pytest.raises(SafetyError):
            motor.send_torque_closed_loop(1025)
    assert not any(bytes(msg.data)[0] == 0xA1 for msg in bus.sent)


def test_a1_zero_allowed_with_backdrive_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    from acrobat.protocol import build_torque_closed_loop

    reply = struct.pack("<BbhhH", 0xA1, 25, 0, 0, 1000)
    bus = FakeBus()
    bus.replies.append(can.Message(arbitration_id=0x141, data=reply, is_extended_id=False))
    _install_bus(monkeypatch, bus)
    with MotorCAN(
        _config(),
        armed=True,
        dry_run=False,
        allow_torque_closed_loop=True,
        allow_torque_zero_iq=True,
    ) as motor:
        motor._stop_on_exit = False
        motor.connect()
        motor.send_payload(build_torque_closed_loop(0), expect_reply=True)
    assert bytes(bus.sent[0].data) == build_torque_closed_loop(0)


def test_a1_allowed_with_flag_and_tiny_iq(monkeypatch: pytest.MonkeyPatch) -> None:
    from acrobat.protocol import build_torque_closed_loop, parse_torque_closed_loop_reply

    reply = struct.pack("<BbhhH", 0xA1, 25, 8, 1, 1000)
    bus = FakeBus()
    bus.replies.append(can.Message(arbitration_id=0x141, data=reply, is_extended_id=False))
    _install_bus(monkeypatch, bus)
    with MotorCAN(
        _config(), armed=True, dry_run=False, allow_torque_closed_loop=True
    ) as motor:
        motor._stop_on_exit = False
        got = motor.send_torque_closed_loop(8)
    assert bytes(bus.sent[0].data) == build_torque_closed_loop(8)
    assert parse_torque_closed_loop_reply(reply).current_raw == got.current_raw
    assert got.current_raw == 8


def test_read_state1_same_id_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(arbitration_id=0x141, data=_STATE1_REPLY, is_extended_id=False)
    )
    motor = _open_motor(monkeypatch, bus)
    try:
        state = motor.read_state1()
    finally:
        motor.disconnect()
    assert parse_state1(_STATE1_REPLY).voltage_v == pytest.approx(state.voltage_v)
    assert state.voltage_v == pytest.approx(24.0)
    assert bytes(bus.sent[0].data) == build_read_state1()
    assert bus.sent[0].arbitration_id == 0x141


def test_read_state1_skips_local_query_echo(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    echo = can.Message(
        arbitration_id=0x141,
        data=build_read_state1(),
        is_extended_id=False,
    )
    reply = can.Message(
        arbitration_id=0x141,
        data=_STATE1_REPLY,
        is_extended_id=False,
    )
    bus.replies.extend([echo, reply])
    motor = _open_motor(monkeypatch, bus)
    try:
        state = motor.read_state1()
    finally:
        motor.disconnect()
    assert state.voltage_v == pytest.approx(24.0)


def test_read_state1_times_out_on_echo_only(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(
            arbitration_id=0x141,
            data=bytes([0x9A, 0, 0, 0, 0, 0, 0, 0]),
            is_extended_id=False,
        )
    )
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.05))
    try:
        with pytest.raises(CommunicationError, match="Timed out"):
            motor.read_state1()
    finally:
        motor.disconnect()


def test_read_state1_ignores_legacy_0x241_when_same_id_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(arbitration_id=0x241, data=_STATE1_REPLY, is_extended_id=False)
    )
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.05))
    try:
        with pytest.raises(CommunicationError, match="Timed out"):
            motor.read_state1()
    finally:
        motor.disconnect()


def test_read_state1_optional_0x241_response_id(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(arbitration_id=0x241, data=_STATE1_REPLY, is_extended_id=False)
    )
    motor = _open_motor(monkeypatch, bus, _config_with(response_id=0x241))
    try:
        state = motor.read_state1()
    finally:
        motor.disconnect()
    assert state.voltage_v == pytest.approx(24.0)
    assert bus.kwargs["can_filters"][0]["can_id"] == 0x241


def test_connect_disables_own_message_rx_and_filters_response_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    _install_bus(monkeypatch, bus)
    motor = MotorCAN(_config(), armed=False, dry_run=False)
    motor._stop_on_exit = False
    motor.connect()
    try:
        assert bus.kwargs["receive_own_messages"] is False
        assert bus.kwargs["can_filters"] == [
            {"can_id": 0x141, "can_mask": 0x7FF, "extended": False}
        ]
    finally:
        motor.disconnect()


def test_receive_own_messages_true_rejected() -> None:
    with pytest.raises(ConfigError, match="receive_own_messages"):
        _config_with(receive_own_messages=True)


def test_read_multi_turn_same_id_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(arbitration_id=0x141, data=_MULTI_TURN_REPLY, is_extended_id=False)
    )
    motor = _open_motor(monkeypatch, bus)
    try:
        reading = motor.read_multi_turn()
    finally:
        motor.disconnect()
    assert reading.angle_deg == pytest.approx(MS12025_V3_0X92_AFTER_CW_DEG)
    assert reading.angle_lsb == MS12025_V3_0X92_AFTER_CW_LSB
    assert bytes(bus.sent[0].data) == build_read_multi_turn()
    assert bus.sent[0].arbitration_id == 0x141


def test_read_multi_turn_skips_query_echo(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            can.Message(
                arbitration_id=0x141,
                data=build_read_multi_turn(),
                is_extended_id=False,
            ),
            can.Message(
                arbitration_id=0x141,
                data=_MULTI_TURN_REPLY,
                is_extended_id=False,
            ),
        ]
    )
    motor = _open_motor(monkeypatch, bus)
    try:
        reading = motor.read_multi_turn()
    finally:
        motor.disconnect()
    assert reading.angle_deg == pytest.approx(MS12025_V3_0X92_AFTER_CW_DEG)


def test_read_multi_turn_times_out_on_echo_only(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(
            arbitration_id=0x141,
            data=bytes([0x92, 0, 0, 0, 0, 0, 0, 0]),
            is_extended_id=False,
        )
    )
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.05))
    try:
        with pytest.raises(CommunicationError, match="Timed out"):
            motor.read_multi_turn()
    finally:
        motor.disconnect()


def test_read_multi_turn_rejects_wrong_id(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(arbitration_id=0x241, data=_MULTI_TURN_REPLY, is_extended_id=False)
    )
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.05))
    try:
        with pytest.raises(CommunicationError, match="Timed out"):
            motor.read_multi_turn()
    finally:
        motor.disconnect()


def test_read_multi_turn_rejects_wrong_command_byte(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(
            arbitration_id=0x141,
            data=bytes([0x9A, 0, 0, 0, 0xD2, 0x04, 0, 0]),
            is_extended_id=False,
        )
    )
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.05))
    try:
        with pytest.raises(CommunicationError, match="Timed out"):
            motor.read_multi_turn()
    finally:
        motor.disconnect()


def test_read_multi_turn_rejects_wrong_dlc(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = FakeBus()
    bus.replies.append(
        can.Message(
            arbitration_id=0x141,
            data=_MULTI_TURN_REPLY[:7],
            is_extended_id=False,
        )
    )
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.05))
    try:
        with pytest.raises(CommunicationError, match="Timed out"):
            motor.read_multi_turn()
    finally:
        motor.disconnect()


def test_observe_multi_turn_rejects_query_and_accepts_valid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    query = build_read_multi_turn()
    bus.replies.extend(
        [
            can.Message(arbitration_id=0x141, data=query, is_extended_id=False),
            can.Message(arbitration_id=0x141, data=_MULTI_TURN_REPLY, is_extended_id=False),
        ]
    )
    motor = _open_motor(monkeypatch, bus)
    try:
        attempt = motor.observe_multi_turn()
    finally:
        motor.disconnect()
    assert attempt.valid
    assert attempt.reading is not None
    assert attempt.reading.angle_deg != 0.0
    assert len(attempt.candidates) == 0
    assert attempt.host_echo_count == 1
    assert attempt.host_echoes[0].reason == "query_shaped_host_query"
    assert bytes(bus.sent[0].data) == query
    assert attempt.reading.payload != query


def test_observe_query_echo_then_valid_is_not_a_loss(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    query = build_read_multi_turn()
    bus.replies.extend(
        [
            can.Message(arbitration_id=0x141, data=query, is_extended_id=False),
            can.Message(arbitration_id=0x141, data=_MULTI_TURN_REPLY, is_extended_id=False),
        ]
    )
    motor = _open_motor(monkeypatch, bus)
    try:
        attempt = motor.observe_multi_turn()
    finally:
        motor.disconnect()
    assert attempt.valid
    assert not attempt.timed_out
    assert attempt.reading is not None
    assert attempt.reading.angle_deg == pytest.approx(MS12025_V3_0X92_AFTER_CW_DEG)
    assert attempt.host_echo_count == 1
    assert attempt.candidates == ()
    assert [bytes(msg.data)[0] for msg in bus.sent] == [0x92]


def test_observe_only_query_echo_until_deadline_is_one_loss(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    query = build_read_multi_turn()
    bus.replies.append(can.Message(arbitration_id=0x141, data=query, is_extended_id=False))
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.02))
    try:
        attempt = motor.observe_multi_turn()
    finally:
        motor.disconnect()
    assert not attempt.valid
    assert attempt.timed_out
    assert attempt.reading is None
    assert attempt.host_echo_count == 1
    assert attempt.candidates == ()
    assert attempt.host_echoes[0].reason == "query_shaped_host_query"
    assert [bytes(msg.data)[0] for msg in bus.sent] == [0x92]


def test_observe_wrong_opcode_then_valid_is_valid_sample(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            can.Message(arbitration_id=0x141, data=_STATE1_REPLY, is_extended_id=False),
            can.Message(arbitration_id=0x141, data=_MULTI_TURN_REPLY, is_extended_id=False),
        ]
    )
    motor = _open_motor(monkeypatch, bus)
    try:
        attempt = motor.observe_multi_turn()
    finally:
        motor.disconnect()
    assert attempt.valid
    assert not attempt.timed_out
    assert len(attempt.candidates) == 1
    assert attempt.candidates[0].reason == "wrong_opcode"
    assert attempt.host_echo_count == 0
    assert attempt.reading is not None
    assert attempt.reading.angle_deg == pytest.approx(MS12025_V3_0X92_AFTER_CW_DEG)


def test_observe_no_reply_is_one_loss_without_resend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.02))
    try:
        attempt = motor.observe_multi_turn()
    finally:
        motor.disconnect()
    assert attempt.timed_out
    assert not attempt.valid
    assert attempt.reading is None
    assert attempt.candidates == ()
    assert attempt.host_echoes == ()
    assert [bytes(msg.data)[0] for msg in bus.sent] == [0x92]


def test_observe_query_echo_is_not_a_valid_candidate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    query = build_read_multi_turn()
    bus.replies.extend(
        [
            can.Message(arbitration_id=0x141, data=query, is_extended_id=False),
            can.Message(arbitration_id=0x141, data=_MULTI_TURN_REPLY, is_extended_id=False),
        ]
    )
    motor = _open_motor(monkeypatch, bus)
    try:
        attempt = motor.observe_multi_turn()
    finally:
        motor.disconnect()
    assert motor.config.can.receive_own_messages is False
    assert bus.kwargs["receive_own_messages"] is False
    assert attempt.valid
    assert all(item.reason == "query_shaped_host_query" for item in attempt.host_echoes)
    assert all(item.reason != "query_shaped_host_query" for item in attempt.candidates)
    rx_echo = [e for e in motor.trace if e["direction"] == "rx" and not e["accepted"]]
    assert rx_echo
    assert bytes.fromhex(str(rx_echo[0]["payload_hex"]).replace(" ", "")) == query


def test_observe_multi_turn_timeout_does_not_resend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = FakeBus()
    motor = _open_motor(monkeypatch, bus, _config_with(timeout_s=0.02))
    try:
        attempt = motor.observe_multi_turn()
    finally:
        motor.disconnect()
    assert attempt.timed_out
    assert attempt.reading is None
    assert [bytes(msg.data)[0] for msg in bus.sent] == [0x92]
