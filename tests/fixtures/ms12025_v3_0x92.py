"""Captured 0x92 replies from the bench MS12025 V3 (same-ID 0x141).

These frames were recorded around a manual clockwise rotation. They are the
source of truth for this firmware's 0x92 layout.
"""

from __future__ import annotations

# Before manual clockwise rotation.
MS12025_V3_0X92_BEFORE_CW = bytes.fromhex("9205FCFFFFFFFFFF")
# After manual clockwise rotation.
MS12025_V3_0X92_AFTER_CW = bytes.fromhex("9278040000000000")

# LK V2.35 / pyLKMotor read_multi_turn_angle: DATA[1:7] signed LE, 0.01 deg/LSB.
MS12025_V3_0X92_BEFORE_CW_LSB = -1019
MS12025_V3_0X92_AFTER_CW_LSB = 1144
MS12025_V3_0X92_BEFORE_CW_DEG = -10.19
MS12025_V3_0X92_AFTER_CW_DEG = 11.44
