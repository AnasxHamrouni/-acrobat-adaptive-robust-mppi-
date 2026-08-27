"""Safety interlocks for Acrobat bench tests.

These helpers never open a CAN bus. Callers must still send stop ``0x81`` from
``MotorCAN`` on exit. The first motion CLI may send one armed incremental
``0xA8`` after confirmation, countdown, and State 1 preflight.
"""

from __future__ import annotations

import math
import sys
import time
from typing import Final, Sequence

from acrobat.config import SafetyConfig
from acrobat.exceptions import (
    MotorFaultError,
    MotorNotArmedError,
    SafetyError,
    VoltageOutOfRangeError,
)
from acrobat.protocol import State1

# First-version acrobat-incremental-position-test caps. YAML may be looser;
# this CLI still refuses anything outside this window.
FIRST_INCREMENTAL_ABS_DEG: Final[float] = 0.25
FIRST_INCREMENTAL_SPEED_DPS: Final[float] = 2.0
FIRST_OPERATION_TIMEOUT_S: Final[float] = 8.0
FIRST_CHARACTERIZE_MAX_COMMANDS: Final[int] = 6
FIRST_CHARACTERIZE_SESSION_S: Final[float] = 90.0
CHARACTERIZE_ALLOWED_ABS_DEG: Final[tuple[float, ...]] = (0.10, 0.25)
FIRST_POST_STOP_DRIFT_SESSION_S: Final[float] = 25.0
POST_STOP_DRIFT_ALLOWED_ABS_DEG: Final[tuple[float, ...]] = CHARACTERIZE_ALLOWED_ABS_DEG
POST_STOP_DRIFT_EXTENDED_MAX_ABS_DEG: Final[float] = 0.50
POST_STOP_DRIFT_BASELINE_MAX_ABS_DEG: Final[float] = FIRST_INCREMENTAL_ABS_DEG

# Pre-mount campaign hard caps. YAML safety.max_incremental_angle_deg (1.0)
# still binds the original first-version CLIs. Campaign CLIs instead require
# explicit --max-travel-deg / --max-speed-dps and these conservative ceilings.
CAMPAIGN_MAX_COMMAND_ABS_DEG: Final[float] = 90.0
CAMPAIGN_MAX_SPEED_DPS: Final[float] = 10.0
CAMPAIGN_EXTENDED_MAX_SPEED_DPS: Final[float] = 20.0
CAMPAIGN_VERY_HIGH_MAX_SPEED_DPS: Final[float] = 50.0
CAMPAIGN_EXTREME_MAX_SPEED_DPS: Final[float] = 120.0
CAMPAIGN_LARGE_TRAVEL_DEG: Final[float] = 30.0
CAMPAIGN_MODERATE_SPEED_DPS: Final[float] = 2.0
CAMPAIGN_MIN_STOP_REMAINING_DEG: Final[float] = 5.0
OPERATOR_LIVE_CONFIRM: Final[str] = "CONFIRM"


