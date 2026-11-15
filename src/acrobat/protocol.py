"""LK-TECH / Lingkong MS-series CAN protocol V2.35 helpers.

This module only packs and parses classical CAN payloads (DLC = 8). It never
opens a bus and never sends frames.

Validated on one MS12025 V3 (node ID 1, command ID 0x141):

* Replies use the **same** 11-bit arbitration ID as the command (``0x140 +
  node_id``), not ``0x240 + node_id``. Observed on ``can0``: host query
  ``141#9A00000000000000``, motor reply ``141#9AC900F000000000``.
* Stop ``0x81`` and enable ``0x88`` are eight-byte frames with zeros after the
  command byte.
* Encoder reply ``0x90`` uses little-endian uint16 fields; the motor behaves
  like a 14-bit encoder (range 0–16383) with
  ``corrected = (raw - offset) mod 16384``.
* Incremental position with speed limit ``0xA8`` follows pyLKMotor
  ``incremental_position_control`` / LK V2.35 MS-series: ``DATA[1] = 0x00``,
  ``DATA[2:4]`` is max speed as uint16 little-endian (1 deg/s per LSB),
  ``DATA[4:8]`` is the signed increment as int32 little-endian
  (0.01 deg/LSB). This is **not** the RMD-X V3/V4 ``0xA8`` layout.
  Example: ``A8 00 0A 00 64 00 00 00`` is +1.00 deg at 10 deg/s.
  First-version bench command: ``A8 00 02 00 19 00 00 00`` is +0.25 deg at
  2 deg/s.
* Torque closed-loop ``0xA1`` (LK V2.35): ``iqControl`` is a signed int16
  little-endian in ``DATA[4:5]``, range −2048..2048; other data bytes are
  zero. The vendor protocol documents this for MF / MH / MG. Support on
  MS12025 V3 is **unconfirmed**. Packing does not transmit. Campaign CLIs
  never send ``0xA1``. Multi-motor broadcast ``0x280`` is not implemented.
* Multi-turn angle read ``0x92`` on this MS12025 V3 follows the LK V2.35 /
  MS-series CAN layout used by pyLKMotor ``read_multi_turn_angle`` (official
  ``can_protocol.pdf`` / LK Motor Tool V2.35), **not** RMD-X V3/V4:
  ``DATA[1:7]`` is a signed little-endian integer (documented as int64
  starting at DATA[1]) at 0.01 deg/LSB. Request is
  ``92 00 00 00 00 00 00 00``. Captured clockwise pair: ``92 05 FC FF FF FF
  FF FF`` (−10.19°) then ``92 78 04 00 00 00 00 00`` (+11.44°). This is a
  read, not the blocked motion command ``0xA2``. Single-turn ``0x94`` is a
  different command and still uses ``DATA[4:7]`` in that same source.

Commands that change PID, acceleration, ROM, or open-loop current are not
implemented here.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Final, Sequence

from acrobat.exceptions import ProtocolError

DLC: Final[int] = 8
ENCODER_MODULUS_14BIT: Final[int] = 16384

CMD_STOP: Final[int] = 0x81
CMD_ENABLE: Final[int] = 0x88
CMD_READ_ENCODER: Final[int] = 0x90
CMD_READ_MULTI_TURN: Final[int] = 0x92
CMD_READ_SINGLE_TURN: Final[int] = 0x94
CMD_READ_STATE1: Final[int] = 0x9A
CMD_READ_STATE2: Final[int] = 0x9C
CMD_TORQUE_CLOSED_LOOP: Final[int] = 0xA1
CMD_INCREMENTAL_ANGLE: Final[int] = 0xA8

IQ_CONTROL_MIN: Final[int] = -2048
IQ_CONTROL_MAX: Final[int] = 2048
# MotorCAN / acrobat-torque-probe transmit cap. Vendor full-scale is ±2048.
# Hard cap on |iqControl| for every 0xA1 sender (vendor full-scale ±2048).
# Raised from 32 to 1024 on 2026-11-14 at the operator's request: mounted
# calibration showed ~5–7e-4 N·m per count, so 32 counts barely moved the arm.
# Runs stay bounded by the tools' tilt/shoulder/speed autostops and the e-stop.
TORQUE_PROBE_MAX_ABS_IQ: Final[int] = 1024

ANGLE_LSB_DEG: Final[float] = 0.01
SPEED_LSB_DPS: Final[float] = 1.0
VOLTAGE_LSB_V: Final[float] = 0.1

# Read / stop / enable query-style frames used on this bench.
IMPLEMENTED_COMMANDS: Final[frozenset[int]] = frozenset(
    {
        CMD_STOP,
        CMD_ENABLE,
        CMD_READ_ENCODER,
        CMD_READ_MULTI_TURN,
        CMD_READ_SINGLE_TURN,
        CMD_READ_STATE1,
        CMD_READ_STATE2,
        CMD_INCREMENTAL_ANGLE,
    }
)

# Never pack these. MotorCAN also refuses to transmit them.
BLOCKED_COMMANDS: Final[frozenset[int]] = frozenset(
    {
        0x1F,  # typical factory / ROM restore
        0x31,  # write PID to RAM
        0x32,  # write PID to ROM
        0x34,  # write acceleration
        0x43,  # write acceleration (some firmware)
        0xA0,  # open-loop control (documented MS-series path; never sent)
        0xA1,  # torque closed-loop (LK V2.35; MotorCAN may send only with a flag)
        0xA2,  # multi-turn absolute position
        0xA4,  # single-turn absolute position
        0xA6,  # incremental (older encoding)
    }
)

Payload = bytes | bytearray | Sequence[int]


def payload_hex(data: Payload) -> str:
    """Return a space-separated uppercase hex string, e.g. ``A8 00 0A 00``."""

    return " ".join(f"{byte:02X}" for byte in bytes(data))


def _as_payload(data: Payload, *, expected_command: int | None = None) -> bytes:
    raw = bytes(data)
    if len(raw) != DLC:
        raise ProtocolError(f"Expected DLC={DLC} bytes, got {len(raw)}: {payload_hex(raw)}")
    if expected_command is not None and raw[0] != expected_command:
        raise ProtocolError(
            f"Expected command 0x{expected_command:02X}, got 0x{raw[0]:02X} "
            f"({payload_hex(raw)})"
        )
    return raw


def is_host_query_payload(data: Payload) -> bool:
    """True if *data* is an 8-byte host query: command byte plus seven zeros.

    LK-TECH read/stop/enable commands are sent as ``CMD 00 00 00 00 00 00 00``.
    On MS12025 V3 the motor replies on the same CAN ID, so this exact pattern
    must not be treated as a reply. Observed State 1 pair::

        request  9A 00 00 00 00 00 00 00
        reply    9A C9 00 F0 00 00 00 00
    """

    raw = bytes(data)
    return len(raw) == DLC and raw[1:] == bytes(7)


REPLY_ACCEPTED: Final[str] = "accepted"
REPLY_WRONG_ID: Final[str] = "wrong_id"
REPLY_WRONG_DLC: Final[str] = "wrong_dlc"
REPLY_WRONG_OPCODE: Final[str] = "wrong_opcode"
REPLY_HOST_QUERY: Final[str] = "query_shaped_host_query"
REPLY_ERROR_FRAME: Final[str] = "error_frame"
REPLY_REMOTE_FRAME: Final[str] = "remote_frame"


def classify_reply_frame(
    *,
    arbitration_id: int,
    data: Payload,
    expected_id: int,
    expected_command: int,
    request: bytes,
    is_error_frame: bool = False,
    is_remote_frame: bool = False,
) -> str:
    """Classify one RX frame against an expected motor reply.

    A host-query echo (command byte plus seven zeros), including
    ``92 00 00 00 00 00 00 00``, is never accepted as a valid reply.
    That payload is treated as a host-originated query (SocketCAN local
    echo is already disabled via ``receive_own_messages=false``; remaining
    copies are typically MCP251x on-wire self-RX of TX on the same ID).
    """

    if is_error_frame:
        return REPLY_ERROR_FRAME
    if is_remote_frame:
        return REPLY_REMOTE_FRAME
    raw = bytes(data)
    if arbitration_id != expected_id:
        return REPLY_WRONG_ID
    if len(raw) != DLC:
        return REPLY_WRONG_DLC
    if raw[0] != expected_command:
        return REPLY_WRONG_OPCODE
    if raw == bytes(request) or is_host_query_payload(raw):
        return REPLY_HOST_QUERY
    return REPLY_ACCEPTED


def is_matching_reply(
    *,
    arbitration_id: int,
    data: Payload,
    expected_id: int,
    expected_command: int,
    request: bytes,
) -> bool:
    """Return True if *data* is an 8-byte motor reply for *expected_command*.

    Rejects the wrong CAN ID, the wrong DLC, the wrong command byte, and a
    local echo of the host query (``9A 00 00 00 00 00 00 00`` for State 1).
    """

    return classify_reply_frame(
        arbitration_id=arbitration_id,
        data=data,
        expected_id=expected_id,
        expected_command=expected_command,
        request=request,
    ) == REPLY_ACCEPTED


def _zeros_command(command: int) -> bytes:
    if command not in IMPLEMENTED_COMMANDS:
        raise ProtocolError(f"Command 0x{command:02X} is not implemented by this package")
    if command in BLOCKED_COMMANDS:
        raise ProtocolError(f"Command 0x{command:02X} is blocked")
    return bytes((command, 0, 0, 0, 0, 0, 0, 0))


def build_stop() -> bytes:
    """Build motor stop / off command ``0x81``."""

    return _zeros_command(CMD_STOP)


def build_enable() -> bytes:
    """Build motor-on command ``0x88``.

    Packing this frame does not send it. ``MotorCAN.enable`` is required to
    transmit, and that method itself requires an armed session.
    """

    return _zeros_command(CMD_ENABLE)


def build_read_encoder() -> bytes:
    """Build encoder query ``0x90``."""

    return _zeros_command(CMD_READ_ENCODER)


def build_read_multi_turn() -> bytes:
    """Build multi-turn angle query ``0x92``."""

    return _zeros_command(CMD_READ_MULTI_TURN)


def build_read_state1() -> bytes:
    """Build motor state 1 query ``0x9A``."""

    return _zeros_command(CMD_READ_STATE1)


def build_read_state2() -> bytes:
    """Build motor state 2 query ``0x9C``."""

    return _zeros_command(CMD_READ_STATE2)


def build_read_single_turn() -> bytes:
    """Build single-turn angle query ``0x94``."""

    return _zeros_command(CMD_READ_SINGLE_TURN)


def build_torque_closed_loop(iq_control: int) -> bytes:
    """Build torque-current closed-loop command ``0xA1``.

    LK V2.35 layout: ``DATA[0]=0xA1``, ``DATA[1:4]=0``, ``DATA[4:6]`` signed
    int16 little-endian ``iqControl`` (−2048..2048), ``DATA[6:8]=0``.

    This function only packs bytes. It does not transmit and does not apply
    the bench probe current cap. ``0xA1`` remains in ``BLOCKED_COMMANDS``;
    ``MotorCAN`` will not send the frame unless ``allow_torque_closed_loop``
    is set. Campaign CLIs never set that flag.
    """

    iq = int(iq_control)
    if iq < IQ_CONTROL_MIN or iq > IQ_CONTROL_MAX:
        raise ProtocolError(
            f"iqControl {iq} is outside [{IQ_CONTROL_MIN}, {IQ_CONTROL_MAX}]"
        )
    payload = bytearray(DLC)
    payload[0] = CMD_TORQUE_CLOSED_LOOP
    payload[4:6] = iq.to_bytes(2, "little", signed=True)
    return bytes(payload)


def torque_closed_loop_iq(payload: Payload) -> int:
    """Return the packed ``iqControl`` int16 from an ``0xA1`` command frame."""

    raw = _as_payload(payload, expected_command=CMD_TORQUE_CLOSED_LOOP)
    return int.from_bytes(raw[4:6], "little", signed=True)


def build_incremental_angle(*, angle_deg: float, speed_dps: float) -> bytes:
    """Build incremental angle command ``0xA8`` with a speed limit.

    Parameters
    ----------
    angle_deg:
        Signed increment in degrees. Scale is 0.01 deg/LSB (int32 LE).
    speed_dps:
        Speed limit in deg/s. Scale is 1 deg/s per LSB (uint16 LE).

    Notes
    -----
    This function only packs bytes. It does not apply bench safety limits and
    does not transmit. Layout is LK V2.35 / pyLKMotor
    ``incremental_position_control`` (``DATA[1]`` null, speed uint16 LE in
    ``DATA[2:4]``, increment int32 LE in ``DATA[4:8]``). Example:
    ``+1.00°`` at ``10 deg/s`` packs to ``A8 00 0A 00 64 00 00 00``.
    """

    if speed_dps < 0:
        raise ProtocolError(f"Speed limit must be non-negative, got {speed_dps}")

    speed_lsb = int(round(speed_dps / SPEED_LSB_DPS))
    if not 0 <= speed_lsb <= 0xFFFF:
        raise ProtocolError(f"Speed {speed_dps} deg/s does not fit in uint16 LSB units")

    angle_lsb = int(round(angle_deg / ANGLE_LSB_DEG))
    try:
        packed_angle = angle_lsb.to_bytes(4, "little", signed=True)
    except OverflowError as exc:
        raise ProtocolError(
            f"Angle {angle_deg} deg does not fit in int32 at 0.01 deg/LSB"
        ) from exc

    payload = bytearray(DLC)
    payload[0] = CMD_INCREMENTAL_ANGLE
    payload[1] = 0
    payload[2:4] = speed_lsb.to_bytes(2, "little", signed=False)
    payload[4:8] = packed_angle
    return bytes(payload)


def wrap_encoder(raw: int, offset: int, *, modulus: int = ENCODER_MODULUS_14BIT) -> int:
    """Return ``(raw - offset) mod modulus`` using Python's always-positive modulo."""

    if modulus <= 0:
        raise ProtocolError(f"Encoder modulus must be positive, got {modulus}")
    return (int(raw) - int(offset)) % modulus


