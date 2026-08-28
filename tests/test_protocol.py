"""Unit tests for V2.35 CAN frame packing and parsing."""

from __future__ import annotations

import struct

import pytest

from acrobat.exceptions import ProtocolError
from fixtures.ms12025_v3_0x92 import (
    MS12025_V3_0X92_AFTER_CW,
    MS12025_V3_0X92_AFTER_CW_DEG,
    MS12025_V3_0X92_AFTER_CW_LSB,
    MS12025_V3_0X92_BEFORE_CW,
    MS12025_V3_0X92_BEFORE_CW_DEG,
    MS12025_V3_0X92_BEFORE_CW_LSB,
)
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
    multi_turn_candidates,
    parse_multi_turn,
    parse_single_turn,
    parse_state1,
    parse_state2,
    parse_stop,
    payload_hex,
    wrap_encoder,
    is_host_query_payload,
    is_matching_reply,
    classify_reply_frame,
    REPLY_ACCEPTED,
    REPLY_HOST_QUERY,
    REPLY_WRONG_ID,
    REPLY_WRONG_DLC,
    REPLY_WRONG_OPCODE,
    REPLY_ERROR_FRAME,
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


def test_incremental_first_version_plus_quarter_degree() -> None:
    """LK V2.35 / pyLKMotor 0xA8: DATA[1]=0, speed uint16 LE, angle int32 LE."""

    payload = build_incremental_angle(angle_deg=0.25, speed_dps=2.0)
    assert payload == bytes([0xA8, 0x00, 0x02, 0x00, 0x19, 0x00, 0x00, 0x00])
    assert payload_hex(payload) == "A8 00 02 00 19 00 00 00"


def test_incremental_negative_angle() -> None:
    payload = build_incremental_angle(angle_deg=-0.25, speed_dps=2.0)
    parsed = parse_incremental_angle_command(payload)
    assert payload == bytes([0xA8, 0x00, 0x02, 0x00, 0xE7, 0xFF, 0xFF, 0xFF])
    assert parsed.speed_lsb == 2
    assert parsed.angle_lsb == -25
    assert parsed.angle_deg == pytest.approx(-0.25)
    assert struct.unpack("<i", payload[4:8])[0] == -25


def test_incremental_tenth_degree_at_two_dps() -> None:
    plus = build_incremental_angle(angle_deg=0.10, speed_dps=2.0)
    minus = build_incremental_angle(angle_deg=-0.10, speed_dps=2.0)
    assert plus == bytes([0xA8, 0x00, 0x02, 0x00, 0x0A, 0x00, 0x00, 0x00])
    assert minus == bytes([0xA8, 0x00, 0x02, 0x00, 0xF6, 0xFF, 0xFF, 0xFF])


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


def test_torque_closed_loop_pack_and_parse() -> None:
    from acrobat.protocol import (
        BLOCKED_COMMANDS,
        CMD_TORQUE_CLOSED_LOOP,
        IQ_CONTROL_MAX,
        build_torque_closed_loop,
        parse_torque_closed_loop_command,
        parse_torque_closed_loop_reply,
        torque_closed_loop_iq,
    )

    payload = build_torque_closed_loop(8)
    assert payload == bytes([0xA1, 0, 0, 0, 8, 0, 0, 0])
    assert payload_hex(payload) == "A1 00 00 00 08 00 00 00"
    assert torque_closed_loop_iq(payload) == 8
    assert parse_torque_closed_loop_command(payload).iq_control == 8
    assert CMD_TORQUE_CLOSED_LOOP in BLOCKED_COMMANDS

    negative = build_torque_closed_loop(-8)
    assert negative == bytes([0xA1, 0, 0, 0, 0xF8, 0xFF, 0, 0])
    assert torque_closed_loop_iq(negative) == -8

    full = build_torque_closed_loop(IQ_CONTROL_MAX)
    assert torque_closed_loop_iq(full) == 2048
    with pytest.raises(ProtocolError):
        build_torque_closed_loop(2049)

    reply = struct.pack("<BbhhH", CMD_TORQUE_CLOSED_LOOP, 25, 8, 2, 1000)
    parsed = parse_torque_closed_loop_reply(reply)
    assert parsed.current_raw == 8
    assert parsed.speed_raw == 2
    assert parsed.encoder == 1000
    assert classify_reply_frame(
        arbitration_id=0x141,
        data=payload,
        expected_id=0x141,
        expected_command=CMD_TORQUE_CLOSED_LOOP,
        request=payload,
    ) == REPLY_HOST_QUERY
    assert classify_reply_frame(
        arbitration_id=0x141,
        data=reply,
        expected_id=0x141,
        expected_command=CMD_TORQUE_CLOSED_LOOP,
        request=payload,
    ) == REPLY_ACCEPTED


def test_single_turn_angle() -> None:
    angle_lsb = 12345  # 123.45 deg
    payload = bytes([CMD_READ_SINGLE_TURN, 0, 0, 0]) + angle_lsb.to_bytes(
        4, "little", signed=True
    )
    parsed = parse_single_turn(payload)
    assert parsed.angle_lsb == 12345
    assert parsed.angle_deg == pytest.approx(123.45)


