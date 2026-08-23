"""Safety interlocks for Acrobat bench tests.

These helpers never open a CAN bus. Callers must still send stop ``0x81`` from
``MotorCAN`` on exit. Motion is not implemented in this release; the
incremental-move validator and armed countdown exist so a later CLI cannot
bypass the same limits.
"""

from __future__ import annotations

import sys
import time

from acrobat.config import SafetyConfig
from acrobat.exceptions import (
    MotorFaultError,
    MotorNotArmedError,
    SafetyError,
    VoltageOutOfRangeError,
)
from acrobat.protocol import State1


def require_armed(armed: bool, *, action: str) -> None:
    """Reject enable/motion unless the caller explicitly armed the session."""

    if not armed:
        raise MotorNotArmedError(
            f"Refusing to {action}: session is not armed. Live motion requires "
            "an explicit --arm flag on a motion CLI (not implemented yet)."
        )


def evaluate_state1_health(state: State1, safety: SafetyConfig) -> list[str]:
    """Return human-readable health failures for a State 1 reading.

    Temperature is ignored: it is unvalidated on this motor.
    Software cannot observe or enforce PSU current limit.
    """

    failures: list[str] = []
    if state.error_byte != 0:
        failures.append(
            f"State 1 error byte is 0x{state.error_byte:02X} (must be 0x00)"
        )
    if not safety.voltage_min_v <= state.voltage_v <= safety.voltage_max_v:
        failures.append(
            f"Supply {state.voltage_v:.2f} V is outside "
            f"[{safety.voltage_min_v:.2f}, {safety.voltage_max_v:.2f}] V"
        )
    return failures


def require_healthy_state1(state: State1, safety: SafetyConfig) -> None:
    """Raise if error byte is nonzero or voltage is out of bounds."""

    failures = evaluate_state1_health(state, safety)
    if not failures:
        return
    detail = "; ".join(failures)
    if state.error_byte != 0:
        raise MotorFaultError(detail)
    raise VoltageOutOfRangeError(detail)


def validate_incremental_move(
    *,
    angle_deg: float,
    speed_dps: float,
    safety: SafetyConfig,
    armed: bool,
) -> None:
    """Reject an incremental (0xA8) request that exceeds configured caps.

    This does not send a frame. A future motion CLI must call this before
    packing ``0xA8``.
    """

    require_armed(armed, action=f"command incremental move of {angle_deg} deg")
    if abs(angle_deg) > safety.max_incremental_angle_deg:
        raise SafetyError(
            f"Requested |angle| {abs(angle_deg):.4f} deg exceeds "
            f"safety.max_incremental_angle_deg={safety.max_incremental_angle_deg}"
        )
    if speed_dps < safety.min_speed_dps:
        raise SafetyError(
            f"Requested speed {speed_dps} deg/s is below "
            f"safety.min_speed_dps={safety.min_speed_dps}"
        )
    if speed_dps > safety.max_speed_dps:
        raise SafetyError(
            f"Requested speed {speed_dps} deg/s exceeds "
            f"safety.max_speed_dps={safety.max_speed_dps}"
        )


def warn_and_countdown(seconds: float, *, message: str) -> None:
    """Print an armed-motion warning and block for ``seconds``.

    ``safety.motion_countdown_s`` is validated to be at least 3 seconds.
    """

    stream = sys.stderr
    print(file=stream)
    print("============================================================", file=stream)
    print("WARNING: ARMED MOTOR SESSION", file=stream)
    print(message, file=stream)
    print("E-stop: acrobat-estop   or   bash scripts/estop.sh", file=stream)
    print("Ctrl+C now to abort. Motor stop 0x81 is sent on exit.", file=stream)
    print("============================================================", file=stream)
    remaining = max(0, int(round(seconds)))
    for step in range(remaining, 0, -1):
        print(f"Motion countdown: {step}...", file=stream, flush=True)
        time.sleep(1.0)
    print("Countdown complete.", file=stream, flush=True)
