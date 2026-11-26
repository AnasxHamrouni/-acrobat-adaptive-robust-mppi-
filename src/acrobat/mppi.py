"""Williams MPPI on the nominal 2D Acrobat model, with a committed delay prefix."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import numpy as np

from acrobat.dynamics import AcrobatDynamics
from acrobat.mppi_cost import CostFn, wrap_pi

Array = np.ndarray


@dataclass(frozen=True)
class MPPIConfig:
    n_samples: int = 512
    horizon: int = 40
    mppi_dt: float = 0.02
    lam: float = 0.6
    sigma: float = 0.8
    tau_max: float = 3.5
    sim_dt: float = 0.002
    sigma_hold: float = 0.0
    hold_band: float = 0.5

    @property
    def substeps(self) -> int:
        n = int(round(self.mppi_dt / self.sim_dt))
        if n < 1:
            raise ValueError("mppi_dt must be >= sim_dt")
        return n

    @classmethod
    def from_mapping(
        cls,
        raw: Mapping[str, Any],
        *,
        sim_dt: float,
        tau_max: float,
    ) -> MPPIConfig:
        return cls(
            n_samples=int(raw.get("n_samples", 512)),
            horizon=int(raw.get("horizon", 40)),
            mppi_dt=float(raw.get("mppi_dt", 0.02)),
            lam=float(raw.get("lam", 0.6)),
            sigma=float(raw.get("sigma", 0.8)),
            tau_max=float(tau_max),
            sim_dt=float(sim_dt),
            sigma_hold=float(raw.get("sigma_hold", 0.0)),
            hold_band=float(raw.get("hold_band", 0.5)),
        )


def softmax_weights(costs: Array, lam: float) -> Array:
    costs = np.asarray(costs, dtype=float)
    finite = np.isfinite(costs)
    if not np.any(finite):
        return np.full(costs.shape, 1.0 / max(costs.size, 1))
    fill = float(np.max(costs[finite])) + 1.0e6
    safe = np.where(finite, costs, fill)
    shifted = safe - float(np.min(safe))
    temperature = max(float(lam), 1e-12)
    weights = np.exp(-shifted / temperature)
    weights = np.where(finite, weights, 0.0)
    total = float(np.sum(weights))
    if not np.isfinite(total) or total <= 0.0:
        return np.full(costs.shape, 1.0 / costs.size)
    return weights / total


def expand_piecewise(controls: Array, substeps: int) -> Array:
    """Repeat each MPPI-rate command ``substeps`` times along the last axis."""
    u = np.asarray(controls, dtype=float)
    if u.ndim != 2:
        raise ValueError(f"expected (N, H) controls, got {u.shape}")
    if substeps < 1:
        raise ValueError("substeps must be >= 1")
    return np.repeat(u, int(substeps), axis=1)


def build_sim_controls(committed: Array, sampled: Array, substeps: int) -> Array:
    """Sim-rate u: identical delay prefix, then piecewise-constant samples.

    ``committed``: (D,) next applied torques. ``sampled``: (N, H) MPPI commands.
    """
    tail = expand_piecewise(sampled, substeps)
    prefix = np.asarray(committed, dtype=float).reshape(-1)
    if prefix.size == 0:
        return tail
    n = tail.shape[0]
    head = np.broadcast_to(prefix, (n, prefix.size)).copy()
    return np.concatenate((head, tail), axis=1)


class MPPI:
    """Receding-horizon MPPI. ``U`` is the mean sequence at the MPPI rate."""

    def __init__(
        self,
        dynamics: AcrobatDynamics,
        config: MPPIConfig,
        cost: CostFn,
        rng: np.random.Generator | None = None,
        *,
        seed: int | None = None,
        device_eval: Any | None = None,
    ) -> None:
        self.dynamics = dynamics
        self.config = config
        self.cost = cost
        self.device_eval = device_eval
        self.rng = rng if rng is not None else np.random.default_rng(seed)
        self.U = np.zeros(config.horizon, dtype=float)
        self.last_weights = np.ones(config.n_samples) / config.n_samples
        self.last_costs = np.zeros(config.n_samples)
        self.last_u_sim: Array | None = None

    def reset(self) -> None:
        self.U[:] = 0.0

    def command(self, x: Array, committed: Array) -> float:
        cfg = self.config
        n, h = cfg.n_samples, cfg.horizon
        x = np.asarray(x, dtype=float)
        sigma = cfg.sigma
        if cfg.sigma_hold > 0.0 and abs(float(wrap_pi(x[0] - np.pi))) < cfg.hold_band:
            sigma = cfg.sigma_hold
            self.U *= 0.6
        noise = self.rng.normal(0.0, sigma, size=(n, h))
        sampled = np.clip(self.U[None, :] + noise, -cfg.tau_max, cfg.tau_max)
        u_sim = build_sim_controls(committed, sampled, cfg.substeps)
        self.last_u_sim = u_sim
        if self.device_eval is not None:
            costs = np.asarray(self.device_eval.costs(x, u_sim, cfg.sim_dt), dtype=float).reshape(-1)
            if costs.shape != (n,):
                raise ValueError(f"device costs shape {costs.shape} != ({n},)")
        else:
            costs = self.sequence_costs(x, u_sim)
        weights = softmax_weights(costs, cfg.lam)
        self.last_costs = costs
        self.last_weights = weights
        self.U = np.clip(weights @ sampled, -cfg.tau_max, cfg.tau_max)
        u0 = float(self.U[0])
        self.U = np.concatenate((self.U[1:], self.U[-1:]))
        return u0

    def sequence_costs(self, x: Array, u_sim: Array) -> Array:
        """Cost of each sim-rate control sequence on the nominal model (inf if a rollout blows up)."""
        return rollout_costs(self.dynamics, self.cost, x, u_sim, self.config.sim_dt)


def rollout_costs(dynamics: AcrobatDynamics, cost: CostFn, x: Array, u_sim: Array, sim_dt: float) -> Array:
    n = u_sim.shape[0]
    x0 = np.broadcast_to(np.asarray(x, dtype=float), (n, 4)).copy()
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        traj = dynamics.rollout(x0, u_sim, sim_dt, method="semi_implicit", command=True)
    speed = np.linalg.norm(traj[..., 2:], axis=-1)
    exploding = ~np.isfinite(speed) | (speed > 80.0)
    if np.any(exploding):
        traj = traj.copy()
        traj[np.any(exploding, axis=1)] = np.nan
    finite_traj = np.all(np.isfinite(traj), axis=(1, 2))
    costs = np.full(n, np.inf)
    if np.any(finite_traj):
        costs[finite_traj] = np.asarray(cost(traj[finite_traj], u_sim[finite_traj]), dtype=float)
    return costs


class RobustMPPI(MPPI):
    """R: every sampled sequence is rolled out under each model of a fixed ensemble and scored
    by its mean cost (paired ensemble, as in EMPPI / DuSt-MPC). Same noise for all models.

    ``config.n_samples`` is the number of control sequences per step; the rollout count is
    ``n_samples * len(ensemble)`` (96 x 8 = 768 matches N's compute).
    """

    def __init__(self, ensemble: list[AcrobatDynamics], config: MPPIConfig, cost: CostFn,
                 rng: np.random.Generator | None = None, *, seed: int | None = None) -> None:
        if not ensemble:
            raise ValueError("ensemble must not be empty")
        super().__init__(ensemble[0], config, cost, rng, seed=seed)
        self.ensemble = list(ensemble)
        self.last_member_costs = np.zeros((len(self.ensemble), config.n_samples))

    def sequence_costs(self, x: Array, u_sim: Array) -> Array:
        per = np.stack([rollout_costs(d, self.cost, x, u_sim, self.config.sim_dt) for d in self.ensemble])
        self.last_member_costs = per
        return per.mean(axis=0)  # inf if any model blows up
