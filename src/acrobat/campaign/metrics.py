"""Internal-motor-angle metrics from timestamped 0x92 samples (offline-safe)."""

from __future__ import annotations

from typing import Any, Sequence

UNRESOLVED = None
MOTION_DETECT_DEG = 0.02
SETTLE_BAND_DEG = 0.05
SETTLE_BAND_FRAC = 0.02
VELOCITY_WINDOW = 5
ACCEL_MIN_POINTS = 4
RELAXATION_OFFSETS_S: tuple[float, ...] = (0.25, 0.5, 1.0, 2.0, 5.0, 10.0)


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
