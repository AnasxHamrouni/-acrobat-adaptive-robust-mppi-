"""Internal-motor-angle metrics from timestamped 0x92 samples (offline-safe)."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from acrobat.campaign.schema import EVENT_COMMAND, EVENT_SAMPLE, EVENT_STOP, PHASE_MOTION

UNRESOLVED = None
MOTION_DETECT_DEG = 0.02
SETTLE_BAND_DEG = 0.05
SETTLE_BAND_FRAC = 0.02
VELOCITY_WINDOW = 5
ACCEL_MIN_POINTS = 4
RELAXATION_OFFSETS_S: tuple[float, ...] = (0.25, 0.5, 1.0, 2.0, 5.0, 10.0)
NEAR_ZERO_VELOCITY_DPS = 0.1

VELOCITY_QUALITY_OK = "ok"
VELOCITY_QUALITY_UNAVAILABLE = "unavailable_no_active_motion_interval"
VELOCITY_QUALITY_INSUFFICIENT = "insufficient_active_motion_samples"
VELOCITY_QUALITY_NEAR_ZERO = "active_motion_near_zero_or_no_motion"
VELOCITY_QUALITY_MISSING_TIMESTAMPS = "unavailable_missing_timestamps"

TIMING_QUALITY_OK = "ok"
TIMING_QUALITY_MISSING_TIMESTAMPS = "unavailable_missing_timestamps"
TIMING_QUALITY_UNAVAILABLE = "unavailable_no_command_timestamp"

VELOCITY_ESTIMATION_METHOD = (
    "windowed ordinary-least-squares / local-regression slope of timestamped "
    "0x92 internal motor-angle samples; clockwise positive; aggregated over "
    "the documented active-motion phase only (pre-command, settle, post-stop, "
    "and near-zero/no-motion windows excluded)"
)


def _f(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def first_detectable_motion_delay_s(
    times_s: Sequence[float],
    angles_deg: Sequence[float],
    *,
    t_command_s: float,
    start_angle_deg: float,
    threshold_deg: float = MOTION_DETECT_DEG,
) -> float | None:
    """Return t_detect - t_command, or None if never exceeded threshold."""

    if len(times_s) != len(angles_deg) or not times_s:
        return None
    for t, angle in zip(times_s, angles_deg):
        if t < t_command_s:
            continue
        if abs(angle - start_angle_deg) >= threshold_deg:
            return float(t - t_command_s)
    return None


def rise_time_10_90_s(
    times_s: Sequence[float],
    angles_deg: Sequence[float],
    *,
    t_command_s: float,
    start_angle_deg: float,
    requested_delta_deg: float,
) -> float | None:
    """Time from 10% to 90% of requested increment along the command sign."""

    target = float(requested_delta_deg)
    if abs(target) < 1e-12:
        return None
    a10 = start_angle_deg + 0.10 * target
    a90 = start_angle_deg + 0.90 * target
    sign = 1.0 if target >= 0 else -1.0
    t10: float | None = None
    t90: float | None = None
    for t, angle in zip(times_s, angles_deg):
        if t < t_command_s:
            continue
        progress = (angle - start_angle_deg) * sign
        if t10 is None and progress >= 0.10 * abs(target) - 1e-12:
            t10 = float(t)
        if t10 is not None and progress >= 0.90 * abs(target) - 1e-12:
            t90 = float(t)
            break
    if t10 is None or t90 is None:
        return None
    _ = (a10, a90)
    return t90 - t10


def overshoot_deg(
    angles_deg: Sequence[float],
    *,
    start_angle_deg: float,
    requested_delta_deg: float,
    threshold_deg: float = MOTION_DETECT_DEG,
) -> float | None:
    """Peak excursion beyond requested increment; None if none observed."""

    if not angles_deg:
        return None
    target = float(requested_delta_deg)
    sign = 1.0 if target >= 0 else -1.0
    peak = max((angle - start_angle_deg) * sign for angle in angles_deg)
    extra = peak - abs(target)
    if extra > threshold_deg:
        return extra * sign
    return None


def settling_time_s(
    times_s: Sequence[float],
    angles_deg: Sequence[float],
    *,
    t_command_s: float,
    start_angle_deg: float,
    requested_delta_deg: float,
    t_end_s: float,
    band_deg: float | None = None,
) -> float | None:
    """First time the angle stays in-band until t_end; None if criterion unmet."""

    if len(times_s) != len(angles_deg) or not times_s:
        return None
    target = start_angle_deg + float(requested_delta_deg)
    band = band_deg
    if band is None:
        band = max(SETTLE_BAND_DEG, abs(float(requested_delta_deg)) * SETTLE_BAND_FRAC)
    in_band_from: float | None = None
    for t, angle in zip(times_s, angles_deg):
        if t < t_command_s:
            continue
        if abs(angle - target) <= band:
            if in_band_from is None:
                in_band_from = float(t)
        else:
            in_band_from = None
    if in_band_from is None:
        return None
    if times_s[-1] < t_end_s - 0.25:
        return None
    return in_band_from - t_command_s


def windowed_velocity_dps(
    times_s: Sequence[float],
    angles_deg: Sequence[float],
    *,
    window: int = VELOCITY_WINDOW,
) -> list[tuple[float, float]]:
    """Robust windowed least-squares slope (deg/s) vs window-center time."""

    n = min(len(times_s), len(angles_deg))
    if n < window or window < 3:
        return []
    out: list[tuple[float, float]] = []
    for i in range(0, n - window + 1):
        ts = [float(times_s[i + k]) for k in range(window)]
        ys = [float(angles_deg[i + k]) for k in range(window)]
        t0 = sum(ts) / window
        y0 = sum(ys) / window
        num = sum((t - t0) * (y - y0) for t, y in zip(ts, ys))
        den = sum((t - t0) ** 2 for t in ts)
        if den <= 1e-18:
            continue
        out.append((t0, num / den))
    return out


def peak_acceleration_dps2(velocity_series: Sequence[tuple[float, float]]) -> float | None:
    """Finite-difference acceleration peak if sampling supports it."""

    if len(velocity_series) < ACCEL_MIN_POINTS:
        return None
    accels: list[float] = []
    for i in range(1, len(velocity_series)):
        dt = velocity_series[i][0] - velocity_series[i - 1][0]
        if dt <= 1e-6:
            continue
        accels.append((velocity_series[i][1] - velocity_series[i - 1][1]) / dt)
    if len(accels) < 2:
        return None
    return max(accels, key=abs)


def mean_velocity_dps(velocity_series: Sequence[tuple[float, float]]) -> float | None:
    if not velocity_series:
        return None
    return sum(v for _, v in velocity_series) / len(velocity_series)


def peak_velocity_dps(velocity_series: Sequence[tuple[float, float]]) -> float | None:
    if not velocity_series:
        return None
    return max(velocity_series, key=lambda p: abs(p[1]))[1]


def motion_direction_label(requested_delta_deg: float) -> str:
    """Clockwise (positive increment) vs counterclockwise (negative increment)."""

    return "positive" if float(requested_delta_deg) >= 0.0 else "negative"


def expected_signed_speed_deg_s(
    requested_delta_deg: float, commanded_speed_dps: float
) -> float:
    """Commanded speed magnitude with the requested-increment sign (clockwise +)."""

    sign = 1.0 if float(requested_delta_deg) >= 0.0 else -1.0
    return sign * abs(float(commanded_speed_dps))


def _empty_trial_velocity(
    *,
    requested_delta_deg: float | None,
    commanded_speed_dps: float | None,
    quality_flag: str,
) -> dict[str, Any]:
    direction = None
    expected = None
    if requested_delta_deg is not None:
        direction = motion_direction_label(float(requested_delta_deg))
        if commanded_speed_dps is not None:
            expected = expected_signed_speed_deg_s(
                float(requested_delta_deg), float(commanded_speed_dps)
            )
    return {
        "motion_direction": direction,
        "estimated_velocity_signed_deg_s": [],
        "estimated_velocity_window_times_s": [],
        "achieved_velocity_signed_mean_deg_s": None,
        "achieved_velocity_magnitude_mean_deg_s": None,
        "achieved_velocity_magnitude_peak_deg_s": None,
        "velocity_tracking_error_signed_deg_s": None,
        "velocity_tracking_error_magnitude_deg_s": None,
        "velocity_estimation_method": VELOCITY_ESTIMATION_METHOD,
        "velocity_quality_flag": quality_flag,
        "active_motion_velocity_window_n": 0,
        "expected_signed_speed_deg_s": expected,
        "achieved_mean_velocity_dps": None,
        "peak_estimated_velocity_dps": None,
        "velocity_tracking_error_dps": None,
        "peak_estimated_acceleration_dps2": None,
    }


def trial_velocity_metrics(
    times_s: Sequence[float],
    angles_deg: Sequence[float],
    *,
    commanded_speed_dps: float,
    requested_delta_deg: float,
    phases: Sequence[str] | None = None,
    window: int = VELOCITY_WINDOW,
    near_zero_dps: float = NEAR_ZERO_VELOCITY_DPS,
) -> dict[str, Any]:
    """Direction-aware velocity from timestamped 0x92 samples (clockwise positive).

    Achieved-motion aggregation uses only the documented ``motion`` phase.
    Pre-command, settle, post-stop, and near-zero windows are excluded.
    """

    if phases is None:
        return _empty_trial_velocity(
            requested_delta_deg=requested_delta_deg,
            commanded_speed_dps=commanded_speed_dps,
            quality_flag=VELOCITY_QUALITY_UNAVAILABLE,
        )
    n = min(len(times_s), len(angles_deg), len(phases))
    motion_t: list[float] = []
    motion_a: list[float] = []
    for i in range(n):
        if phases[i] != PHASE_MOTION:
            continue
        motion_t.append(float(times_s[i]))
        motion_a.append(float(angles_deg[i]))
    if len(motion_t) < window:
        quality = (
            VELOCITY_QUALITY_UNAVAILABLE
            if not motion_t
            else VELOCITY_QUALITY_INSUFFICIENT
        )
        empty = _empty_trial_velocity(
            requested_delta_deg=requested_delta_deg,
            commanded_speed_dps=commanded_speed_dps,
            quality_flag=quality,
        )
        if motion_t:
            series = windowed_velocity_dps(motion_t, motion_a, window=window)
            empty["peak_estimated_acceleration_dps2"] = peak_acceleration_dps2(series)
        return empty

    series = windowed_velocity_dps(motion_t, motion_a, window=window)
    accel = peak_acceleration_dps2(series)
    valid = [(t, v) for t, v in series if abs(v) >= float(near_zero_dps)]
    if not valid:
        empty = _empty_trial_velocity(
            requested_delta_deg=requested_delta_deg,
            commanded_speed_dps=commanded_speed_dps,
            quality_flag=VELOCITY_QUALITY_NEAR_ZERO,
        )
        empty["peak_estimated_acceleration_dps2"] = accel
        return empty

    signed_vals = [v for _, v in valid]
    signed_mean = sum(signed_vals) / len(signed_vals)
    mag_vals = [abs(v) for v in signed_vals]
    mag_mean = sum(mag_vals) / len(mag_vals)
    mag_peak = max(mag_vals)
    signed_peak = peak_velocity_dps(valid)
    expected = expected_signed_speed_deg_s(requested_delta_deg, commanded_speed_dps)
    cmd_mag = abs(float(commanded_speed_dps))
    return {
        "motion_direction": motion_direction_label(requested_delta_deg),
        "estimated_velocity_signed_deg_s": signed_vals,
        "estimated_velocity_window_times_s": [t for t, _ in valid],
        "achieved_velocity_signed_mean_deg_s": signed_mean,
        "achieved_velocity_magnitude_mean_deg_s": mag_mean,
        "achieved_velocity_magnitude_peak_deg_s": mag_peak,
        "velocity_tracking_error_signed_deg_s": signed_mean - expected,
        "velocity_tracking_error_magnitude_deg_s": mag_mean - cmd_mag,
        "velocity_estimation_method": VELOCITY_ESTIMATION_METHOD,
        "velocity_quality_flag": VELOCITY_QUALITY_OK,
        "active_motion_velocity_window_n": len(valid),
        "expected_signed_speed_deg_s": expected,
        "achieved_mean_velocity_dps": signed_mean,
        "peak_estimated_velocity_dps": signed_peak,
        "velocity_tracking_error_dps": signed_mean - expected,
        "peak_estimated_acceleration_dps2": accel,
    }


def trial_velocity_from_csv_rows(
    csv_rows: Sequence[Mapping[str, Any]],
    trial_id: Any,
    *,
    commanded_speed_dps: float,
    requested_delta_deg: float,
    window: int = VELOCITY_WINDOW,
    near_zero_dps: float = NEAR_ZERO_VELOCITY_DPS,
) -> dict[str, Any]:
    """Recompute trial velocity from raw.csv 0x92 samples (does not modify files)."""

    times: list[float] = []
    angles: list[float] = []
    phases: list[str] = []
    motion_angles_without_time = 0
    want = str(trial_id)
    for row in csv_rows:
        if str(row.get("trial_id", "")).strip() != want:
            continue
        event = str(row.get("event_type") or "").strip()
        if event and event != EVENT_SAMPLE:
            continue
        phase = str(row.get("phase") or "").strip()
        t = _f(row.get("timestamp_monotonic_s"))
        angle = _f(row.get("angle_deg"))
        if angle is not None and t is None and phase == PHASE_MOTION:
            motion_angles_without_time += 1
        if t is None or angle is None:
            continue
        times.append(t)
        angles.append(angle)
        phases.append(phase)
    if not times:
        quality = (
            VELOCITY_QUALITY_MISSING_TIMESTAMPS
            if motion_angles_without_time
            else VELOCITY_QUALITY_UNAVAILABLE
        )
        return _empty_trial_velocity(
            requested_delta_deg=requested_delta_deg,
            commanded_speed_dps=commanded_speed_dps,
            quality_flag=quality,
        )
    return trial_velocity_metrics(
        times,
        angles,
        commanded_speed_dps=commanded_speed_dps,
        requested_delta_deg=requested_delta_deg,
        phases=phases,
        window=window,
        near_zero_dps=near_zero_dps,
    )


def trial_timing_from_csv_rows(
    csv_rows: Sequence[Mapping[str, Any]],
    trial_id: Any,
    *,
    requested_delta_deg: float,
) -> dict[str, Any]:
    """Delay/rise/settle from timestamped CSV samples; unavailable if clocks are blank."""

    want = str(trial_id)
    t_cmd: float | None = None
    start_angle: float | None = None
    times: list[float] = []
    angles: list[float] = []
    motion_angles_without_time = 0
    empty = {
        "motion_delay_s": None,
        "rise_time_10_90_s": None,
        "settling_time_s": None,
        "timing_quality_flag": TIMING_QUALITY_UNAVAILABLE,
        "t_command_monotonic_s": None,
        "t_stop_monotonic_s": None,
    }
    t_stop: float | None = None
    for row in csv_rows:
        if str(row.get("trial_id", "")).strip() != want:
            continue
        event = str(row.get("event_type") or "").strip()
        phase = str(row.get("phase") or "").strip()
        t = _f(row.get("timestamp_monotonic_s"))
        t_cmd_row = _f(row.get("t_command_monotonic_s"))
        t_stop_row = _f(row.get("t_stop_monotonic_s"))
        if t_cmd is None and t_cmd_row is not None:
            t_cmd = t_cmd_row
        if t_stop is None and t_stop_row is not None:
            t_stop = t_stop_row
        if event == EVENT_COMMAND:
            if t is not None:
                t_cmd = t
            continue
        if event and event != EVENT_SAMPLE:
            if event == EVENT_STOP and t is not None:
                t_stop = t
            continue
        angle = _f(row.get("angle_deg"))
        if angle is not None and t is None and phase == PHASE_MOTION:
            motion_angles_without_time += 1
        if t is None or angle is None:
            continue
        if start_angle is None and phase in ("preflight", PHASE_MOTION, ""):
            start_angle = angle
        times.append(t)
        angles.append(angle)
    if t_cmd is None:
        empty["timing_quality_flag"] = (
            TIMING_QUALITY_MISSING_TIMESTAMPS
            if motion_angles_without_time
            else TIMING_QUALITY_UNAVAILABLE
        )
        return empty
    if start_angle is None:
        start_angle = angles[0] if angles else 0.0
    t_end = times[-1] if times else t_cmd
    empty["t_command_monotonic_s"] = t_cmd
    empty["t_stop_monotonic_s"] = t_stop
    empty["motion_delay_s"] = first_detectable_motion_delay_s(
        times, angles, t_command_s=t_cmd, start_angle_deg=start_angle
    )
    empty["rise_time_10_90_s"] = rise_time_10_90_s(
        times,
        angles,
        t_command_s=t_cmd,
        start_angle_deg=start_angle,
        requested_delta_deg=requested_delta_deg,
    )
    empty["settling_time_s"] = settling_time_s(
        times,
        angles,
        t_command_s=t_cmd,
        start_angle_deg=start_angle,
        requested_delta_deg=requested_delta_deg,
        t_end_s=t_end,
    )
    empty["timing_quality_flag"] = TIMING_QUALITY_OK
    return empty


def nearest_offset_angle(
    times_s: Sequence[float],
    angles_deg: Sequence[float],
    *,
    t0_s: float,
    offset_s: float,
    tol_s: float = 0.12,
) -> float | None:
    target = t0_s + offset_s
    best: tuple[float, float] | None = None
    for t, angle in zip(times_s, angles_deg):
        dt = abs(t - target)
        if best is None or dt < best[0]:
            best = (dt, float(angle))
    if best is None or best[0] > tol_s:
        return None
    return best[1]


def relaxation_timeline(
    times_s: Sequence[float],
    angles_deg: Sequence[float],
    *,
    t_stop_s: float,
    settled_angle_deg: float,
    offsets_s: Sequence[float] = RELAXATION_OFFSETS_S,
) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    for offset in offsets_s:
        angle = nearest_offset_angle(
            times_s, angles_deg, t0_s=t_stop_s, offset_s=float(offset)
        )
        key = f"{offset:g}"
        out[key] = None if angle is None else angle - settled_angle_deg
    return out


def still_time_s(
    times_s: Sequence[float],
    angles_deg: Sequence[float],
    *,
    t_stop_s: float,
    window: int = 5,
    threshold_deg: float = MOTION_DETECT_DEG,
) -> float | None:
    """Time after stop until a window stays within threshold; else None."""

    pairs = [(t, a) for t, a in zip(times_s, angles_deg) if t >= t_stop_s]
    if len(pairs) < window:
        return None
    for i in range(0, len(pairs) - window + 1):
        chunk = [pairs[i + k][1] for k in range(window)]
        if max(chunk) - min(chunk) <= threshold_deg:
            return pairs[i][0] - t_stop_s
    return None


def hysteresis_proxy_deg(
    positive_errors: Sequence[float],
    negative_errors: Sequence[float],
) -> float | None:
    """Internal-motor-angle hysteresis/deadband proxy; not output-side backlash."""

    pos = [float(v) for v in positive_errors]
    neg = [float(v) for v in negative_errors]
    if not pos or not neg:
        return None
    mean_p = sum(pos) / len(pos)
    mean_n = sum(neg) / len(neg)
    return abs(mean_p - mean_n) / 2.0
