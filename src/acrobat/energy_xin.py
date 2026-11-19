"""Energy-based swing-up and balance for the remotely driven Acrobot (baseline X), after

  [X05] Xin, Kaneda, Yamasaki, Omasa, "Theoretical and experimental results of energy based
        swinging up control for a remotely driven Acrobot", IFAC World Congress 2005.
  [X12] Xin, Yamasaki, "Energy-based swing-up control for a remotely driven acrobot:
        theoretical and experimental results", IEEE TCST 20(4):1048-1056, 2012.

Their robot has the same drive as ours: a motor on the base turns link 2 through a 1:1 belt,
so the torque acts on link 2's *absolute* angle. With absolute angles from upright,
θ1 = q1 − π and θ2 = q1 + q2 − π (wrapped), and

    α1 = m1·lc1² + m2·l1² + J1,  α2 = m2·lc2² + J2 (+ rotor),  α3 = m2·l1·lc2,
    β1 = (m1·lc1 + m2·l1)·g,     β2 = m2·lc2·g,
    E  = ½·θ̇ᵀMθθ̇ + β1·(cos θ1 − 1) + β2·(cos θ2 − 1)      (0 at upright),

the swing-up law ([X05] eq. 17 = [X12] eq. 19, from V = ½(E − Er)² + ½kD·θ̇2² + ½kP·θ2²) is

    Δ = α1·α2 − α3²·cos²(θ2 − θ1)
    Ξ = −α1·α3·θ̇1²·sin(θ2 − θ1) − ½α3²·θ̇2²·sin(2(θ2 − θ1)) − α3·β1·sin θ1·cos(θ2 − θ1) + α1·β2·sin θ2
    τ = −[(kV·θ̇2 + kP·θ2)·Δ + kD·Ξ] / [(E − Er)·Δ + α1·kD]

with kD > α2·(2(β1 + β2) + Er) (no singular point) and kP > β2·max_{z∈[π,2π]} η(z),
η(z) = (β2(cos z − 1) − 2β1 − Er)·sin z / z (link 2 converges to upright), kV > 0.

Practical choices taken from [X12] (their experiment), scaled to this robot:
- gains as multiples of the bounds: kD = 2 / 1.6478 ≈ 1.21×, kP = 25 / 8.6064 ≈ 2.90×, kV = kP;
- Er > 0 against unmodelled friction: 0.5 J = 3.3 % of the energy gap 2(β1 + β2) worked
  (0.5–1.0 J, i.e. 3.3–6.5 %);
- balance: LQR on the upright linearization in θ coordinates ([X12] eq. 27), Q = I, R = 1,
  switched on when xᵀWx < γ, W = diag(1, 1, 0.1, 0.1), γ = 0.2 ([X12] eq. 29, 33).

Differences forced by this robot and simulator (not in the papers): the drive's torque limit
(~0.97 N·m at standstill, falling with speed) clips the command; friction and the 4 ms delay act
on the plant; the law runs at 250 Hz on the true state (they used 1 ms and filtered velocity);
the balance controller hands back to swing-up if the shoulder leaves ±15° (they did not need to).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import numpy as np

from acrobat.dynamics import AcrobatDynamics
from acrobat.mppi_cost import wrap_pi

Array = np.ndarray
# [X12] experiment: kD = 2 for kD > 1.6478, kP = 25 for kP > 8.6064, kV = 25, Er = 0.5 J of 15.287 J.
X12_KD_MARGIN = 2.0 / 1.6478
X12_KP_MARGIN = 25.0 / 8.6064
X12_KV_OVER_KP = 1.0
X12_ER_FRACTION = 0.5 / 15.287
# [X05] simulation: kD = 1.8 for kD > 1.57, kP = 9.7 for kP > 7.97, kV = 6.0, Er = 0.
X05_KD_MARGIN = 1.8 / 1.57
X05_KP_MARGIN = 9.7 / 7.97
X05_KV_OVER_KP = 6.0 / 9.7


def model_constants(dyn: AcrobatDynamics) -> tuple[float, float, float, float, float]:
    """(α1, α2, α3, β1, β2) of [X12] from the planar model; rotor inertia rides on θ2."""
    if dyn.drive != "remote" or abs(dyn.belt_ratio - 1.0) > 1e-12:
        raise ValueError("the Xin et al. law is for a remotely driven acrobot with a 1:1 belt")
    a1 = dyn.izz1 + dyn.m1 * dyn.lc1**2 + dyn.m2 * dyn.l1**2
    a2 = dyn.izz2 + dyn.m2 * dyn.lc2**2 + dyn.rotor_inertia
    a3 = dyn.m2 * dyn.l1 * dyn.lc2
    b1 = (dyn.m1 * dyn.lc1 + dyn.m2 * dyn.l1) * dyn.g
    b2 = dyn.m2 * dyn.lc2 * dyn.g
    return a1, a2, a3, b1, b2


def gain_bounds(p: tuple[float, float, float, float, float], e_r: float, n: int = 200001) -> tuple[float, float]:
    """(kD_min, kP_min): [X12] eq. 18 and 23-24."""
    a1, a2, a3, b1, b2 = p
    z = np.linspace(np.pi, 2.0 * np.pi, n)[1:]
    eta = (b2 * (np.cos(z) - 1.0) - 2.0 * b1 - e_r) * np.sin(z) / z
    return a2 * (2.0 * (b1 + b2) + e_r), b2 * float(np.max(eta))


def upright_linearization(p: tuple[float, float, float, float, float]) -> tuple[Array, Array]:
    """[X12] eq. 27: ẋ = A·x + N·τ with x = (θ1, θ2, θ̇1, θ̇2)."""
    a1, a2, a3, b1, b2 = p
    d = a1 * a2 - a3**2
    a = np.array([[0, 0, 1, 0], [0, 0, 0, 1], [a2 * b1 / d, -a3 * b2 / d, 0, 0], [-a3 * b1 / d, a1 * b2 / d, 0, 0]], dtype=float)
    n = np.array([0.0, 0.0, -a3 / d, a1 / d])
    return a, n


def lqr_continuous(a: Array, b: Array, q: Array, r: float) -> Array:
    """K with u = −K·x for ẋ = A·x + b·u (as MATLAB ``lqr``), via the Hamiltonian's stable subspace."""
    b = b.reshape(-1, 1)
    n = a.shape[0]
    h = np.block([[a, -(b @ b.T) / r], [-q, -a.T]])
    w, v = np.linalg.eig(h)
    stable = v[:, w.real < 0]
    p = np.real(stable[n:, :] @ np.linalg.inv(stable[:n, :]))
    return (b.T @ p / r).ravel()


