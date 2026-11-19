"""Energy-based swing-up baseline (E), collocated form after Spong (1995).

On this robot the motor turns link 2 from the chassis and link 2 is nearly balanced on the
elbow, so pumping *total* energy (u ∝ (E_up − E)·w_m) only spins link 2 and friction eats it.
The shoulder swing is pumped instead by moving link 2 in step with the shoulder speed, with
an amplitude set by the energy still missing:

    s      = clip(g·(E_up + m − E) / ΔE, −1, 1),  ΔE = E_up − E_hang
    q2_ref = A·s·(2/π)·atan(q̇1 / v0)
    u      = k_p·(q2_ref − wrap(q2)) − k_d·q̇2,    clipped to ±u_max

g > 1 keeps full pumping until close to the target. The margin m is needed because link 2's
own motion counts as energy; without it the shoulder stops about 20° short of the top. With
``margin_fade_deg`` > 0 the margin fades out linearly as the shoulder comes within that angle
of upright, so the arm arrives slowly enough for the catch instead of swinging over the top.
With ``align_fade_deg`` > 0 the link-2 swing (q2_ref) fades out the same way, so link 2 is
straight when the shoulder reaches the top (the catch needs link 2 within ~25° of straight). Spinning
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
    # Defaults retuned 19 Nov 2026 on the model with the measured drive (k = 0.0028, torque-speed
    # table): planar sweeps (288 + 216 settings x 3-4 seeds), then a MuJoCo sweep around the best
    # (54 settings x 6 seeds), judged on reaching the top on today's robot first and holding it with
    # a 300 g tip second (shared LQR catch unchanged). MuJoCo, 10 seeds: today 10/10 reached
    # (7.2 s); 300 g held to the end 10/10; 200 g only 1/10 (tuned for 300 g).
    # Previous (18 Nov, old model): margin 0.7 J, no margin fade, align fade 90 deg, k_d 0.05, u_max 1.
    amplitude: float = 2.0     # rad, largest link-2 reference angle
    v0: float = 0.3            # rad/s, shoulder speed where atan reaches half its range
    k_p: float = 3.0           # N·m/rad
    k_d: float = 0.15          # N·m·s/rad
    energy_gain: float = 10.0  # g: >1 keeps full pumping until close to the upright energy
    energy_margin: float = 0.55  # m, J above E_up (link 2's own motion counts as energy)
    margin_fade_deg: float = 90.0  # fade m to 0 within this shoulder angle of upright (0 = off)
    align_fade_deg: float = 45.0   # fade the link-2 swing to 0 within this angle of upright (0 = off)
    phase: float = 1.0         # +1 pumps; −1 damps the swing on this robot
    u_max: float = 2.87        # N·m, command clip = the drive's 1024-count cap (the torque-speed limit applies after this)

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
        margin = self.config.energy_margin
        fade = self.config.margin_fade_deg
        if fade > 0.0:
            off_top = abs(float(wrap_pi(x[0] - np.pi)))
            margin *= min(1.0, off_top / np.radians(fade))
        return self.e_up + margin - float(self.dynamics.energy(x[:2], x[2:]))

    def scale(self, x: Array) -> float:
        g = self.config.energy_gain
        return float(np.clip(g * self.energy_deficit(x) / (self.e_up - self.e_hang), -1.0, 1.0))

    def reference(self, x: Array) -> float:
        """Link-2 relative angle reference q2_ref (rad)."""
        cfg = self.config
        x = np.asarray(x, dtype=float)
        ref = cfg.phase * cfg.amplitude * self.scale(x) * (2.0 / np.pi) * float(np.arctan(x[2] / cfg.v0))
        if cfg.align_fade_deg > 0.0:
            ref *= min(1.0, abs(float(wrap_pi(x[0] - np.pi))) / np.radians(cfg.align_fade_deg))
        return ref

    def command(self, x: Array) -> float:
        cfg = self.config
        x = np.asarray(x, dtype=float)
        u = cfg.k_p * (self.reference(x) - float(wrap_pi(x[1]))) - cfg.k_d * float(x[3])
        return float(np.clip(u, -cfg.u_max, cfg.u_max))
