"""Unit tests for V2.35 CAN frame packing and parsing."""

from __future__ import annotations

import struct

import pytest

from acrobat.exceptions import ProtocolError
from acrobat.protocol import (
    CMD_ENABLE,
    CMD_INCREMENTAL_ANGLE,
    CMD_READ_ENCODER,
    CMD_READ_MULTI_TURN,
    CMD_READ_SINGLE_TURN,
    CMD_READ_STATE1,
    CMD_READ_STATE2,
    CMD_STOP,
    ENCODER_MODULUS_14BIT,
    build_enable,
    build_incremental_angle,
    build_read_encoder,
    build_read_multi_turn,
    build_read_single_turn,
    build_read_state1,
    build_read_state2,
    build_stop,
    parse_enable,
    parse_encoder,
    parse_incremental_angle_command,
    parse_multi_turn,
    parse_single_turn,
    parse_state1,
    parse_state2,
    parse_stop,
    payload_hex,
    wrap_encoder,
    is_host_query_payload,
    is_matching_reply,
)


def test_stop_frame() -> None:
    payload = build_stop()
    assert payload == bytes([0x81, 0, 0, 0, 0, 0, 0, 0])
    assert parse_stop(payload).command == CMD_STOP


def test_enable_frame() -> None:
    payload = build_enable()
    assert payload == bytes([0x88, 0, 0, 0, 0, 0, 0, 0])
    assert parse_enable(payload).command == CMD_ENABLE


def test_read_query_frames() -> None:
    assert build_read_encoder() == bytes([0x90, 0, 0, 0, 0, 0, 0, 0])
    assert build_read_state1() == bytes([0x9A, 0, 0, 0, 0, 0, 0, 0])
    assert build_read_state2() == bytes([0x9C, 0, 0, 0, 0, 0, 0, 0])
    assert build_read_single_turn() == bytes([0x94, 0, 0, 0, 0, 0, 0, 0])
    assert build_read_multi_turn() == bytes([0x92, 0, 0, 0, 0, 0, 0, 0])


def test_validated_incremental_plus_one_degree() -> None:
    """First successful bench move: +1.00 deg at 10 deg/s."""

    payload = build_incremental_angle(angle_deg=1.0, speed_dps=10.0)
    assert payload == bytes([0xA8, 0x00, 0x0A, 0x00, 0x64, 0x00, 0x00, 0x00])
    assert payload_hex(payload) == "A8 00 0A 00 64 00 00 00"
    parsed = parse_incremental_angle_command(payload)
    assert parsed.command == CMD_INCREMENTAL_ANGLE
    assert parsed.speed_dps == pytest.approx(10.0)
    assert parsed.angle_deg == pytest.approx(1.0)


def test_incremental_negative_angle() -> None:
    payload = build_incremental_angle(angle_deg=-0.25, speed_dps=2.0)
    parsed = parse_incremental_angle_command(payload)
    assert parsed.speed_lsb == 2
    assert parsed.angle_lsb == -25
    assert parsed.angle_deg == pytest.approx(-0.25)
    assert struct.unpack("<i", payload[4:8])[0] == -25


def test_incremental_rejects_negative_speed() -> None:
    with pytest.raises(ProtocolError):
        build_incremental_angle(angle_deg=0.5, speed_dps=-1.0)


def test_encoder_layout_and_wraparound() -> None:
    offset = 0x2D26  # 11558, observed on this motor
    raw = offset + 100
    corrected = 100
    payload = struct.pack("<BBHHH", CMD_READ_ENCODER, 0, corrected, raw, offset)
    reading = parse_encoder(payload)
    assert reading.corrected == 100
    assert reading.raw == 11658
    assert reading.offset == 11558
    assert reading.matches_wraparound()
    assert wrap_encoder(reading.raw, reading.offset) == reading.corrected


def test_encoder_wraps_below_offset() -> None:
    raw = 10
    offset = 20
    expected = (raw - offset) % ENCODER_MODULUS_14BIT
    payload = struct.pack("<BBHHH", CMD_READ_ENCODER, 0, expected, raw, offset)
    reading = parse_encoder(payload)
    assert expected == 16374
    assert reading.matches_wraparound(modulus=16384)


def test_encoder_rejects_wrong_command() -> None:
    with pytest.raises(ProtocolError, match="Expected command"):
        parse_encoder(bytes([0x9A, 0, 0, 0, 0, 0, 0, 0]))


def test_encoder_rejects_short_payload() -> None:
    with pytest.raises(ProtocolError, match="DLC"):
        parse_encoder(bytes([0x90, 0, 0]))