@dataclass(frozen=True)
class StopCommand:
    """Parsed stop command ``0x81``."""

    command: int
    payload: bytes


@dataclass(frozen=True)
class EnableCommand:
    """Parsed enable command ``0x88``."""

    command: int
    payload: bytes


@dataclass(frozen=True)
class IncrementalAngleCommand:
    """Parsed incremental angle command ``0xA8``."""

    command: int
    speed_lsb: int
    angle_lsb: int
    speed_dps: float
    angle_deg: float
    payload: bytes


@dataclass(frozen=True)
class EncoderReading:
    """Parsed encoder reply ``0x90``."""

    command: int
    corrected: int
    raw: int
    offset: int
    payload: bytes

    def expected_corrected(self, *, modulus: int = ENCODER_MODULUS_14BIT) -> int:
        """Corrected counts implied by ``(raw - offset) mod modulus``."""

        return wrap_encoder(self.raw, self.offset, modulus=modulus)

    def matches_wraparound(self, *, modulus: int = ENCODER_MODULUS_14BIT) -> bool:
        """True if the motor's corrected field matches the wraparound relation."""

        return self.corrected == self.expected_corrected(modulus=modulus)


@dataclass(frozen=True)
class State1:
    """Parsed motor state 1 reply ``0x9A``.

    Temperature is parsed as a signed byte because that is the common V2.35
    layout, but it is **unvalidated** on this motor and must not be used as a
    trip condition.
    """

    command: int
    temperature_raw: int
    voltage_raw: int
    voltage_v: float
    error_byte: int
    reserved: tuple[int, int, int]
    payload: bytes

    @property
    def error_clear(self) -> bool:
        """True when the error byte is zero."""

        return self.error_byte == 0


