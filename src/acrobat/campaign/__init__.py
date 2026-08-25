"""Pre-mount MS12025 V3 bench campaign helpers.

Importing this package does not open CAN. Campaign CLIs send only verified
``0x92``, ``0xA8``, and ``0x81``. All reported angles are internal motor angle.
"""

from __future__ import annotations

CAMPAIGN_DISCLAIMER = (
    "INTERNAL MOTOR ANGLE ONLY — decoded from 0x92. These results do not "
    "establish output-shaft, elbow-joint, shoulder, torque, power, efficiency, "
    "or thermal-limit accuracy. 0x81 is a verified stop command, not active hold "
    "or braking."
)

__all__ = ["CAMPAIGN_DISCLAIMER"]