def test_state1_voltage_and_error() -> None:
    # 24.0 V = 240 LSB = 0x00F0 little-endian
    payload = bytes([0x9A, 25, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
    state = parse_state1(payload)
    assert state.command == CMD_READ_STATE1
    assert state.voltage_raw == 240
    assert state.voltage_v == pytest.approx(24.0)
    assert state.error_byte == 0
    assert state.error_clear
    assert state.temperature_raw == 25


def test_state1_nonzero_error() -> None:
    payload = bytes([0x9A, 0, 0, 0xF0, 0x00, 0, 0, 0x02])
    state = parse_state1(payload)
    assert state.error_byte == 0x02
    assert not state.error_clear


def test_state2_layout() -> None:
    payload = struct.pack("<BbhhH", CMD_READ_STATE2, 20, -12, 3, 4096)
    state = parse_state2(payload)
    assert state.temperature_raw == 20
    assert state.current_raw == -12
    assert state.speed_raw == 3
    assert state.encoder == 4096


def test_single_turn_angle() -> None:
    angle_lsb = 12345  # 123.45 deg
    payload = bytes([CMD_READ_SINGLE_TURN, 0, 0, 0]) + angle_lsb.to_bytes(
        4, "little", signed=True
    )
    parsed = parse_single_turn(payload)
    assert parsed.angle_lsb == 12345
    assert parsed.angle_deg == pytest.approx(123.45)


def _multi_turn_payload(angle_lsb: int) -> bytes:
    return bytes([CMD_READ_MULTI_TURN, 0, 0, 0]) + angle_lsb.to_bytes(
        4, "little", signed=True
    )


def test_multi_turn_positive_angle() -> None:
    payload = _multi_turn_payload(1234)  # +12.34 deg
    assert payload == bytes([0x92, 0, 0, 0, 0xD2, 0x04, 0, 0])
    parsed = parse_multi_turn(payload)
    assert parsed.command == CMD_READ_MULTI_TURN
    assert parsed.angle_lsb == 1234
    assert parsed.angle_deg == pytest.approx(12.34)


def test_multi_turn_negative_angle() -> None:
    parsed = parse_multi_turn(_multi_turn_payload(-100))
    assert parsed.angle_lsb == -100
    assert parsed.angle_deg == pytest.approx(-1.0)


def test_multi_turn_rejects_wrong_command() -> None:
    with pytest.raises(ProtocolError, match="Expected command"):
        parse_multi_turn(bytes([0x94, 0, 0, 0, 0, 0, 0, 0]))


def test_matching_reply_0x92_same_id_success() -> None:
    request = build_read_multi_turn()
    reply = _multi_turn_payload(50)
    assert is_matching_reply(
        arbitration_id=0x141,
        data=reply,
        expected_id=0x141,
        expected_command=CMD_READ_MULTI_TURN,
        request=request,
    )


def test_matching_reply_0x92_rejects_echo_wrong_id_dlc_and_command() -> None:
    request = build_read_multi_turn()
    reply = _multi_turn_payload(50)
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=request,
        expected_id=0x141,
        expected_command=CMD_READ_MULTI_TURN,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x241,
        data=reply,
        expected_id=0x141,
        expected_command=CMD_READ_MULTI_TURN,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=reply[:7],
        expected_id=0x141,
        expected_command=CMD_READ_MULTI_TURN,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=bytes([0x9A, 0, 0, 0]) + reply[4:],
        expected_id=0x141,
        expected_command=CMD_READ_MULTI_TURN,
        request=request,
    )


def test_payload_hex() -> None:
    assert payload_hex([0xA8, 0, 10]) == "A8 00 0A"


def test_host_query_payload_is_command_plus_zeros() -> None:
    query = build_read_state1()
    assert query == bytes([0x9A, 0, 0, 0, 0, 0, 0, 0])
    assert is_host_query_payload(query)
    # Observed MS12025 V3 State 1 reply on 0x141
    reply = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
    assert not is_host_query_payload(reply)


def test_matching_reply_same_id_accepts_state1() -> None:
    request = build_read_state1()
    reply = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
    assert is_matching_reply(
        arbitration_id=0x141,
        data=reply,
        expected_id=0x141,
        expected_command=CMD_READ_STATE1,
        request=request,
    )


def test_matching_reply_rejects_local_query_echo() -> None:
    request = build_read_state1()
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=request,
        expected_id=0x141,
        expected_command=CMD_READ_STATE1,
        request=request,
    )


def test_matching_reply_rejects_wrong_id_and_command() -> None:
    request = build_read_state1()
    reply = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
    assert not is_matching_reply(
        arbitration_id=0x241,
        data=reply,
        expected_id=0x141,
        expected_command=CMD_READ_STATE1,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=bytes([0x90, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00]),
        expected_id=0x141,
        expected_command=CMD_READ_STATE1,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=reply[:7],
        expected_id=0x141,
        expected_command=CMD_READ_STATE1,
        request=request,
    )