@dataclass(frozen=True)
class XinConfig:
    e_r: float | None = None        # J; None: X12_ER_FRACTION × 2(β1 + β2)
    er_fraction: float = X12_ER_FRACTION
    kd_margin: float = X12_KD_MARGIN
    kp_margin: float = X12_KP_MARGIN
    kv_over_kp: float = X12_KV_OVER_KP
    k_d: float | None = None        # explicit gains override the margins
    k_p: float | None = None
    k_v: float | None = None
    u_max: float = 10.0             # N·m, command clip only (the drive limit applies after this)
    # balance ([X12] eq. 28-33)
    lqr_q: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)
    lqr_r: float = 1.0
    switch_w: tuple[float, float, float, float] = (1.0, 1.0, 0.1, 0.1)
    switch_gamma: float = 0.2
    exit_q1_deg: float = 15.0       # not in the papers: hand back to swing-up after a fall

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> XinConfig:
        fields = cls.__dataclass_fields__
        out: dict[str, Any] = {}
        for k, v in raw.items():
            if k not in fields:
                continue
            out[k] = tuple(float(x) for x in v) if k in ("lqr_q", "switch_w") else (None if v is None else float(v))
        return cls(**out)


def absolute_from_upright(x: Array) -> Array:
    """(θ1, θ2, θ̇1, θ̇2) from our state (q1, q2, q̇1, q̇2), q1 = 0 hanging."""
    x = np.asarray(x, dtype=float)
    return np.array([wrap_pi(x[0] - np.pi), wrap_pi(x[0] + x[1] - np.pi), x[2], x[2] + x[3]])


