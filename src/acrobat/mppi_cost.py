"""Staged MPPI costs in the plant hanging frame. Upright is q1=π, q2=0.

Rollouts integrate at the sim rate, so a trajectory has ``substeps`` states per
MPPI control step. ``stage_scale`` multiplies the summed stage cost; the runner
passes ``1 / substeps`` so the stage sum is in units of control steps and does
not change when ``timestep_s`` changes. The default of 1 keeps the raw sum.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Mapping

import numpy as np

from acrobat.dynamics import AcrobatDynamics

Array = np.ndarray
CostFn = Callable[[Array, Array], Array]


def wrap_pi(angle: Array) -> Array:
    return np.arctan2(np.sin(angle), np.cos(angle))


def _stage_u(traj: Array, controls: Array) -> tuple[Array, Array, Array]:
    """States after each applied u: (N, T, 2) q, qd and (N, T) u."""
    q = traj[:, 1:, :2]
    qd = traj[:, 1:, 2:]
    return q, qd, controls


def make_cost(
    task: str,
    dyn: AcrobatDynamics,
    params: Mapping[str, Any],
    *,
    stage_scale: float = 1.0,
) -> CostFn:
    task = str(task)
    block = dict(params.get(task, params))
    scale = float(stage_scale)
    if not scale > 0.0:
        raise ValueError("stage_scale must be > 0")
    if task == "regulate":
        return _regulate(block, scale)
    if task == "pump":
        return _pump(dyn, block, scale)
    if task == "swingup":
        return _swingup(dyn, block, scale)
    raise ValueError(f"unknown MPPI task {task!r}")


def _regulate(p: Mapping[str, Any], scale: float) -> CostFn:
    q2_des = float(p.get("q2_des", 0.25))
    w_q1 = float(p.get("w_q1", 0.5))
    w_q2 = float(p.get("w_q2", 10.0))
    w_qd = float(p.get("w_qd", 0.04))
    w_u = float(p.get("w_u", 0.003))
    w_term = float(p.get("w_term", 6.0))

    def cost(traj: Array, controls: Array) -> Array:
        q, qd, u = _stage_u(traj, controls)
        e1 = wrap_pi(q[:, :, 0])
        e2 = wrap_pi(q[:, :, 1] - q2_des)
        stage = w_q1 * e1**2 + w_q2 * e2**2 + w_qd * np.sum(qd**2, axis=-1) + w_u * u**2
        term = w_term * (e1[:, -1] ** 2 + e2[:, -1] ** 2)
        return scale * np.sum(stage, axis=1) + term

    return cost


def _pump(dyn: AcrobatDynamics, p: Mapping[str, Any], scale: float) -> CostFn:
    w_hang = float(p.get("w_hang", 1.0))
    w_energy = float(p.get("w_energy", 1.2))
    w_qd = float(p.get("w_qd", 0.002))
    w_u = float(p.get("w_u", 0.0004))
    w_term = float(p.get("w_term", 4.0))
    # Terminal reward on pumped energy; historically 2 * w_energy.
    w_term_energy = float(p.get("w_term_energy", 2.0 * w_energy))
    e_max = float(p.get("e_max", 8.0))
    e_hang = float(dyn.potential(np.zeros(2)))

    def cost(traj: Array, controls: Array) -> Array:
        q, qd, u = _stage_u(traj, controls)
        n, t, _ = q.shape
        qf = q.reshape(n * t, 2)
        qdf = qd.reshape(n * t, 2)
        energy = dyn.energy(qf, qdf).reshape(n, t)
        pumped = np.clip(energy - e_hang, 0.0, e_max)
        hang = 1.0 + np.cos(q[:, :, 0])
        spd = np.clip(np.sum(qd**2, axis=-1), 0.0, 80.0)
        stage = w_hang * hang - w_energy * pumped + w_qd * spd + w_u * u**2
        term = w_term * hang[:, -1] - w_term_energy * pumped[:, -1]
        return scale * np.sum(stage, axis=1) + term

    return cost


def _swingup(dyn: AcrobatDynamics, p: Mapping[str, Any], scale: float) -> CostFn:
    w_q1 = float(p.get("w_q1", 6.0))
    w_q2 = float(p.get("w_q2", 3.0))
    w_qd = float(p.get("w_qd", 0.004))
    w_qd_hold = float(p.get("w_qd_hold", 0.45))
    w_energy = float(p.get("w_energy", 0.8))
    w_over = float(p.get("w_over", 0.12))
    w_u = float(p.get("w_u", 0.0004))
    w_term = float(p.get("w_term", 40.0))
    e_up = float(dyn.potential(np.array([np.pi, 0.0])))

    def cost(traj: Array, controls: Array) -> Array:
        q, qd, u = _stage_u(traj, controls)
        n, t, _ = q.shape
        qf = q.reshape(n * t, 2)
        qdf = qd.reshape(n * t, 2)
        energy = dyn.energy(qf, qdf).reshape(n, t)
        below = np.clip(e_up - energy, 0.0, 20.0)
        above = np.clip(energy - e_up, 0.0, 20.0)
        e1 = wrap_pi(q[:, :, 0] - np.pi)
        e2 = wrap_pi(q[:, :, 1])
        near = 0.5 * (1.0 - np.cos(q[:, :, 0]))
        spd = np.clip(np.sum(qd**2, axis=-1), 0.0, 80.0)
        stage = (
            w_q1 * e1**2
            + w_q2 * near * e2**2
            + w_energy * below
            + w_over * above
            + (w_qd + w_qd_hold * near) * spd
            + w_u * u**2
        )
        term = w_term * (e1[:, -1] ** 2 + e2[:, -1] ** 2 + 0.4 * spd[:, -1])
        return scale * np.sum(stage, axis=1) + term

    return cost
