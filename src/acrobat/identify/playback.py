"""Command schedules for the dual-Orbis logger.

Position playback sends ``0xA8``. Current playback sends ``0xA1`` only after a
torque-probe summary on this arm reports ``iq_feedback_present``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from acrobat.exceptions import SafetyError
from acrobat.identify.excitation import (
    CurrentReference,
    PositionReference,
    validate_position_reference,
)
from acrobat.protocol import TORQUE_PROBE_MAX_ABS_IQ
from acrobat.safety import validate_first_incremental_move

IQ_FEEDBACK_VERDICT = "iq_feedback_present"


@dataclass(frozen=True)
class CommandEvent:
    t_s: float
    kind: str
    delta_deg: float = 0.0
    speed_dps: float = 0.0
    iq: int = 0


def read_probe_verdict(path: Path) -> str:
    """Return ``support.verdict`` from an acrobat-torque-probe summary JSON."""

    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SafetyError(f"Cannot read torque-probe summary {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SafetyError(f"{path} is not a JSON object")
    support = data.get("support")
    if isinstance(support, dict) and support.get("verdict") is not None:
        return str(support["verdict"])
    if data.get("verdict") is not None:
        return str(data["verdict"])
    return ""


def require_iq_feedback(path: Path) -> str:
    """Refuse ``0xA1`` playback unless this arm's probe saw current feedback."""

    verdict = read_probe_verdict(path)
    if verdict != IQ_FEEDBACK_VERDICT:
        shown = verdict or "missing"
        raise SafetyError(
            "Refusing 0xA1 playback: torque-probe verdict is "
            f"{shown!r}. Need support.verdict == {IQ_FEEDBACK_VERDICT!r} "
            "from acrobat-torque-probe on this mounted arm. "
            "No current command will be sent."
        )
    return verdict


def schedule_one_shot(
    *,
    delta_deg: float,
    speed_dps: float,
    safety,
    start_s: float = 0.5,
) -> list[CommandEvent]:
    """One first-version ``0xA8`` (±0.25° at 2 deg/s), then ``0x81``."""

    validate_first_incremental_move(
        angle_deg=delta_deg,
        speed_dps=speed_dps,
        safety=safety,
        armed=True,
    )
    move_s = abs(float(delta_deg)) / float(speed_dps)
    return [
        CommandEvent(start_s, "a8", delta_deg=float(delta_deg), speed_dps=float(speed_dps)),
        CommandEvent(start_s + move_s + 0.25, "stop"),
    ]


def schedule_position(
    ref: PositionReference,
    *,
    travel_cap_deg: float,
    min_speed_dps: float,
    max_speed_dps: float,
    max_step_deg: float,
) -> list[CommandEvent]:
    """One ``0xA8`` per nonzero increment, then ``0x81`` after the last move."""

    validate_position_reference(
        ref,
        travel_cap_deg=travel_cap_deg,
        min_speed_dps=min_speed_dps,
        max_speed_dps=max_speed_dps,
        max_step_deg=max_step_deg,
    )
    events: list[CommandEvent] = []
    last_move_s = 0.0
    for t, delta, speed in zip(ref.t_s, ref.cmd_delta_deg, ref.cmd_speed_dps, strict=True):
        if abs(float(delta)) < 0.005:
            continue
        events.append(
            CommandEvent(float(t), "a8", delta_deg=float(delta), speed_dps=float(speed))
        )
        last_move_s = abs(float(delta)) / float(speed)
    if not events:
        raise SafetyError("position reference has no increment large enough to send")
    events.append(CommandEvent(events[-1].t_s + last_move_s + 0.25, "stop"))
    return events


def schedule_current(ref: CurrentReference) -> list[CommandEvent]:
    """Nonzero ``iqControl`` samples, then ``0x81``. Zeros are not transmitted."""

    events: list[CommandEvent] = []
    for t, iq in zip(ref.t_s, ref.iq_cmd, strict=True):
        count = int(iq)
        if count == 0:
            continue
        if abs(count) > TORQUE_PROBE_MAX_ABS_IQ:
            raise SafetyError(
                f"|iqControl| {abs(count)} exceeds probe cap {TORQUE_PROBE_MAX_ABS_IQ}"
            )
        events.append(CommandEvent(float(t), "a1", iq=count))
    if not events:
        raise SafetyError("current reference never leaves iqControl = 0")
    dt = 0.05
    if ref.t_s.shape[0] >= 2:
        dt = float(ref.t_s[-1] - ref.t_s[-2])
    events.append(CommandEvent(events[-1].t_s + max(dt, 0.05), "stop"))
    return events


def horizon_s(events: list[CommandEvent], *, margin_s: float = 1.0) -> float:
    if not events:
        return 5.0
    return float(events[-1].t_s) + margin_s
