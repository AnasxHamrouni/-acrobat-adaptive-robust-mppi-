"""Plan builders and validation for the extended pre-mount motor suite."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, Sequence

from acrobat.campaign.envelope import TravelEnvelope
from acrobat.campaign.plans import (
    TrialPlan,
    plan_endurance,
    plan_multi_revolution_reversal,
    plan_reversal_cycles,
    plan_step_response,
    plan_stop_response,
)
from acrobat.campaign.schema import (
    TEST_EXTENDED_ENDURANCE,
    TEST_EXTENDED_LARGE_STEP,
    TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL,
    TEST_EXTENDED_REVERSAL,
    TEST_EXTENDED_STOP_RESPONSE,
    TEST_EXTENDED_TRAVEL_SPEED_SWEEP,
)
from acrobat.exceptions import SafetyError
from acrobat.safety import campaign_hard_speed_cap

MODES = (
    "travel_speed_sweep",
    "large_step_response",
    "reversal_cycles",
    "stop_response",
    "moderate_endurance",
    "multi_revolution_reversal",
)

MODE_TEST_TYPE = {
    "travel_speed_sweep": TEST_EXTENDED_TRAVEL_SPEED_SWEEP,
    "large_step_response": TEST_EXTENDED_LARGE_STEP,
    "reversal_cycles": TEST_EXTENDED_REVERSAL,
    "stop_response": TEST_EXTENDED_STOP_RESPONSE,
    "moderate_endurance": TEST_EXTENDED_ENDURANCE,
    "multi_revolution_reversal": TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL,
}

DEFAULT_TRAVELS_DEG = (30.0, 60.0, 90.0)
DEFAULT_SWEEP_SPEEDS_DPS = (2.0, 5.0, 10.0, 20.0)
DEFAULT_STEPS_DEG = (5.0, 15.0, 30.0, 60.0, 90.0)
DEFAULT_STEP_SPEEDS_DPS = (5.0, 10.0, 20.0)
DEFAULT_REVERSAL_AMPS_DEG = (30.0, 60.0)
DEFAULT_REVERSAL_SPEEDS_DPS = (5.0, 10.0, 20.0)
DEFAULT_STOP_TRAVELS_DEG = (30.0, 60.0)
DEFAULT_STOP_SPEEDS_DPS = (5.0, 10.0, 20.0)
DEFAULT_STOP_FRACTIONS = (0.50,)
DEFAULT_ENDURANCE_AMPLITUDE_DEG = 30.0
DEFAULT_ENDURANCE_SPEED_DPS = 10.0
DEFAULT_ENDURANCE_CYCLES = 20
DEFAULT_REVERSAL_CYCLES = 10
DEFAULT_MULTI_REV_REVOLUTIONS = 8
DEFAULT_MULTI_REV_CYCLES = 1
MAX_MULTI_REV_REVOLUTIONS = 20
MULTI_REV_CONFIRM_THRESHOLD = 8
DEFAULT_SWEEP_REPETITIONS = 1
DEFAULT_STEP_REPETITIONS = 1
DEFAULT_SAMPLE_HZ = 20.0
DEFAULT_SETTLE_S = 2.0
DEFAULT_POST_STOP_S = 10.0
DEFAULT_INTER_TRIAL_S = 0.0
EXTENDED_ENDURANCE_CYCLE_THRESHOLD = 20


def require_positive_finite(name: str, value: float) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise SafetyError(f"{name} must be a finite positive number")
    return number


def require_positive_int(name: str, value: int) -> int:
    number = int(value)
    if number <= 0:
        raise SafetyError(f"{name} must be a positive integer")
    return number


def require_nonnegative_finite(name: str, value: float) -> float:
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise SafetyError(f"{name} must be a finite non-negative number")
    return number


def require_positive_finite_list(name: str, values: Sequence[float]) -> list[float]:
    if not values:
        raise SafetyError(f"{name} must not be empty")
    return [require_positive_finite(name, v) for v in values]


def _limits(**kwargs: Any) -> dict[str, Any]:
    return {
        "max_travel_deg": kwargs["max_travel_deg"],
        "max_speed_dps": kwargs["max_speed_dps"],
        "yaml_max_speed_dps": kwargs["yaml_max_speed_dps"],
        "yaml_min_speed_dps": kwargs["yaml_min_speed_dps"],
        "allow_large_travel": kwargs["allow_large_travel"],
        "allow_moderate_speed": kwargs["allow_moderate_speed"],
        "allow_high_speed": kwargs["allow_high_speed"],
        "allow_very_high_speed": bool(kwargs.get("allow_very_high_speed", False)),
        "allow_extreme_speed": bool(kwargs.get("allow_extreme_speed", False)),
    }


def _apply_inter_trial(plans: list[TrialPlan], inter_trial_s: float) -> list[TrialPlan]:
    pause = require_nonnegative_finite("--inter-trial-s", inter_trial_s)
    if pause <= 0 or len(plans) < 2:
        return plans
    out: list[TrialPlan] = []
    last = len(plans) - 1
    for i, plan in enumerate(plans):
        out.append(replace(plan, pause_s=pause if i != last else 0.0))
    return out


def _reindex(plans: list[TrialPlan], *, start: int = 1) -> list[TrialPlan]:
    return [replace(plan, trial_id=start + i) for i, plan in enumerate(plans)]


def plan_travel_speed_sweep(
    *,
    travels_deg: Sequence[float],
    speeds_dps: Sequence[float],
    repetitions: int,
    settle_s: float,
    post_stop_s: float,
    sample_hz: float,
    inter_trial_s: float,
    **limits: Any,
) -> list[TrialPlan]:
    plans = plan_step_response(
        amplitudes=require_positive_finite_list("--travels-deg", travels_deg),
        speeds=require_positive_finite_list("--speeds-dps", speeds_dps),
        repetitions=require_positive_int("--repetitions", repetitions),
        settle_s=require_nonnegative_finite("--settle-s", settle_s),
        post_stop_s=require_nonnegative_finite("--post-stop-s", post_stop_s),
        sample_hz=require_positive_finite("--sample-hz", sample_hz),
        **_limits(**limits),
    )
    return _apply_inter_trial(plans, inter_trial_s)


def plan_large_step_response(
    *,
    steps_deg: Sequence[float],
    speeds_dps: Sequence[float],
    repetitions: int,
    settle_s: float,
    post_stop_s: float,
    sample_hz: float,
    inter_trial_s: float,
    **limits: Any,
) -> list[TrialPlan]:
    plans = plan_step_response(
        amplitudes=require_positive_finite_list("--steps-deg", steps_deg),
        speeds=require_positive_finite_list("--speeds-dps", speeds_dps),
        repetitions=require_positive_int("--repetitions", repetitions),
        settle_s=require_nonnegative_finite("--settle-s", settle_s),
        post_stop_s=require_nonnegative_finite("--post-stop-s", post_stop_s),
        sample_hz=require_positive_finite("--sample-hz", sample_hz),
        **_limits(**limits),
    )
    return _apply_inter_trial(plans, inter_trial_s)


def plan_extended_reversal_cycles(
    *,
    amplitudes_deg: Sequence[float],
    speeds_dps: Sequence[float],
    cycles: int,
    settle_s: float,
    post_stop_s: float,
    sample_hz: float,
    inter_trial_s: float,
    **limits: Any,
) -> list[TrialPlan]:
    chunks: list[TrialPlan] = []
    n_cycles = require_positive_int("--cycles", cycles)
    for speed in require_positive_finite_list("--speeds-dps", speeds_dps):
        chunk = plan_reversal_cycles(
            amplitudes=require_positive_finite_list("--travels-deg", amplitudes_deg),
            speed_dps=speed,
            cycles=n_cycles,
            settle_between_s=require_nonnegative_finite("--settle-s", settle_s),
            sample_hz=require_positive_finite("--sample-hz", sample_hz),
            final_post_stop_s=require_nonnegative_finite("--post-stop-s", post_stop_s),
            start_positive=True,
            **_limits(**limits),
        )
        chunks.extend(chunk)
    return _apply_inter_trial(_reindex(chunks), inter_trial_s)


def plan_extended_stop_response(
    *,
    travels_deg: Sequence[float],
    speeds_dps: Sequence[float],
    stop_fractions: Sequence[float],
    repetitions: int,
    post_stop_s: float,
    sample_hz: float,
    inter_trial_s: float,
    **limits: Any,
) -> list[TrialPlan]:
    fracs = require_positive_finite_list("--stop-fractions", stop_fractions)
    for frac in fracs:
        if frac >= 1.0:
            raise SafetyError("--stop-fractions must be in (0, 1)")
    plans = plan_stop_response(
        amplitudes=require_positive_finite_list("--travels-deg", travels_deg),
        speeds=require_positive_finite_list("--speeds-dps", speeds_dps),
        stop_fractions=fracs,
        repetitions=require_positive_int("--repetitions", repetitions),
        sample_hz=require_positive_finite("--sample-hz", sample_hz),
        post_stop_s=require_nonnegative_finite("--post-stop-s", post_stop_s),
        **_limits(**limits),
    )
    return _apply_inter_trial(plans, inter_trial_s)


def plan_moderate_endurance(
    *,
    amplitude_deg: float,
    speed_dps: float,
    cycles: int,
    sample_hz: float,
    post_stop_s: float,
    inter_trial_s: float,
    **limits: Any,
) -> list[TrialPlan]:
    plans = plan_endurance(
        amplitude_deg=require_positive_finite("--travels-deg", amplitude_deg),
        speed_dps=require_positive_finite("--speeds-dps", speed_dps),
        cycles=require_positive_int("--cycles", cycles),
        sample_hz=require_positive_finite("--sample-hz", sample_hz),
        health_every=0,
        pause_every=0,
        pause_s=0.0,
        final_post_stop_s=require_nonnegative_finite("--post-stop-s", post_stop_s),
        **_limits(**limits),
    )
    return _apply_inter_trial(plans, inter_trial_s)


def plan_extended_multi_revolution_reversal(
    *,
    revolutions: int,
    speed_dps: float,
    cycles: int,
    sample_hz: float,
    post_stop_s: float,
    inter_trial_s: float,
    **limits: Any,
) -> list[TrialPlan]:
    plans = plan_multi_revolution_reversal(
        revolutions=require_positive_int("--revolutions", revolutions),
        speed_dps=require_positive_finite("--speeds-dps", speed_dps),
        cycles=require_positive_int("--cycles", cycles),
        sample_hz=require_positive_finite("--sample-hz", sample_hz),
        post_stop_s=require_nonnegative_finite("--post-stop-s", post_stop_s),
        **_limits(**limits),
    )
    return _apply_inter_trial(plans, inter_trial_s)


def predicted_travel_deg(plans: Sequence[TrialPlan]) -> float:
    env = TravelEnvelope(max_travel_deg=1e12)
    for plan in plans:
        env.consume(plan.requested_delta_deg)
    return env.predicted_travel_deg


def both_directions(plans: Sequence[TrialPlan]) -> bool:
    signs = {1 if p.requested_delta_deg > 0 else -1 for p in plans}
    return signs == {1, -1}


ALLOWED_TX = ("0x92", "0xA8", "0x81")
UNSUPPORTED_CLAIMS = (
    "output-shaft/joint angle",
    "torque",
    "power",
    "efficiency",
    "thermal limits",
    "braking performance",
    "active hold",
)


def dry_run_speed_ceiling(
    *,
    max_speed_dps: float | None,
    allow_high_speed: bool,
    allow_very_high_speed: bool = False,
    allow_extreme_speed: bool = False,
) -> float:
    """Dry-run default ceiling: 120/50/20/10 deg/s from the speed allow flags."""

    if max_speed_dps is not None:
        return require_positive_finite("--max-speed-dps", max_speed_dps)
    return campaign_hard_speed_cap(
        allow_high_speed=allow_high_speed,
        allow_very_high_speed=allow_very_high_speed,
        allow_extreme_speed=allow_extreme_speed,
    )


def dry_run_travel_ceiling(max_travel_deg: float | None) -> float:
    if max_travel_deg is None:
        return 1e9
    return require_positive_finite("--max-travel-deg", max_travel_deg)


def max_command_limits(plans: Sequence[TrialPlan]) -> tuple[float, float]:
    if not plans:
        raise SafetyError("campaign plan is empty")
    return (
        max(abs(p.requested_delta_deg) for p in plans),
        max(p.command_speed_dps for p in plans),
    )


def plan_rows(plans: Sequence[TrialPlan]) -> list[dict[str, Any]]:
    return [
        {
            "trial_id": p.trial_id,
            "cycle_id": p.cycle_id,
            "requested_delta_deg": p.requested_delta_deg,
            "command_speed_dps": p.command_speed_dps,
            "sample_hz": p.sample_hz,
            "settle_s": p.settle_s,
            "post_stop_s": p.post_stop_s,
            "issue_stop_after": p.issue_stop_after,
            "stop_fraction": p.stop_fraction,
            "pause_s": p.pause_s,
            "notes": p.notes,
        }
        for p in plans
    ]


def print_operator_plan(
    *,
    mode: str,
    test_type: str,
    plans: Sequence[TrialPlan],
    max_travel_deg: float,
    max_speed_dps: float,
    yaml_max_speed_dps: float,
    yaml_channel: str,
    yaml_bitrate: int,
    yaml_timeout_s: float,
    yaml_receive_own_messages: bool,
    dry_run: bool,
) -> None:
    predicted = predicted_travel_deg(plans)
    max_abs, max_spd = max_command_limits(plans)
    print("INTERNAL MOTOR ANGLE ONLY — decoded from 0x92. Not output-shaft/joint angle.")
    print("0x81 is a stop command, not active hold or braking.")
    print(f"  mode: {mode}  test_type: {test_type}")
    print(f"  dry-run: {dry_run}")
    print(
        f"  SocketCAN from YAML: channel={yaml_channel} bitrate={yaml_bitrate} "
        f"timeout_s={yaml_timeout_s} receive_own_messages={yaml_receive_own_messages}"
    )
    print(
        f"  command limits: |0xA8| max {max_abs:.4g} deg, speed max {max_spd:.4g} deg/s; "
        f"operator ceiling {max_travel_deg:.4g} deg / {max_speed_dps:.4g} deg/s; "
        f"YAML max_speed_dps={yaml_max_speed_dps:.4g}"
    )
    print(f"  predicted cumulative |travel|: {predicted:.4g} deg  planned trials: {len(plans)}")
    print(f"  allowed live TX: {', '.join(ALLOWED_TX)} (never torque/current/velocity-mode/absolute-position/enable-only/PID/ROM)")
    print("  E-stop / Ctrl+C: after any issued 0xA8, abort sends exactly one best-effort 0x81 cleanup stop.")
    print("  Plan:")
    for row in plan_rows(plans):
        frac = "" if row["stop_fraction"] is None else f"  stop_frac={row['stop_fraction']}"
        print(
            f"    trial {row['trial_id']}: {row['requested_delta_deg']:+.4g} deg @ "
            f"{row['command_speed_dps']:.4g} deg/s{frac}"
        )


def build_mode_plans(
    mode: str,
    *,
    travels_deg: Sequence[float] | None = None,
    speeds_dps: Sequence[float] | None = None,
    steps_deg: Sequence[float] | None = None,
    cycles: int | None = None,
    revolutions: int | None = None,
    repetitions: int | None = None,
    sample_hz: float | None = None,
    settle_s: float | None = None,
    post_stop_s: float | None = None,
    inter_trial_s: float | None = None,
    stop_fractions: Sequence[float] | None = None,
    **limits: Any,
) -> list[TrialPlan]:
    if mode not in MODE_TEST_TYPE:
        raise SafetyError(f"unknown mode {mode!r}; expected one of {', '.join(MODES)}")
    hz = DEFAULT_SAMPLE_HZ if sample_hz is None else sample_hz
    settle = DEFAULT_SETTLE_S if settle_s is None else settle_s
    post = DEFAULT_POST_STOP_S if post_stop_s is None else post_stop_s
    pause = DEFAULT_INTER_TRIAL_S if inter_trial_s is None else inter_trial_s
    reps = DEFAULT_SWEEP_REPETITIONS if repetitions is None else repetitions
    if mode == "travel_speed_sweep":
        return plan_travel_speed_sweep(
            travels_deg=travels_deg or DEFAULT_TRAVELS_DEG,
            speeds_dps=speeds_dps or DEFAULT_SWEEP_SPEEDS_DPS,
            repetitions=reps,
            settle_s=settle,
            post_stop_s=post,
            sample_hz=hz,
            inter_trial_s=pause,
            **limits,
        )
    if mode == "large_step_response":
        return plan_large_step_response(
            steps_deg=steps_deg or travels_deg or DEFAULT_STEPS_DEG,
            speeds_dps=speeds_dps or DEFAULT_STEP_SPEEDS_DPS,
            repetitions=DEFAULT_STEP_REPETITIONS if repetitions is None else repetitions,
            settle_s=settle,
            post_stop_s=post,
            sample_hz=hz,
            inter_trial_s=pause,
            **limits,
        )
    if mode == "reversal_cycles":
        return plan_extended_reversal_cycles(
            amplitudes_deg=travels_deg or DEFAULT_REVERSAL_AMPS_DEG,
            speeds_dps=speeds_dps or DEFAULT_REVERSAL_SPEEDS_DPS,
            cycles=DEFAULT_REVERSAL_CYCLES if cycles is None else cycles,
            settle_s=settle,
            post_stop_s=post,
            sample_hz=hz,
            inter_trial_s=pause,
            **limits,
        )
    if mode == "stop_response":
        stop_reps = 2 if repetitions is None else repetitions
        return plan_extended_stop_response(
            travels_deg=travels_deg or DEFAULT_STOP_TRAVELS_DEG,
            speeds_dps=speeds_dps or DEFAULT_STOP_SPEEDS_DPS,
            stop_fractions=stop_fractions or DEFAULT_STOP_FRACTIONS,
            repetitions=stop_reps,
            post_stop_s=post,
            sample_hz=hz,
            inter_trial_s=pause,
            **limits,
        )
    if mode == "moderate_endurance":
        amps = list(travels_deg) if travels_deg is not None else [DEFAULT_ENDURANCE_AMPLITUDE_DEG]
        speeds = list(speeds_dps) if speeds_dps is not None else [DEFAULT_ENDURANCE_SPEED_DPS]
        if len(amps) != 1:
            raise SafetyError("moderate_endurance accepts a single --travels-deg amplitude")
        if len(speeds) != 1:
            raise SafetyError("moderate_endurance accepts a single --speeds-dps value")
        return plan_moderate_endurance(
            amplitude_deg=amps[0],
            speed_dps=speeds[0],
            cycles=DEFAULT_ENDURANCE_CYCLES if cycles is None else cycles,
            sample_hz=hz,
            post_stop_s=post,
            inter_trial_s=pause,
            **limits,
        )
    if mode == "multi_revolution_reversal":
        speeds = list(speeds_dps) if speeds_dps is not None else None
        if speeds is None or len(speeds) != 1:
            raise SafetyError(
                "multi_revolution_reversal requires a single --speeds-dps value"
            )
        n_revs = (
            DEFAULT_MULTI_REV_REVOLUTIONS if revolutions is None else revolutions
        )
        n_revs = require_positive_int("--revolutions", n_revs)
        if n_revs > MAX_MULTI_REV_REVOLUTIONS:
            raise SafetyError(
                f"--revolutions {n_revs} exceeds the cap of {MAX_MULTI_REV_REVOLUTIONS}"
            )
        return plan_extended_multi_revolution_reversal(
            revolutions=n_revs,
            speed_dps=speeds[0],
            cycles=DEFAULT_MULTI_REV_CYCLES if cycles is None else cycles,
            sample_hz=hz,
            post_stop_s=post,
            inter_trial_s=pause,
            **limits,
        )
    raise SafetyError(f"unhandled mode {mode!r}")
