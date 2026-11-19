"""LQR catch at the upright (q1 = π, q2 = 0) for the swing-up controllers.

Shared by the MPPI (N) and energy (E) baselines so both are judged with the same hold.
The gain comes from the frictionless linearization at upright (discrete Riccati iteration,
explicit Euler at ``dt``); the modelled motor-shaft friction is fed forward because it acts
along the input direction. Elbow friction acts between the links and cannot be cancelled.

The catch takes over inside a small entry region and hands back to the swing-up controller
only when the shoulder leaves a wider exit band; link 2 may swing far while it balances.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Mapping

import numpy as np

from acrobat.dynamics import AcrobatDynamics
from acrobat.mppi_cost import wrap_pi

Array = np.ndarray
UPRIGHT = np.array([np.pi, 0.0, 0.0, 0.0])


@dataclass(frozen=True)
class CatchConfig:
    q_weights: tuple[float, float, float, float] = (10.0, 10.0, 1.0, 1.0)
    r_weight: float = 3.0
    dt: float = 0.004               # LQR rate (250 Hz)
    # Entry region tuned 18 Nov 2026 with the energy swing-up (300 g tip, 70% elbow friction):
    # 8° / 2 rad/s catches every arrival; 4° / 1 rad/s let the arm pass over the top.
    entry_q1_deg: float = 8.0
    entry_q2_deg: float = 25.0
    entry_qd1: float = 2.0          # rad/s
    entry_qd2: float = 6.0          # rad/s
    exit_q1_deg: float = 15.0
    exit_q2_deg: float = 150.0

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> CatchConfig:
        fields = cls.__dataclass_fields__
        out = {}
        for k, v in raw.items():
            if k not in fields:
                continue
            out[k] = tuple(float(x) for x in v) if k == "q_weights" else float(v)
        return cls(**out)


def upright_error(x: Array) -> Array:
    x = np.asarray(x, dtype=float)
    return np.array([wrap_pi(x[0] - np.pi), wrap_pi(x[1]), x[2], x[3]], dtype=float)


def linearize_upright(dyn: AcrobatDynamics, *, frictionless: bool = True, h: float = 1e-5) -> tuple[Array, Array]:
    """Continuous-time A (4×4) and B (4,) at upright."""
    d = dyn
    if frictionless:
        d = replace(dyn, b1=0.0, b2=0.0, fc1=0.0, fc2=0.0, motor_damping=0.0, motor_coulomb=0.0, fs2=0.0, fsm=0.0)
    d = replace(d, ts_speed=(), ts_torque=())

    def f(x: Array, u: float) -> Array:
        return np.concatenate((x[2:], d.accelerations(x[:2], x[2:], u)))

    a = np.zeros((4, 4))
    for j in range(4):
        e = np.zeros(4)
        e[j] = h
        a[:, j] = (f(UPRIGHT + e, 0.0) - f(UPRIGHT - e, 0.0)) / (2.0 * h)
    b = (f(UPRIGHT, h) - f(UPRIGHT, -h)) / (2.0 * h)
    return a, b


def lqr_gain(dyn: AcrobatDynamics, config: CatchConfig | None = None, *, iterations: int = 20000) -> Array:
    """K (4,) with u = −K·e, discrete LQR on the Euler-discretized upright linearization."""
    cfg = config if config is not None else CatchConfig()
    a, b = linearize_upright(dyn)
    ad = np.eye(4) + cfg.dt * a
    bd = (cfg.dt * b).reshape(4, 1)
    q = np.diag(cfg.q_weights)
    r = np.array([[cfg.r_weight]])
    p = q.copy()
    for _ in range(iterations):
        k = np.linalg.solve(r + bd.T @ p @ bd, bd.T @ p @ ad)
        p_next = q + ad.T @ p @ (ad - bd @ k)
        if np.allclose(p_next, p, rtol=1e-12, atol=1e-12):
            p = p_next
            break
        p = p_next
    return np.linalg.solve(r + bd.T @ p @ bd, bd.T @ p @ ad)[0]


class UprightCatch:
    """LQR hold with entry / exit hysteresis. ``active`` tells the runner who is in control."""

    def __init__(self, dynamics: AcrobatDynamics, config: CatchConfig | None = None) -> None:
        self.dynamics = dynamics
        self.config = config if config is not None else CatchConfig()
        self.K = lqr_gain(dynamics, self.config)
        self.c = np.asarray(dynamics.motor_shaft_vector, dtype=float)
        self.active = False

    def reset(self) -> None:
        self.active = False

    def update(self, x: Array) -> bool:
        """Switch on entering the catch region, off on leaving the exit band. Returns ``active``."""
        cfg = self.config
        e = upright_error(x)
        if not self.active:
            self.active = bool(
                abs(e[0]) < np.radians(cfg.entry_q1_deg)
                and abs(e[1]) < np.radians(cfg.entry_q2_deg)
                and abs(e[2]) < cfg.entry_qd1
                and abs(e[3]) < cfg.entry_qd2
            )
        elif abs(e[0]) > np.radians(cfg.exit_q1_deg) or abs(e[1]) > np.radians(cfg.exit_q2_deg):
            self.active = False
        return self.active

    def command(self, x: Array) -> float:
        d = self.dynamics
        x = np.asarray(x, dtype=float)
        w = float(x[2:] @ self.c)
        ff = d.motor_damping * w + d.motor_coulomb * np.tanh(w / max(d.coulomb_eps, 1e-9)) + float(d.stribeck(w, d.fsm))
        return float(-self.K @ upright_error(x) + ff)