@dataclass(frozen=True)
class State2:
    """Parsed motor state 2 reply ``0x9C``.

    ``current_raw`` is a signed 16-bit field that may be related to current or
    torque effort. It is **not** treated as calibrated torque.
    """

    command: int
    temperature_raw: int
    current_raw: int
    speed_raw: int
    encoder: int
    payload: bytes


@dataclass(frozen=True)
class TorqueClosedLoopCommand:
    """Parsed torque closed-loop **command** payload ``0xA1``."""

    command: int
    iq_control: int
    payload: bytes


@dataclass(frozen=True)
class TorqueClosedLoopReply:
    """Parsed torque closed-loop **reply** ``0xA1``.

    Layout matches State 2: temperature int8, realized ``iq`` int16, speed
    int16 (1 deg/s per LSB), encoder uint16. ``current_raw`` is **not**
    treated as calibrated torque in newton-metres.
    """

    command: int
    temperature_raw: int
    current_raw: int
    speed_raw: int
    encoder: int
    payload: bytes


@dataclass(frozen=True)
class AngleFieldCandidate:
    """One possible decode of an 0x92 payload.

    ``verified`` is True only for the LK V2.35 / MS12025 V3 bench layout.
    """

    key: str
    label: str
    raw_lsb: int
    angle_deg: float
    verified: bool
    notes: str


