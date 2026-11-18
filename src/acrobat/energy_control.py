"""Energy-based swing-up baseline (E), collocated form after Spong (1995).

On this robot the motor turns link 2 from the chassis and link 2 is nearly balanced on the
elbow, so pumping *total* energy (u ∝ (E_up − E)·w_m) only spins link 2 and friction eats it.
The shoulder swing is pumped instead by moving link 2 in step with the shoulder speed, with
an amplitude set by the energy still missing:

    s      = clip(g·(E_up + m − E) / ΔE, −1, 1),  ΔE = E_up − E_hang
    q2_ref = A·s·(2/π)·atan(q̇1 / v0)
    u      = k_p·(q2_ref − wrap(q2)) − k_d·q̇2,    clipped to ±u_max

g > 1 keeps full pumping until close to the target. The margin m is needed because link 2's
own motion counts as energy; without it the shoulder stops about 20° short of the top. Spinning
link 2 against the elbow friction can also pump (the friction drags link 1 along), but it was
weaker in simulation (shoulder ~120° after 20 s) and is not used. Balancing at the top is left
to ``acrobat.balance``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import numpy as np

from acrobat.dynamics import AcrobatDynamics
from acrobat.mppi_cost import wrap_pi

Array = np.ndarray


@dataclass(frozen=True)
class EnergyConfig:
    # Defaults tuned 18 Nov 2026 on the identified plant (planar, delay + voltage limit):
    # reaches the top in 10-11 s from hanging.
    amplitude: float = 2.0     # A, rad: largest link-2 reference angle
    v0: float = 0.3            # rad/s: shoulder speed where atan reaches half its range
    k_p: float = 3.0           # N·m/rad
    k_d: float = 0.05          # N·m·s/rad
    energy_gain: float = 10.0  # g
    energy_margin: float = 2.0 # m, J above E_up
    phase: float = 1.0         # +1 pumps; −1 damps the swing on this robot
    u_max: float = 1.0         # N·m, command clip (the drive's voltage limit applies after this)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> EnergyConfig:
        fields = cls.__dataclass_fields__
        return cls(**{k: float(v) for k, v in raw.items() if k in fields})


class EnergySwingUp:
    """Stateless law; ``command(x)`` returns the drive torque command."""

    def __init__(self, dynamics: AcrobatDynamics, config: EnergyConfig | None = None) -> None:
        self.dynamics = dynamics
        self.config = config if config is not None else EnergyConfig()
        self.e_up = float(dynamics.potential(np.array([np.pi, 0.0])))
        self.e_hang = float(dynamics.potential(np.zeros(2)))

    def energy_deficit(self, x: Array) -> float:
        """E_up + margin − E (J)."""
        x = np.asarray(x, dtype=float)
        return self.e_up + self.config.energy_margin - float(self.dynamics.energy(x[:2], x[2:]))

    def scale(self, x: Array) -> float:
        g = self.config.energy_gain
        return float(np.clip(g * self.energy_deficit(x) / (self.e_up - self.e_hang), -1.0, 1.0))

    def reference(self, x: Array) -> float:
        """Link-2 relative angle reference q2_ref (rad)."""
        cfg = self.config
        x = np.asarray(x, dtype=float)
        return cfg.phase * cfg.amplitude * self.scale(x) * (2.0 / np.pi) * float(np.arctan(x[2] / cfg.v0))

    def command(self, x: Array) -> float:
        cfg = self.config
        x = np.asarray(x, dtype=float)
        u = cfg.k_p * (self.reference(x) - float(wrap_pi(x[1]))) - cfg.k_d * float(x[3])
        return float(np.clip(u, -cfg.u_max, cfg.u_max))
