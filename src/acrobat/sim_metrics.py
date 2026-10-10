"""Metrics for Acrobat simulation verification runs."""

from __future__ import annotations

from typing import Any, Mapping

import numpy as np

Array = np.ndarray

HANDBOOK_ONSET_DEG = 0.02


def hanging_residual(q: Array) -> float:
    q = np.asarray(q, dtype=float)
    if q.ndim == 1:
        return float(np.linalg.norm(q[:2]))
    return float(np.sqrt(np.mean(np.sum(q[:, :2] ** 2, axis=1))))


def energy_drift(energy: Array) -> dict[str, float]:
    e = np.asarray(energy, dtype=float)
    e0 = float(e[0])
    return {
        "e0": e0,
        "max_abs_drift": float(np.max(np.abs(e - e0))),
        "final_minus_start": float(e[-1] - e0),
        "relative_drift": float(np.max(np.abs(e - e0)) / max(abs(e0), 1e-9)),
    }


def control_effort(u: Array, dt: float) -> float:
    u = np.asarray(u, dtype=float)
    return float(np.sum(u**2) * dt)


def rms(values: Array) -> float:
    v = np.asarray(values, dtype=float)
    return float(np.sqrt(np.mean(v**2)))


def delay_onset_s(
    time_s: Array,
    q: Array,
    u: Array,
    *,
    threshold_deg: float = HANDBOOK_ONSET_DEG,
    q0: Array | None = None,
) -> float | None:
    """First time |Δq| exceeds the handbook 0.02° after a command becomes nonzero."""
    t = np.asarray(time_s, dtype=float)
    q = np.asarray(q, dtype=float)
    u = np.asarray(u, dtype=float)
    cmd = np.nonzero(np.abs(u) > 1e-9)[0]
    if cmd.size == 0:
        return None
    i0 = int(cmd[0])
    ref = q[i0] if q0 is None else np.asarray(q0, dtype=float)
    if q.ndim == 1:
        dq = np.abs(q - ref)
    else:
        dq = np.linalg.norm(q - ref, axis=-1)
    thresh = np.deg2rad(threshold_deg)
    hit = np.nonzero(dq[i0:] >= thresh)[0]
    if hit.size == 0:
        return None
    return float(t[i0 + int(hit[0])] - t[i0])


def pd_tracking_rms(q2: Array, q2_des: float) -> float:
    err = np.asarray(q2, dtype=float) - q2_des
    return rms(err)


def summarize_timeseries(
    time_s: Array,
    q: Array,
    qd: Array,
    u_cmd: Array,
    u_applied: Array,
    energy: Array | None = None,
    *,
    dt: float,
    q2_des: float | None = None,
) -> dict[str, Any]:
    q = np.asarray(q, dtype=float)
    summary: dict[str, Any] = {
        "duration_s": float(np.asarray(time_s)[-1] - np.asarray(time_s)[0])
        if len(time_s)
        else 0.0,
        "n": int(len(time_s)),
        "hanging_residual_rms": hanging_residual(q),
        "u_cmd_max_abs": float(np.max(np.abs(u_cmd))) if len(u_cmd) else 0.0,
        "u_applied_max_abs": float(np.max(np.abs(u_applied))) if len(u_applied) else 0.0,
        "control_effort": control_effort(u_applied, dt),
        "delay_onset_s": delay_onset_s(time_s, q, u_cmd),
        "finite": bool(np.all(np.isfinite(q)) and np.all(np.isfinite(qd))),
    }
    if energy is not None:
        summary["energy"] = energy_drift(energy)
    if q2_des is not None:
        summary["pd_q2_rms"] = pd_tracking_rms(q[:, 1], q2_des)
    return summary


def write_summary_extras(summary: Mapping[str, Any]) -> dict[str, Any]:
    return dict(summary)


def planner_step_report(
    step_s: Array,
    *,
    p99_limit_s: float = 0.015,
    over_limit_s: float = 0.020,
) -> dict[str, Any]:
    """H1: planner-step p99 under 15 ms, and no step over 20 ms."""

    steps = np.asarray(step_s, dtype=float).reshape(-1)
    if steps.size == 0 or not np.all(np.isfinite(steps)):
        return {
            "n": int(steps.size),
            "p50_ms": None,
            "p99_ms": None,
            "max_ms": None,
            "n_over_20ms": 0,
            "late_steps": [],
            "h1_pass": False,
        }
    late = np.flatnonzero(steps > over_limit_s)
    p99_s = float(np.percentile(steps, 99))
    return {
        "n": int(steps.size),
        "p50_ms": float(np.percentile(steps, 50) * 1e3),
        "p99_ms": p99_s * 1e3,
        "max_ms": float(np.max(steps) * 1e3),
        "n_over_20ms": int(late.size),
        "late_steps": [int(i) for i in late],
        "h1_pass": bool(p99_s < p99_limit_s and late.size == 0),
    }
