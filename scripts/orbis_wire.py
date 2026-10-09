"""UDP packet for one Orbis encoder pair, shared by orbis_stream.py (Pi) and orbis_rx.py (Jetson)."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Mapping

MAGIC = b"AOS1"
# magic, seq, t_real_ns, t_mono_ns, read_ns, elbow mt/pos/flags, shoulder mt/pos/flags
PACKET = struct.Struct("!4sIqqIHHBHHB")
DEFAULT_PORT = 5600
COUNTS_PER_REV = 16384

FLAG_CRC_OK = 0x01
FLAG_ERROR = 0x02
FLAG_WARN = 0x04


def flags_from_frame(frame: Mapping[str, object]) -> int:
    flags = 0
    if frame.get("ok"):
        flags |= FLAG_CRC_OK
    if frame.get("err"):
        flags |= FLAG_ERROR
    if frame.get("warn"):
        flags |= FLAG_WARN
    return flags


def signed16(value: int) -> int:
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def continuous_counts(multiturn: int, pos: int) -> int:
    """Multiturn counter plus 14-bit position as one signed count."""
    return signed16(multiturn) * COUNTS_PER_REV + (int(pos) & 0x3FFF)


def counts_to_deg(counts: float) -> float:
    return float(counts) * 360.0 / COUNTS_PER_REV


@dataclass(frozen=True)
class Joint:
    multiturn: int
    pos: int
    flags: int

    @property
    def crc_ok(self) -> bool:
        return bool(self.flags & FLAG_CRC_OK)

    @property
    def error(self) -> bool:
        return bool(self.flags & FLAG_ERROR)

    @property
    def warn(self) -> bool:
        return bool(self.flags & FLAG_WARN)

    @property
    def valid(self) -> bool:
        return self.crc_ok and not self.error

    @property
    def counts(self) -> int:
        return continuous_counts(self.multiturn, self.pos)

    @property
    def deg(self) -> float:
        return counts_to_deg(self.counts)


@dataclass(frozen=True)
class Sample:
    seq: int
    t_real_ns: int
    t_mono_ns: int
    read_ns: int
    elbow: Joint
    shoulder: Joint


def joint_from_frame(frame: Mapping[str, object]) -> Joint:
    return Joint(
        multiturn=int(frame.get("multiturn", 0)) & 0xFFFF,
        pos=int(frame.get("pos", 0)) & 0x3FFF,
        flags=flags_from_frame(frame),
    )


def pack(sample: Sample) -> bytes:
    return PACKET.pack(
        MAGIC,
        sample.seq & 0xFFFFFFFF,
        sample.t_real_ns,
        sample.t_mono_ns,
        min(max(sample.read_ns, 0), 0xFFFFFFFF),
        sample.elbow.multiturn,
        sample.elbow.pos,
        sample.elbow.flags,
        sample.shoulder.multiturn,
        sample.shoulder.pos,
        sample.shoulder.flags,
    )


def unpack(data: bytes) -> Sample | None:
    """Decode one packet, or None if it is not an encoder packet."""
    if len(data) != PACKET.size:
        return None
    (magic, seq, t_real, t_mono, read_ns,
     e_mt, e_pos, e_flags, s_mt, s_pos, s_flags) = PACKET.unpack(data)
    if magic != MAGIC:
        return None
    return Sample(
        seq=seq,
        t_real_ns=t_real,
        t_mono_ns=t_mono,
        read_ns=read_ns,
        elbow=Joint(e_mt, e_pos, e_flags),
        shoulder=Joint(s_mt, s_pos, s_flags),
    )