@dataclass(frozen=True)
class MultiTurnAngle:
    """Parsed multi-turn angle reply ``0x92``.

    Primary field (``angle_lsb`` / ``angle_deg``) uses LK Motor Tool V2.35 /
    MS-series CAN protocol: ``DATA[1:7]`` signed little-endian, 0.01 deg/LSB.
    That matches the MS12025 V3 clockwise capture pair. RMD-X V3/V4
    ``DATA[4:7] int32`` is listed in ``candidates`` and marked unverified.
    """

    command: int
    angle_lsb: int
    angle_deg: float
    payload: bytes
    layout: str
    candidates: tuple[AngleFieldCandidate, ...]


@dataclass(frozen=True)
class SingleTurnAngle:
    """Parsed single-turn angle reply ``0x94``.

    Angle scale is 0.01 deg/LSB (int32, little-endian), matching the V2.35
    command encoding used by ``0xA8``.
    """

    command: int
    angle_lsb: int
    angle_deg: float
    payload: bytes


def parse_stop(data: Payload) -> StopCommand:
    """Parse a stop command / echo ``0x81``."""

    payload = _as_payload(data, expected_command=CMD_STOP)
    return StopCommand(command=payload[0], payload=payload)


def parse_enable(data: Payload) -> EnableCommand:
    """Parse an enable command / echo ``0x88``."""

    payload = _as_payload(data, expected_command=CMD_ENABLE)
    return EnableCommand(command=payload[0], payload=payload)