def test_multi_turn_captured_before_and_after_clockwise() -> None:
    """MS12025 V3 0x92 fixtures: DATA[1:7] signed LE, not RMD-X DATA[4:7]."""

    before = parse_multi_turn(MS12025_V3_0X92_BEFORE_CW)
    after = parse_multi_turn(MS12025_V3_0X92_AFTER_CW)
    assert before.payload == bytes([0x92, 0x05, 0xFC, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF])
    assert after.payload == bytes([0x92, 0x78, 0x04, 0x00, 0x00, 0x00, 0x00, 0x00])
    assert before.layout == "data1_i56le"
    assert before.angle_lsb == MS12025_V3_0X92_BEFORE_CW_LSB
    assert after.angle_lsb == MS12025_V3_0X92_AFTER_CW_LSB
    assert before.angle_deg == pytest.approx(MS12025_V3_0X92_BEFORE_CW_DEG)
    assert after.angle_deg == pytest.approx(MS12025_V3_0X92_AFTER_CW_DEG)
    assert after.angle_lsb > before.angle_lsb


def test_multi_turn_rmdx_data4_inconsistent_with_rotation() -> None:
    before = {item.key: item for item in multi_turn_candidates(MS12025_V3_0X92_BEFORE_CW)}
    after = {item.key: item for item in multi_turn_candidates(MS12025_V3_0X92_AFTER_CW)}
    assert before["data4_i32le_rmdx"].verified is False
    assert before["data4_i32le_rmdx"].angle_deg == pytest.approx(-0.01)
    assert after["data4_i32le_rmdx"].angle_deg == pytest.approx(0.0)
    assert before["data1_i56le"].verified is True


def test_multi_turn_rejects_wrong_command() -> None:
    with pytest.raises(ProtocolError, match="Expected command"):
        parse_multi_turn(bytes([0x94, 0, 0, 0, 0, 0, 0, 0]))


def test_matching_reply_0x92_same_id_success() -> None:
    request = build_read_multi_turn()
    assert is_matching_reply(
        arbitration_id=0x141,
        data=MS12025_V3_0X92_AFTER_CW,
        expected_id=0x141,
        expected_command=CMD_READ_MULTI_TURN,
        request=request,
    )


def test_matching_reply_0x92_rejects_echo_wrong_id_dlc_and_command() -> None:
    request = build_read_multi_turn()
    reply = MS12025_V3_0X92_AFTER_CW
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
        data=bytes([0x9A]) + reply[1:],
        expected_id=0x141,
        expected_command=CMD_READ_MULTI_TURN,
        request=request,
    )


def test_matching_reply_0xa8_accepts_status_and_rejects_echo() -> None:
    request = build_incremental_angle(angle_deg=0.25, speed_dps=2.0)
    status = bytes([0xA8, 0x20, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
    assert is_matching_reply(
        arbitration_id=0x141,
        data=status,
        expected_id=0x141,
        expected_command=CMD_INCREMENTAL_ANGLE,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=request,
        expected_id=0x141,
        expected_command=CMD_INCREMENTAL_ANGLE,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x241,
        data=status,
        expected_id=0x141,
        expected_command=CMD_INCREMENTAL_ANGLE,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=status[:7],
        expected_id=0x141,
        expected_command=CMD_INCREMENTAL_ANGLE,
        request=request,
    )
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=bytes([0x9A]) + status[1:],
        expected_id=0x141,
        expected_command=CMD_INCREMENTAL_ANGLE,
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


def test_query_shaped_0x92_is_never_a_matching_reply() -> None:
    request = build_read_multi_turn()
    assert request == bytes([0x92, 0, 0, 0, 0, 0, 0, 0])
    assert (
        classify_reply_frame(
            arbitration_id=0x141,
            data=request,
            expected_id=0x141,
            expected_command=CMD_READ_MULTI_TURN,
            request=request,
        )
        == REPLY_HOST_QUERY
    )
    assert not is_matching_reply(
        arbitration_id=0x141,
        data=request,
        expected_id=0x141,
        expected_command=CMD_READ_MULTI_TURN,
        request=request,
    )


def test_classify_reply_reasons() -> None:
    request = build_read_multi_turn()
    valid = MS12025_V3_0X92_AFTER_CW
    assert (
        classify_reply_frame(
            arbitration_id=0x141,
            data=valid,
            expected_id=0x141,
            expected_command=CMD_READ_MULTI_TURN,
            request=request,
        )
        == REPLY_ACCEPTED
    )
    assert (
        classify_reply_frame(
            arbitration_id=0x241,
            data=valid,
            expected_id=0x141,
            expected_command=CMD_READ_MULTI_TURN,
            request=request,
        )
        == REPLY_WRONG_ID
    )
    assert (
        classify_reply_frame(
            arbitration_id=0x141,
            data=valid[:7],
            expected_id=0x141,
            expected_command=CMD_READ_MULTI_TURN,
            request=request,
        )
        == REPLY_WRONG_DLC
    )
    assert (
        classify_reply_frame(
            arbitration_id=0x141,
            data=bytes([0x9A, 0, 0, 0, 0, 0, 0, 0]),
            expected_id=0x141,
            expected_command=CMD_READ_MULTI_TURN,
            request=request,
        )
        == REPLY_WRONG_OPCODE
    )
    assert (
        classify_reply_frame(
            arbitration_id=0x141,
            data=valid,
            expected_id=0x141,
            expected_command=CMD_READ_MULTI_TURN,
            request=request,
            is_error_frame=True,
        )
        == REPLY_ERROR_FRAME
    )
