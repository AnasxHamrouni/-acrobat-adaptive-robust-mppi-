"""Characterization analyses on synthetic logs with known friction, limit and base motion."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest

from acrobat.identify.characterize import drive_curves, phone_vibration, read_pi_samples, coast_curve
from acrobat.identify.rig import SafetyError, stairs_schedule

P2, P5, K = 0.00244, 0.118, 0.00223
B, FC = 0.0094, 0.079          # elbow + motor friction (constant model)
I0, SLOPE = 230.0, -4.4        # deliverable current limit: I0 + SLOPE*|w|


def _simulate(segments, *, cut_at: float | None = None, dt: float = 0.001):
    """Link 2 with link 1 clamped; drive limits the current at speed; None current after cut."""
    t_end = segments[-1].t1
    t = np.arange(0.0, t_end, dt)
    th = om = 0.0
    out_th, out_cmd, out_meas = [], [], []
    for tt in t:
        cmd = next((s.iq for s in segments if s.t0 <= tt < s.t1), 0)
        powered = cut_at is None or tt < cut_at
        lim = max(I0 + SLOPE * abs(om), 0.0)
        meas = float(np.sign(cmd) * min(abs(cmd), lim)) if (cmd and np.sign(cmd) == np.sign(om or cmd)) else float(cmd)
        meas = meas if powered else 0.0
        torque = K * meas - P5 * np.sin(th) - (B * om + FC * np.tanh(om / 0.05))
        om += dt * torque / P2
        th += dt * om
        out_th.append(th), out_cmd.append(cmd if powered else 0), out_meas.append(meas)
    return t, np.array(out_th), np.array(out_cmd), np.array(out_meas)


def _write_run(path: Path, t, th, cmd, meas, *, until: float | None = None) -> Path:
    path.mkdir(parents=True)
    t0 = 1_800_000_000 * 10**9
    keep = t <= (until if until is not None else t[-1])
    with (path / "encoders.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["valid", "t_real_ns", "q1_rad", "q2_rad"])
        for tt, a in zip(t[keep], th[keep]):
            w.writerow([1, int(t0 + tt * 1e9), 0.0, a])
    with (path / "commands.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_send_ns", "t_reply_ns", "iq_cmd", "current_raw"])
        for tt, c, m in list(zip(t[keep], cmd[keep], meas[keep]))[::5]:   # 200 Hz commands
            w.writerow([int(t0 + tt * 1e9), int(t0 + (tt + 0.0005) * 1e9), c, round(m)])
    (path / "summary.json").write_text(json.dumps({"mode": "stairs"}))
    return path


def test_stairs_schedule_runs_both_directions_and_rejects_bad_levels() -> None:
    segs = stairs_schedule([300, 150, 80], step_s=2.0, rest_s=4.0)
    assert [s.iq for s in segs] == [0, 300, 150, 80, 0, -300, -150, -80, 0]
    assert segs[4].label == "coast" and segs[-1].t1 == pytest.approx(1 + 3 * 2 + 4 + 3 * 2 + 4)
    with pytest.raises(SafetyError):
        stairs_schedule([300, -80])
    with pytest.raises(SafetyError):
        stairs_schedule([5000])


def test_drive_curves_recover_friction_and_current_limit(tmp_path: Path) -> None:
    segs = stairs_schedule([300, 200, 150, 120, 100], step_s=4.0, rest_s=3.0)
    t, th, cmd, meas = _simulate(segs)
    run = _write_run(tmp_path / "stairs", t, th, cmd, meas)
    res = drive_curves(run, p2=P2, p5=P5, k=K)
    steady = res["steady"]
    assert len(steady) >= 6
    for s in steady:                              # k·i balances friction at steady speed
        w = s["speed_rad_s"]
        assert s["friction_nm"] == pytest.approx(B * w + FC * np.sign(w), abs=0.01)
    pos = res["torque_speed"]["positive"]
    assert pos["slope_counts_per_rad_s"] == pytest.approx(SLOPE, rel=0.1)
    assert pos["current_at_zero_speed"] == pytest.approx(I0, rel=0.05)
    fit = res["fit_steady_and_coast"]
    assert fit["viscous_nms_rad"] == pytest.approx(B, rel=0.25)
    assert fit["coulomb_nm"] == pytest.approx(FC, rel=0.25)


def test_unpowered_coast_continues_with_pi_log(tmp_path: Path) -> None:
    from acrobat.identify.rig import hold_schedule

    segs = hold_schedule([300], hold_s=4.0, rest_s=6.0)
    t, th, cmd, meas = _simulate(segs, cut_at=4.0)      # e-stop 3 s into the hold
    run = _write_run(tmp_path / "estop", t, th, cmd, meas, until=4.0)
    t0 = 1_800_000_000 * 10**9
    with (tmp_path / "samples.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_real_ns", "shoulder_ok", "elbow_ok", "shoulder_deg", "elbow_deg"])
        for tt, a in zip(t, th):                         # Pi: opposite sign, offset, degrees
            w.writerow([int(t0 + tt * 1e9), 1, 1, 12.0, 500.0 - np.degrees(a)])
    res = coast_curve(run, pi_log=read_pi_samples(tmp_path / "samples.csv"), p2=P2, p5=P5)
    assert res["top_speed_rad_s"] > 20.0
    fit = res["fit_coast_unpowered"]
    assert fit["coulomb_nm"] == pytest.approx(FC, rel=0.3)


def test_phone_vibration_reports_band_and_equivalent_torque(tmp_path: Path) -> None:
    dt = 0.0025
    t = np.arange(0.0, 40.0, dt)
    rng = np.random.default_rng(0)
    ax = rng.normal(0, 0.01, t.size) + np.where(t > 10.0, 0.2 * np.sqrt(2) * np.sin(2 * np.pi * 1.0 * t), 0.0)
    ay = rng.normal(0, 0.01, t.size)
    az = rng.normal(0, 0.01, t.size)
    path = tmp_path / "phone.csv"
    with path.open("w", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Time (s)", "Linear Acceleration x (m/s^2)", "Linear Acceleration y (m/s^2)", "Linear Acceleration z (m/s^2)"])
        for row in zip(t, ax, ay, az):
            w.writerow([f"{v:.6f}".replace(".", ",") for v in row])
    res = phone_vibration(path, idle_s=10.0, p4=3.5863, residual_nm=0.15)
    swing = res["bands"][0]
    assert swing["horizontal_rms_m_s2"] == pytest.approx(0.2, rel=0.1)
    assert swing["equivalent_shoulder_torque_nm"] == pytest.approx(3.5863 / 9.81 * 0.2, rel=0.1)
    assert np.hypot(*swing["idle_rms_m_s2"][:2]) < 0.02