class XinEnergySwingUp:
    """Swing-up law ([X12] eq. 19) with the [X12] LQR balance and switching rule."""

    def __init__(self, dynamics: AcrobatDynamics, config: XinConfig | None = None) -> None:
        self.dynamics = dynamics
        self.config = cfg = config if config is not None else XinConfig()
        self.p = model_constants(dynamics)
        a1, a2, a3, b1, b2 = self.p
        self.e_r = cfg.e_r if cfg.e_r is not None else cfg.er_fraction * 2.0 * (b1 + b2)
        kd_min, kp_min = gain_bounds(self.p, self.e_r)
        self.k_d = cfg.k_d if cfg.k_d is not None else cfg.kd_margin * kd_min
        self.k_p = cfg.k_p if cfg.k_p is not None else cfg.kp_margin * kp_min
        self.k_v = cfg.k_v if cfg.k_v is not None else cfg.kv_over_kp * self.k_p
        self.bounds = {"k_d_min": kd_min, "k_p_min": kp_min}
        if self.k_d <= kd_min or self.k_p <= kp_min or self.k_v <= 0.0:
            raise ValueError(f"gains violate the paper's conditions: kD {self.k_d} (> {kd_min}), kP {self.k_p} (> {kp_min}), kV {self.k_v} (> 0)")
        a, n = upright_linearization(self.p)
        self.F = lqr_continuous(a, n, np.diag(cfg.lqr_q), cfg.lqr_r)
        self.W = np.diag(cfg.switch_w)
        self.balancing = False

    def reset(self) -> None:
        self.balancing = False

    # --- swing-up -----------------------------------------------------------------
    def energy(self, x: Array) -> float:
        a1, a2, a3, b1, b2 = self.p
        th1, th2, w1, w2 = absolute_from_upright(x)
        kin = 0.5 * (a1 * w1**2 + 2.0 * a3 * np.cos(th2 - th1) * w1 * w2 + a2 * w2**2)
        return float(kin + b1 * (np.cos(th1) - 1.0) + b2 * (np.cos(th2) - 1.0))

    def lyapunov(self, x: Array) -> float:
        th = absolute_from_upright(x)
        return float(0.5 * (self.energy(x) - self.e_r) ** 2 + 0.5 * self.k_d * th[3] ** 2 + 0.5 * self.k_p * th[1] ** 2)

    def swing_up(self, x: Array) -> float:
        a1, a2, a3, b1, b2 = self.p
        th1, th2, w1, w2 = absolute_from_upright(x)
        d = th2 - th1
        delta = a1 * a2 - a3**2 * np.cos(d) ** 2
        xi = (-a1 * a3 * w1**2 * np.sin(d) - 0.5 * a3**2 * w2**2 * np.sin(2.0 * d)
              - a3 * b1 * np.sin(th1) * np.cos(d) + a1 * b2 * np.sin(th2))
        u = -((self.k_v * w2 + self.k_p * th2) * delta + self.k_d * xi) / ((self.energy(x) - self.e_r) * delta + a1 * self.k_d)
        return float(np.clip(u, -self.config.u_max, self.config.u_max))

    # --- balance -----------------------------------------------------------------
    def update_mode(self, x: Array) -> bool:
        th = absolute_from_upright(x)
        if not self.balancing:
            self.balancing = bool(th @ self.W @ th < self.config.switch_gamma)
        elif abs(th[0]) > np.radians(self.config.exit_q1_deg):
            self.balancing = False
        return self.balancing

    def balance(self, x: Array) -> float:
        return float(np.clip(-self.F @ absolute_from_upright(x), -self.config.u_max, self.config.u_max))

    def command(self, x: Array) -> float:
        return self.balance(x) if self.update_mode(x) else self.swing_up(x)