def require_armed(armed: bool, *, action: str) -> None:
    """Reject enable/motion unless the caller explicitly armed the session."""

    if not armed:
        raise MotorNotArmedError(
            f"Refusing to {action}: session is not armed. Live motion requires "
            "--confirm-motion on acrobat-incremental-position-test, "
            "--confirm-characterization on acrobat-actuator-characterize, "
            "--confirm-drift on acrobat-post-stop-drift, or "
            "--confirm-live on pre-mount campaign CLIs."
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


def validate_first_incremental_move(
    *,
    angle_deg: float,
    speed_dps: float,
    safety: SafetyConfig,
    armed: bool,
) -> None:
    """Apply YAML caps plus the first-version CLI window (±0.25°, 2.0 deg/s)."""

    validate_incremental_move(
        angle_deg=angle_deg,
        speed_dps=speed_dps,
        safety=safety,
        armed=armed,
    )
    if abs(angle_deg) > FIRST_INCREMENTAL_ABS_DEG:
        raise SafetyError(
            f"Requested |angle| {abs(angle_deg):.4f} deg exceeds the first-version "
            f"CLI cap of {FIRST_INCREMENTAL_ABS_DEG} deg"
        )
    if not math.isclose(
        speed_dps, FIRST_INCREMENTAL_SPEED_DPS, rel_tol=0.0, abs_tol=1e-9
    ):
        raise SafetyError(
            f"Requested speed {speed_dps} deg/s is outside the first-version "
            f"CLI window of {FIRST_INCREMENTAL_SPEED_DPS:.1f}–"
            f"{FIRST_INCREMENTAL_SPEED_DPS:.1f} deg/s"
        )


def validate_characterization_step(
    *,
    angle_deg: float,
    speed_dps: float,
    safety: SafetyConfig,
    armed: bool,
) -> None:
    """YAML caps plus first-version characterization window.

    Allowed magnitudes are 0.10 deg and 0.25 deg only. Speed must be 2.0 deg/s.
    """

    validate_incremental_move(
        angle_deg=angle_deg,
        speed_dps=speed_dps,
        safety=safety,
        armed=armed,
    )
    if abs(angle_deg) > FIRST_INCREMENTAL_ABS_DEG:
        raise SafetyError(
            f"Requested |angle| {abs(angle_deg):.4f} deg exceeds the first-version "
            f"CLI cap of {FIRST_INCREMENTAL_ABS_DEG} deg"
        )
    if not any(
        math.isclose(abs(angle_deg), allowed, rel_tol=0.0, abs_tol=1e-9)
        for allowed in CHARACTERIZE_ALLOWED_ABS_DEG
    ):
        raise SafetyError(
            f"Requested |angle| {abs(angle_deg):.4f} deg is not a characterization "
            f"magnitude ({', '.join(str(v) for v in CHARACTERIZE_ALLOWED_ABS_DEG)} deg)"
        )
    if not math.isclose(
        speed_dps, FIRST_INCREMENTAL_SPEED_DPS, rel_tol=0.0, abs_tol=1e-9
    ):
        raise SafetyError(
            f"Requested speed {speed_dps} deg/s is outside the first-version "
            f"CLI window of {FIRST_INCREMENTAL_SPEED_DPS:.1f}–"
            f"{FIRST_INCREMENTAL_SPEED_DPS:.1f} deg/s"
        )


def validate_post_stop_drift_move(
    *,
    angle_deg: float,
    speed_dps: float,
    safety: SafetyConfig,
    armed: bool,
    extended_range: bool = False,
) -> None:
    """YAML caps plus post-stop-drift window.

    Baseline (default): magnitudes 0.10 / 0.25 deg only at 2.0 deg/s.
    Extended (``extended_range=True``): any |delta| <= 0.50 deg at 2.0 deg/s.
    Requests with |delta| > 0.25 deg require ``extended_range=True``.
    """

    validate_incremental_move(
        angle_deg=angle_deg,
        speed_dps=speed_dps,
        safety=safety,
        armed=armed,
    )
    if not math.isclose(
        speed_dps, FIRST_INCREMENTAL_SPEED_DPS, rel_tol=0.0, abs_tol=1e-9
    ):
        raise SafetyError(
            f"Requested speed {speed_dps} deg/s is outside the first-version "
            f"CLI window of {FIRST_INCREMENTAL_SPEED_DPS:.1f}–"
            f"{FIRST_INCREMENTAL_SPEED_DPS:.1f} deg/s"
        )
    abs_deg = abs(angle_deg)
    if extended_range:
        if abs_deg > POST_STOP_DRIFT_EXTENDED_MAX_ABS_DEG:
            raise SafetyError(
                f"Requested |angle| {abs_deg:.4f} deg exceeds the extended-range "
                f"post-stop-drift cap of {POST_STOP_DRIFT_EXTENDED_MAX_ABS_DEG} deg"
            )
        return
    if abs_deg > POST_STOP_DRIFT_BASELINE_MAX_ABS_DEG:
        raise SafetyError(
            f"Requested |angle| {abs_deg:.4f} deg exceeds the baseline "
            f"±{POST_STOP_DRIFT_BASELINE_MAX_ABS_DEG} deg window; pass "
            "--extended-range for |delta| up to "
            f"{POST_STOP_DRIFT_EXTENDED_MAX_ABS_DEG} deg"
        )
    if not any(
        math.isclose(abs_deg, allowed, rel_tol=0.0, abs_tol=1e-9)
        for allowed in POST_STOP_DRIFT_ALLOWED_ABS_DEG
    ):
        raise SafetyError(
            f"Requested |angle| {abs_deg:.4f} deg is not a baseline post-stop-drift "
            f"magnitude ({', '.join(str(v) for v in POST_STOP_DRIFT_ALLOWED_ABS_DEG)} deg)"
        )


def validate_characterization_sequence(
    deltas: Sequence[float],
    safety: SafetyConfig,
    *,
    armed: bool,
    speed_dps: float = FIRST_INCREMENTAL_SPEED_DPS,
) -> None:
    """Reject a planned 0xA8 list that exceeds the six-command cap or step limits."""

    if len(deltas) < 1:
        raise SafetyError("Characterization sequence is empty")
    if len(deltas) > FIRST_CHARACTERIZE_MAX_COMMANDS:
        raise SafetyError(
            f"Characterization sequence has {len(deltas)} powered 0xA8 commands; "
            f"first-version cap is {FIRST_CHARACTERIZE_MAX_COMMANDS}"
        )
    for angle_deg in deltas:
        validate_characterization_step(
            angle_deg=angle_deg,
            speed_dps=speed_dps,
            safety=safety,
            armed=armed,
        )


def operation_timeout_s(safety: SafetyConfig) -> float:
    """Wall-clock cap for the live 0xA8 sequence (never above 8 s)."""

    return min(float(safety.max_test_duration_s), FIRST_OPERATION_TIMEOUT_S)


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


def campaign_hard_speed_cap(
    *,
    allow_high_speed: bool,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> float:
    """Return the Python hard speed cap for the current allow-list flags."""

    if allow_extreme_speed:
        return CAMPAIGN_EXTREME_MAX_SPEED_DPS
    if allow_very_high_speed:
        return CAMPAIGN_VERY_HIGH_MAX_SPEED_DPS
    if allow_high_speed:
        return CAMPAIGN_EXTENDED_MAX_SPEED_DPS
    return CAMPAIGN_MAX_SPEED_DPS


def validate_campaign_command(
    *,
    angle_deg: float,
    speed_dps: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> None:
    """Reject one campaign 0xA8 that exceeds operator/YAML/hard campaign caps.

    Does not apply YAML ``max_incremental_angle_deg`` (that cap is for the
    original ±1 deg first-version CLIs). Does not send a frame.
    Default hard speed cap remains 10 deg/s. Speeds above that need
    ``--allow-high-speed`` (extended suite, cap 20 deg/s). Speeds above 20
    need ``--allow-very-high-speed`` (cap 50 deg/s). Speeds above 50 need
    ``--allow-extreme-speed`` (cap 120 deg/s).
    """

    abs_deg = abs(float(angle_deg))
    speed = float(speed_dps)
    if not math.isfinite(abs_deg) or abs_deg <= 0:
        raise SafetyError("Campaign command |angle| must be a finite positive number")
    if not math.isfinite(speed) or speed <= 0:
        raise SafetyError("Campaign command speed must be a finite positive number")
    if abs_deg > CAMPAIGN_MAX_COMMAND_ABS_DEG + 1e-9:
        raise SafetyError(
            f"Requested |angle| {abs_deg:.4f} deg exceeds the pre-mount "
            f"campaign cap of {CAMPAIGN_MAX_COMMAND_ABS_DEG} deg"
        )
    if abs_deg > CAMPAIGN_LARGE_TRAVEL_DEG + 1e-9 and not allow_large_travel:
        raise SafetyError(
            f"Requested |angle| {abs_deg:.4f} deg exceeds "
            f"{CAMPAIGN_LARGE_TRAVEL_DEG} deg; pass --allow-large-travel"
        )
    if speed < yaml_min_speed_dps - 1e-12:
        raise SafetyError(
            f"Requested speed {speed} deg/s is below "
            f"safety.min_speed_dps={yaml_min_speed_dps}"
        )
    if allow_very_high_speed and not allow_high_speed:
        raise SafetyError(
            "Speeds above 20 deg/s require --allow-high-speed and "
            "--allow-very-high-speed"
        )
    if allow_extreme_speed and not allow_very_high_speed:
        raise SafetyError(
            "Speeds above 50 deg/s require --allow-high-speed, "
            "--allow-very-high-speed, and --allow-extreme-speed"
        )
    if speed > CAMPAIGN_MAX_SPEED_DPS + 1e-9 and not allow_high_speed:
        raise SafetyError(
            f"Requested speed {speed} deg/s exceeds "
            f"{CAMPAIGN_MAX_SPEED_DPS} deg/s; pass --allow-high-speed"
        )
    if speed > CAMPAIGN_EXTENDED_MAX_SPEED_DPS + 1e-9 and not allow_very_high_speed:
        raise SafetyError(
            f"Requested speed {speed} deg/s exceeds "
            f"{CAMPAIGN_EXTENDED_MAX_SPEED_DPS} deg/s; pass --allow-very-high-speed"
        )
    if speed > CAMPAIGN_VERY_HIGH_MAX_SPEED_DPS + 1e-9 and not allow_extreme_speed:
        raise SafetyError(
            f"Requested speed {speed} deg/s exceeds "
            f"{CAMPAIGN_VERY_HIGH_MAX_SPEED_DPS} deg/s; pass --allow-extreme-speed"
        )
    hard_cap = campaign_hard_speed_cap(
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
    )
    ceiling = min(float(max_speed_dps), float(yaml_max_speed_dps), hard_cap)
    if speed > ceiling + 1e-12:
        raise SafetyError(
            f"Requested speed {speed} deg/s exceeds the campaign ceiling "
            f"{ceiling} deg/s (operator --max-speed-dps, YAML max, or "
            f"{hard_cap} deg/s hard cap)"
        )
    if speed > CAMPAIGN_MODERATE_SPEED_DPS + 1e-9 and not allow_moderate_speed:
        raise SafetyError(
            f"Requested speed {speed} deg/s exceeds "
            f"{CAMPAIGN_MODERATE_SPEED_DPS} deg/s; pass --allow-moderate-speed"
        )


def validate_campaign_plan(
    *,
    deltas: Sequence[float],
    max_travel_deg: float,
) -> None:
    """Reject a planned 0xA8 list whose cumulative |travel| exceeds the envelope."""

    if not deltas:
        raise SafetyError("Campaign plan is empty")
    if max_travel_deg <= 0:
        raise SafetyError("--max-travel-deg must be positive")
    total = sum(abs(float(d)) for d in deltas)
    if total > float(max_travel_deg) + 1e-9:
        raise SafetyError(
            f"Predicted cumulative |travel| {total:.4f} deg exceeds "
            f"--max-travel-deg {max_travel_deg:.4f} deg"
        )


def should_emit_campaign_stop(
    *,
    motion_started: bool,
    stop_issued: bool = False,
    cleanup_attempted: bool = False,
    abnormal_exit: bool = True,
) -> bool:
    """Whether to send the session-level final cleanup ``0x81``.

    After any successful ``0xA8`` this run, every abnormal exit must attempt
    exactly one best-effort stop. A normal per-trial ``0x81`` does **not**
    satisfy that requirement (``stop_issued`` is accepted for compatibility
    and ignored). ``0x81`` is a stop command, not active hold or braking.
    """

    del stop_issued
    if not abnormal_exit or cleanup_attempted:
        return False
    return bool(motion_started)