def parse_incremental_angle_command(data: Payload) -> IncrementalAngleCommand:
    """Parse an incremental angle **command** payload ``0xA8``.

    Reply layout after a successful move is not treated as validated on this
    motor, so this parser only unpacks the host-to-motor encoding.
    """

    payload = _as_payload(data, expected_command=CMD_INCREMENTAL_ANGLE)
    command, _pad, speed_lsb, angle_lsb = struct.unpack("<BBHi", payload)
    return IncrementalAngleCommand(
        command=command,
        speed_lsb=speed_lsb,
        angle_lsb=angle_lsb,
        speed_dps=speed_lsb * SPEED_LSB_DPS,
        angle_deg=angle_lsb * ANGLE_LSB_DEG,
        payload=payload,
    )


def parse_encoder(data: Payload) -> EncoderReading:
    """Parse encoder reply ``0x90``."""

    payload = _as_payload(data, expected_command=CMD_READ_ENCODER)
    command, _pad, corrected, raw, offset = struct.unpack("<BBHHH", payload)
    return EncoderReading(
        command=command,
        corrected=corrected,
        raw=raw,
        offset=offset,
        payload=payload,
    )


def parse_state1(data: Payload) -> State1:
    """Parse motor state 1 reply ``0x9A``."""

    payload = _as_payload(data, expected_command=CMD_READ_STATE1)
    command, temperature_raw, reserved2, voltage_raw, reserved5, reserved6, error_byte = (
        struct.unpack("<BbBHBBB", payload)
    )
    return State1(
        command=command,
        temperature_raw=temperature_raw,
        voltage_raw=voltage_raw,
        voltage_v=voltage_raw * VOLTAGE_LSB_V,
        error_byte=error_byte,
        reserved=(reserved2, reserved5, reserved6),
        payload=payload,
    )


def parse_state2(data: Payload) -> State2:
    """Parse motor state 2 reply ``0x9C``."""

    payload = _as_payload(data, expected_command=CMD_READ_STATE2)
    command, temperature_raw, current_raw, speed_raw, encoder = struct.unpack(
        "<BbhhH", payload
    )
    return State2(
        command=command,
        temperature_raw=temperature_raw,
        current_raw=current_raw,
        speed_raw=speed_raw,
        encoder=encoder,
        payload=payload,
    )


def parse_torque_closed_loop_command(data: Payload) -> TorqueClosedLoopCommand:
    """Parse a host-to-motor ``0xA1`` command payload."""

    payload = _as_payload(data, expected_command=CMD_TORQUE_CLOSED_LOOP)
    return TorqueClosedLoopCommand(
        command=payload[0],
        iq_control=torque_closed_loop_iq(payload),
        payload=payload,
    )


