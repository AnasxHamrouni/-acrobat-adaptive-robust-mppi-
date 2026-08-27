"""Build conservative trial plans for pre-mount campaign CLIs (no CAN)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from acrobat.campaign.envelope import TravelEnvelope, predicted_motion_duration_s
from acrobat.campaign.schema import (
    TEST_ENDURANCE_CYCLE,
    TEST_REVERSAL_CYCLE,
    TEST_SPEED_AGILITY,
    TEST_STEP_RESPONSE,
    TEST_STOP_RESPONSE,
    TEST_TRAVEL_ENVELOPE,
    TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL,
)
from acrobat.exceptions import SafetyError
from acrobat.safety import (
    CAMPAIGN_MAX_COMMAND_ABS_DEG,
    CAMPAIGN_MIN_STOP_REMAINING_DEG,
    validate_campaign_command,
    validate_campaign_plan,
)


@dataclass(frozen=True)
class TrialPlan:
    trial_id: int
    cycle_id: int | None
    requested_delta_deg: float
    command_speed_dps: float
    sample_hz: float
    settle_s: float
    post_stop_s: float
    issue_stop_after: bool
    stop_fraction: float | None = None
    pause_s: float = 0.0
    health_read: bool = False
    notes: str = ""


def _signed_alternating(amplitudes: Sequence[float], repetitions: int) -> list[float]:
    out: list[float] = []
    for amp in amplitudes:
        mag = abs(float(amp))
        for rep in range(repetitions):
            if rep % 2 == 0:
                out.extend([mag, -mag])
            else:
                out.extend([-mag, mag])
    return out


def plan_travel_envelope(
    *,
    amplitudes: Sequence[float],
    speed_dps: float,
    repetitions: int,
    settle_s: float,
    post_stop_s: float,
    sample_hz: float,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> list[TrialPlan]:
    deltas = _signed_alternating(amplitudes, repetitions)
    _validate_list(
        deltas,
        speed_dps=speed_dps,
        max_travel_deg=max_travel_deg,
        max_speed_dps=max_speed_dps,
        yaml_max_speed_dps=yaml_max_speed_dps,
        yaml_min_speed_dps=yaml_min_speed_dps,
        allow_large_travel=allow_large_travel,
        allow_moderate_speed=allow_moderate_speed,
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
        test_type=TEST_TRAVEL_ENVELOPE,
    )
    plans: list[TrialPlan] = []
    for i, delta in enumerate(deltas, start=1):
        plans.append(
            TrialPlan(
                trial_id=i,
                cycle_id=None,
                requested_delta_deg=delta,
                command_speed_dps=speed_dps,
                sample_hz=sample_hz,
                settle_s=settle_s,
                post_stop_s=post_stop_s,
                issue_stop_after=True,
            )
        )
    return plans


def plan_step_response(
    *,
    amplitudes: Sequence[float],
    speeds: Sequence[float],
    repetitions: int,
    settle_s: float,
    post_stop_s: float,
    sample_hz: float,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> list[TrialPlan]:
    deltas: list[tuple[float, float]] = []
    for speed in speeds:
        for amp in amplitudes:
            mag = abs(float(amp))
            for rep in range(repetitions):
                sign = 1.0 if (rep % 2 == 0) else -1.0
                deltas.append((sign * mag, float(speed)))
                deltas.append((-sign * mag, float(speed)))
    _validate_pairs(
        deltas,
        max_travel_deg=max_travel_deg,
        max_speed_dps=max_speed_dps,
        yaml_max_speed_dps=yaml_max_speed_dps,
        yaml_min_speed_dps=yaml_min_speed_dps,
        allow_large_travel=allow_large_travel,
        allow_moderate_speed=allow_moderate_speed,
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
        test_type=TEST_STEP_RESPONSE,
    )
    plans: list[TrialPlan] = []
    for i, (delta, speed) in enumerate(deltas, start=1):
        plans.append(
            TrialPlan(
                trial_id=i,
                cycle_id=None,
                requested_delta_deg=delta,
                command_speed_dps=speed,
                sample_hz=sample_hz,
                settle_s=settle_s,
                post_stop_s=post_stop_s,
                issue_stop_after=True,
            )
        )
    return plans


def plan_speed_agility(
    *,
    amplitudes: Sequence[float],
    speeds: Sequence[float],
    repetitions: int,
    settle_s: float,
    post_stop_s: float,
    sample_hz: float,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> list[TrialPlan]:
    return plan_step_response(
        amplitudes=amplitudes,
        speeds=speeds,
        repetitions=repetitions,
        settle_s=settle_s,
        post_stop_s=post_stop_s,
        sample_hz=sample_hz,
        max_travel_deg=max_travel_deg,
        max_speed_dps=max_speed_dps,
        yaml_max_speed_dps=yaml_max_speed_dps,
        yaml_min_speed_dps=yaml_min_speed_dps,
        allow_large_travel=allow_large_travel,
        allow_moderate_speed=allow_moderate_speed,
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
    )


def plan_reversal_cycles(
    *,
    amplitudes: Sequence[float],
    speed_dps: float,
    cycles: int,
    settle_between_s: float,
    sample_hz: float,
    final_post_stop_s: float,
    start_positive: bool,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> list[TrialPlan]:
    pairs: list[tuple[float, float]] = []
    for amp in amplitudes:
        mag = abs(float(amp))
        for cycle in range(cycles):
            first = mag if start_positive else -mag
            if cycle % 2 == 1:
                first = -first
            pairs.append((first, speed_dps))
            pairs.append((-first, speed_dps))
    _validate_pairs(
        pairs,
        max_travel_deg=max_travel_deg,
        max_speed_dps=max_speed_dps,
        yaml_max_speed_dps=yaml_max_speed_dps,
        yaml_min_speed_dps=yaml_min_speed_dps,
        allow_large_travel=allow_large_travel,
        allow_moderate_speed=allow_moderate_speed,
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
        test_type=TEST_REVERSAL_CYCLE,
    )
    plans: list[TrialPlan] = []
    trial = 0
    cycle_id = 0
    n = len(pairs)
    for i, (delta, speed) in enumerate(pairs):
        trial += 1
        if i % 2 == 0:
            cycle_id += 1
        last = i == n - 1
        plans.append(
            TrialPlan(
                trial_id=trial,
                cycle_id=cycle_id,
                requested_delta_deg=delta,
                command_speed_dps=speed,
                sample_hz=sample_hz,
                settle_s=settle_between_s,
                post_stop_s=final_post_stop_s if last else 0.0,
                issue_stop_after=last,
                notes="reversal_leg",
            )
        )
    return plans


def plan_stop_response(
    *,
    amplitudes: Sequence[float],
    speeds: Sequence[float],
    stop_fractions: Sequence[float],
    repetitions: int,
    sample_hz: float,
    post_stop_s: float,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> list[TrialPlan]:
    pairs: list[tuple[float, float, float]] = []
    for speed in speeds:
        for amp in amplitudes:
            mag = abs(float(amp))
            for frac in stop_fractions:
                remaining = (1.0 - float(frac)) * mag
                if remaining < CAMPAIGN_MIN_STOP_REMAINING_DEG - 1e-9:
                    raise SafetyError(
                        f"Stop fraction {frac:g} of {mag:g} deg leaves only "
                        f"{remaining:.3f} deg unused; need at least "
                        f"{CAMPAIGN_MIN_STOP_REMAINING_DEG} deg remaining-travel margin"
                    )
                for rep in range(repetitions):
                    sign = 1.0 if (rep % 2 == 0) else -1.0
                    pairs.append((sign * mag, float(speed), float(frac)))
    deltas = [(d, s) for d, s, _ in pairs]
    _validate_pairs(
        deltas,
        max_travel_deg=max_travel_deg,
        max_speed_dps=max_speed_dps,
        yaml_max_speed_dps=yaml_max_speed_dps,
        yaml_min_speed_dps=yaml_min_speed_dps,
        allow_large_travel=allow_large_travel,
        allow_moderate_speed=allow_moderate_speed,
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
        test_type=TEST_STOP_RESPONSE,
    )
    plans: list[TrialPlan] = []
    for i, (delta, speed, frac) in enumerate(pairs, start=1):
        plans.append(
            TrialPlan(
                trial_id=i,
                cycle_id=None,
                requested_delta_deg=delta,
                command_speed_dps=speed,
                sample_hz=sample_hz,
                settle_s=0.0,
                post_stop_s=post_stop_s,
                issue_stop_after=True,
                stop_fraction=frac,
                notes=f"stop_fraction={frac:g}",
            )
        )
    return plans


def plan_endurance(
    *,
    amplitude_deg: float,
    speed_dps: float,
    cycles: int,
    sample_hz: float,
    health_every: int,
    pause_every: int,
    pause_s: float,
    final_post_stop_s: float,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> list[TrialPlan]:
    mag = abs(float(amplitude_deg))
    pairs: list[tuple[float, float]] = []
    for cycle in range(cycles):
        sign = 1.0 if (cycle % 2 == 0) else -1.0
        pairs.append((sign * mag, speed_dps))
        pairs.append((-sign * mag, speed_dps))
    _validate_pairs(
        pairs,
        max_travel_deg=max_travel_deg,
        max_speed_dps=max_speed_dps,
        yaml_max_speed_dps=yaml_max_speed_dps,
        yaml_min_speed_dps=yaml_min_speed_dps,
        allow_large_travel=allow_large_travel,
        allow_moderate_speed=allow_moderate_speed,
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
        test_type=TEST_ENDURANCE_CYCLE,
    )
    plans: list[TrialPlan] = []
    trial = 0
    cycle_id = 0
    n = len(pairs)
    for i, (delta, speed) in enumerate(pairs):
        trial += 1
        if i % 2 == 0:
            cycle_id += 1
        last = i == n - 1
        plans.append(
            TrialPlan(
                trial_id=trial,
                cycle_id=cycle_id,
                requested_delta_deg=delta,
                command_speed_dps=speed,
                sample_hz=sample_hz,
                settle_s=0.25,
                post_stop_s=final_post_stop_s if last else 0.0,
                issue_stop_after=last,
                pause_s=pause_s if (pause_every > 0 and cycle_id % pause_every == 0 and i % 2 == 1) else 0.0,
                health_read=health_every > 0 and cycle_id % health_every == 0 and i % 2 == 0,
            )
        )
    return plans


def plan_multi_revolution_reversal(
    *,
    revolutions: int,
    speed_dps: float,
    cycles: int,
    sample_hz: float,
    post_stop_s: float,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> list[TrialPlan]:
    """Stack 90 deg 0xA8 chunks into N revolutions, coast-stop, then reverse.

    ``0x81`` after each direction is stop/coast, not braking.
    """

    chunk = CAMPAIGN_MAX_COMMAND_ABS_DEG
    revs = int(revolutions)
    n_cycles = int(cycles)
    speed = float(speed_dps)
    if revs <= 0 or n_cycles <= 0:
        raise SafetyError("revolutions and cycles must be positive integers")
    chunks_per_direction = revs * int(round(360.0 / chunk))
    if abs(chunks_per_direction * chunk - revs * 360.0) > 1e-6:
        raise SafetyError("revolutions must be an integer number of 90 deg chunks")
    legs: list[tuple[float, float, bool, float, int]] = []
    cycle_id = 0
    for _ in range(n_cycles):
        for sign in (1.0, -1.0):
            cycle_id += 1
            for i in range(chunks_per_direction):
                last = i == chunks_per_direction - 1
                legs.append(
                    (
                        sign * chunk,
                        speed,
                        last,
                        float(post_stop_s) if last else 0.0,
                        cycle_id,
                    )
                )
    _validate_pairs(
        [(delta, spd) for delta, spd, _, _, _ in legs],
        max_travel_deg=max_travel_deg,
        max_speed_dps=max_speed_dps,
        yaml_max_speed_dps=yaml_max_speed_dps,
        yaml_min_speed_dps=yaml_min_speed_dps,
        allow_large_travel=allow_large_travel,
        allow_moderate_speed=allow_moderate_speed,
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
        test_type=TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL,
    )
    plans: list[TrialPlan] = []
    for i, (delta, spd, stop_after, post, cid) in enumerate(legs, start=1):
        plans.append(
            TrialPlan(
                trial_id=i,
                cycle_id=cid,
                requested_delta_deg=delta,
                command_speed_dps=spd,
                sample_hz=sample_hz,
                settle_s=0.0,
                post_stop_s=post,
                issue_stop_after=stop_after,
                notes="multi_revolution_leg",
            )
        )
    return plans


def _validate_list(
    deltas: Sequence[float],
    *,
    speed_dps: float,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
    test_type: str,
) -> None:
    _validate_pairs(
        [(float(d), speed_dps) for d in deltas],
        max_travel_deg=max_travel_deg,
        max_speed_dps=max_speed_dps,
        yaml_max_speed_dps=yaml_max_speed_dps,
        yaml_min_speed_dps=yaml_min_speed_dps,
        allow_large_travel=allow_large_travel,
        allow_moderate_speed=allow_moderate_speed,
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
        test_type=test_type,
    )


def _validate_pairs(
    pairs: Sequence[tuple[float, float]],
    *,
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_min_speed_dps: float,
    allow_large_travel: bool,
    allow_moderate_speed: bool,
    allow_high_speed: bool = False,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
    test_type: str,
) -> None:
    if not pairs:
        raise SafetyError(f"{test_type} plan is empty")
    envelope = TravelEnvelope(max_travel_deg=max_travel_deg)
    for delta, speed in pairs:
        validate_campaign_command(
            angle_deg=delta,
            speed_dps=speed,
            max_speed_dps=max_speed_dps,
            yaml_max_speed_dps=yaml_max_speed_dps,
            yaml_min_speed_dps=yaml_min_speed_dps,
            allow_large_travel=allow_large_travel,
            allow_moderate_speed=allow_moderate_speed,
            allow_high_speed=allow_high_speed,
            allow_very_high_speed=allow_very_high_speed,
            allow_extreme_speed=allow_extreme_speed,
        )
        envelope.consume(delta)
        _ = predicted_motion_duration_s(delta, speed)
    validate_campaign_plan(
        deltas=[d for d, _ in pairs],
        max_travel_deg=max_travel_deg,
    )
