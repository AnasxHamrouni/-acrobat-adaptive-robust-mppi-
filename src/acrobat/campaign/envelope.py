"""Conservative cumulative predicted-travel envelope (no CAN)."""

from __future__ import annotations

from dataclasses import dataclass, field

from acrobat.exceptions import SafetyError


@dataclass
class TravelEnvelope:
    """Track planned |0xA8| travel against an operator-set ceiling.

    Conservative: every packed incremental command counts ``abs(delta)`` even
    if a later ``0x81`` interrupts the move. Net displacement is not used.
    """

    max_travel_deg: float
    predicted_travel_deg: float = 0.0
    commands: list[float] = field(default_factory=list)

    def remaining_deg(self) -> float:
        return float(self.max_travel_deg) - float(self.predicted_travel_deg)

    def can_accept(self, delta_deg: float) -> bool:
        return (self.predicted_travel_deg + abs(float(delta_deg))) <= (
            self.max_travel_deg + 1e-9
        )

    def consume(self, delta_deg: float) -> None:
        magnitude = abs(float(delta_deg))
        if not self.can_accept(magnitude):
            raise SafetyError(
                f"Predicted cumulative |travel| "
                f"{self.predicted_travel_deg + magnitude:.4f} deg would exceed "
                f"--max-travel-deg {self.max_travel_deg:.4f} deg"
            )
        self.predicted_travel_deg += magnitude
        self.commands.append(float(delta_deg))

    def preview_total(self, deltas: list[float]) -> float:
        return self.predicted_travel_deg + sum(abs(float(d)) for d in deltas)


def predicted_motion_duration_s(delta_deg: float, speed_dps: float) -> float:
    """Wall-clock estimate for one 0xA8 at commanded speed (plus 0.5 s margin)."""

    speed = float(speed_dps)
    if speed <= 0:
        raise SafetyError("command speed must be positive")
    return abs(float(delta_deg)) / speed + 0.5