def parse_torque_closed_loop_reply(data: Payload) -> TorqueClosedLoopReply:
    """Parse a motor ``0xA1`` reply. Fields are uncalibrated; not newton-metres."""

    payload = _as_payload(data, expected_command=CMD_TORQUE_CLOSED_LOOP)
    command, temperature_raw, current_raw, speed_raw, encoder = struct.unpack(
        "<BbhhH", payload
    )
    return TorqueClosedLoopReply(
        command=command,
        temperature_raw=temperature_raw,
        current_raw=current_raw,
        speed_raw=speed_raw,
        encoder=encoder,
        payload=payload,
    )


def _signed_int_le(data: bytes) -> int:
    return int.from_bytes(data, byteorder="little", signed=True)


def multi_turn_candidates(data: Payload) -> tuple[AngleFieldCandidate, ...]:
    """Return labeled 0x92 decode candidates. Only one is bench-verified."""

    payload = _as_payload(data, expected_command=CMD_READ_MULTI_TURN)
    data1_i56 = _signed_int_le(payload[1:8])
    data1_i32 = _signed_int_le(payload[1:5])
    data1_i16 = _signed_int_le(payload[1:3])
    data4_i32 = _signed_int_le(payload[4:8])
    return (
        AngleFieldCandidate(
            key="data1_i56le",
            label="DATA[1:7] signed 7-byte LE, 0.01 deg/LSB",
            raw_lsb=data1_i56,
            angle_deg=data1_i56 * ANGLE_LSB_DEG,
            verified=True,
            notes=(
                "LK Motor Tool V2.35 / MS-series CAN protocol (motorAngle "
                "starts at DATA[1], documented as int64). Confirmed on this "
                "MS12025 V3 by a clockwise rotation pair."
            ),
        ),
        AngleFieldCandidate(
            key="data1_i32le",
            label="DATA[1:4] signed int32 LE, 0.01 deg/LSB",
            raw_lsb=data1_i32,
            angle_deg=data1_i32 * ANGLE_LSB_DEG,
            verified=False,
            notes=(
                "Same numeric result as the 7-byte field on the captured "
                "frames. UNVERIFIED as the specified field width."
            ),
        ),
        AngleFieldCandidate(
            key="data1_i16le",
            label="DATA[1:2] signed int16 LE, 0.01 deg/LSB",
            raw_lsb=data1_i16,
            angle_deg=data1_i16 * ANGLE_LSB_DEG,
            verified=False,
            notes=(
                "Same numeric result as the 7-byte field on the captured "
                "frames. UNVERIFIED; too narrow for a documented multi-turn range."
            ),
        ),
        AngleFieldCandidate(
            key="data4_i32le_rmdx",
            label="DATA[4:7] signed int32 LE, 0.01 deg/LSB (RMD-X V3/V4)",
            raw_lsb=data4_i32,
            angle_deg=data4_i32 * ANGLE_LSB_DEG,
            verified=False,
            notes=(
                "RMD-X V3/V4 layout. UNVERIFIED and inconsistent with the "
                "MS12025 V3 clockwise capture (yields −0.01° then 0.00°). "
                "Do not use on this firmware."
            ),
        ),
    )


def parse_multi_turn(data: Payload) -> MultiTurnAngle:
    """Parse multi-turn angle reply ``0x92`` using the LK V2.35 MS-series layout.

    Primary units: signed little-endian integer in ``DATA[1:7]``, 0.01 deg/LSB.
    """

    payload = _as_payload(data, expected_command=CMD_READ_MULTI_TURN)
    candidates = multi_turn_candidates(payload)
    primary = next(item for item in candidates if item.verified)
    return MultiTurnAngle(
        command=payload[0],
        angle_lsb=primary.raw_lsb,
        angle_deg=primary.angle_deg,
        payload=payload,
        layout=primary.key,
        candidates=candidates,
    )


def parse_single_turn(data: Payload) -> SingleTurnAngle:
    """Parse single-turn angle reply ``0x94``."""

    payload = _as_payload(data, expected_command=CMD_READ_SINGLE_TURN)
    angle_lsb = struct.unpack_from("<i", payload, 4)[0]
    return SingleTurnAngle(
        command=payload[0],
        angle_lsb=angle_lsb,
        angle_deg=angle_lsb * ANGLE_LSB_DEG,
        payload=payload,
    )
