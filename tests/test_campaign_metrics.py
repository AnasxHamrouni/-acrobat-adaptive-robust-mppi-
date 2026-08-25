"""Synthetic delay/rise/speed/reversal/relaxation metrics (no CAN)."""

from __future__ import annotations

import pytest

from acrobat.campaign.metrics import (
    first_detectable_motion_delay_s,
    hysteresis_proxy_deg,
    mean_velocity_dps,
    overshoot_deg,
    peak_acceleration_dps2,
    relaxation_timeline,
    rise_time_10_90_s,
    settling_time_s,
    trial_velocity_metrics,
    windowed_velocity_dps,
)


def test_delay_and_rise_and_settle() -> None:
    # 10 deg at 10 deg/s, samples every 0.02 s, command at t=0, start 0.
    times = [i * 0.02 for i in range(80)]
    angles = [min(10.0, max(0.0, (t - 0.04) * 10.0)) for t in times]
    delay = first_detectable_motion_delay_s(
        times, angles, t_command_s=0.0, start_angle_deg=0.0
    )
    assert delay == pytest.approx(0.06, abs=0.03)
    rise = rise_time_10_90_s(
        times, angles, t_command_s=0.0, start_angle_deg=0.0, requested_delta_deg=10.0
    )
    assert rise == pytest.approx(0.8, abs=0.08)
    settle = settling_time_s(
        times,
        angles,
        t_command_s=0.0,
        start_angle_deg=0.0,
        requested_delta_deg=10.0,
        t_end_s=1.6,
    )
    assert settle is not None
    assert overshoot_deg(angles, start_angle_deg=0.0, requested_delta_deg=10.0) is None


def test_unresolved_rise_when_short() -> None:
    times = [0.0, 0.02, 0.04]
    angles = [0.0, 0.01, 0.02]
    assert (
        rise_time_10_90_s(
            times, angles, t_command_s=0.0, start_angle_deg=0.0, requested_delta_deg=10.0
        )
        is None
    )


def test_windowed_velocity_constant_slope() -> None:
    times = [i * 0.02 for i in range(20)]
    angles = [5.0 * t for t in times]
    series = windowed_velocity_dps(times, angles, window=5)
    mean = mean_velocity_dps(series)
    assert mean == pytest.approx(5.0, abs=0.05)
    # Constant velocity => acceleration proxy unresolved or near 0
    acc = peak_acceleration_dps2(series)
    if acc is not None:
        assert abs(acc) < 1.0


def test_relaxation_timeline() -> None:
    t_stop = 1.0
    times = [t_stop + o for o in (0.0, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0)]
    angles = [10.0, 9.9, 9.85, 9.85, 9.85, 9.85, 9.85]
    rel = relaxation_timeline(times, angles, t_stop_s=t_stop, settled_angle_deg=10.0)
    assert rel["0.25"] == pytest.approx(-0.10, abs=0.02)
    assert rel["10"] == pytest.approx(-0.15, abs=0.02)


def test_hysteresis_proxy() -> None:
    proxy = hysteresis_proxy_deg([0.04, 0.06], [-0.02, -0.04])
    assert proxy == pytest.approx(0.04, abs=1e-6)


def _constant_velocity_trace(
    *,
    sign: float,
    speed_dps: float = 2.0,
    travel_deg: float = 10.0,
    dt: float = 0.05,
) -> tuple[list[float], list[float], list[str]]:
    times: list[float] = []
    angles: list[float] = []
    phases: list[str] = []
    t = 0.0
    angle = 0.0
    for _ in range(8):
        times.append(t)
        angles.append(angle)
        phases.append("preflight")
        t += dt
    motion_s = travel_deg / speed_dps
    n_motion = int(round(motion_s / dt))
    for _ in range(n_motion):
        times.append(t)
        angles.append(angle)
        phases.append("motion")
        t += dt
        angle += sign * speed_dps * dt
    for phase in ("settle", "post_stop"):
        for _ in range(40):
            times.append(t)
            angles.append(angle)
            phases.append(phase)
            t += dt
    return times, angles, phases


def test_trial_velocity_excludes_settle_and_post_stop() -> None:
    times, angles, phases = _constant_velocity_trace(sign=1.0)
    metrics = trial_velocity_metrics(
        times, angles, commanded_speed_dps=2.0, requested_delta_deg=10.0, phases=phases
    )
    assert metrics["velocity_quality_flag"] == "ok"
    assert metrics["achieved_velocity_signed_mean_deg_s"] == pytest.approx(2.0, abs=0.05)
    assert metrics["achieved_velocity_magnitude_mean_deg_s"] == pytest.approx(2.0, abs=0.05)
    assert metrics["velocity_tracking_error_magnitude_deg_s"] == pytest.approx(0.0, abs=0.05)
    all_series = windowed_velocity_dps(times, angles, window=5)
    contaminated = mean_velocity_dps(all_series)
    assert contaminated is not None
    assert contaminated < 1.2


def test_trial_velocity_unavailable_without_motion_phase() -> None:
    times = [i * 0.05 for i in range(20)]
    angles = [2.0 * t for t in times]
    metrics = trial_velocity_metrics(
        times,
        angles,
        commanded_speed_dps=2.0,
        requested_delta_deg=10.0,
        phases=["post_stop"] * len(times),
    )
    assert metrics["velocity_quality_flag"] == "unavailable_no_active_motion_interval"
    assert metrics["achieved_velocity_magnitude_mean_deg_s"] is None


def test_trial_velocity_missing_csv_timestamps() -> None:
    from acrobat.campaign.metrics import trial_velocity_from_csv_rows

    rows = [
        {
            "trial_id": "1",
            "phase": "motion",
            "event_type": "sample",
            "timestamp_monotonic_s": "",
            "angle_deg": str(0.1 * i),
        }
        for i in range(20)
    ]
    metrics = trial_velocity_from_csv_rows(
        rows, 1, commanded_speed_dps=2.0, requested_delta_deg=10.0
    )
    assert metrics["velocity_quality_flag"] == "unavailable_missing_timestamps"
    assert metrics["achieved_velocity_magnitude_mean_deg_s"] is None
