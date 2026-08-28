"""Typed models for discovered characterization runs."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


EXPERIMENT_PREFIXES: tuple[str, ...] = (
    "health_check",
    "encoder_noise",
    "angle_read",
    "incremental_position",
    "actuator_characterize",
    "post_stop_drift",
    "travel_envelope",
    "step_response",
    "speed_agility",
    "reversal_cycle",
    "stop_response",
    "endurance_cycle",
    "motion_telemetry_loss",
    "extended_travel_speed_sweep",
    "extended_large_step_response",
    "extended_reversal_cycles",
    "extended_stop_response",
    "extended_moderate_endurance",
    "extended_multi_revolution_reversal",
    "telemetry_probe",
    "torque_probe",
    "backdrive_probe",
)


@dataclass(frozen=True)
class RunPaths:
    path: Path
    date: str
    name: str
    experiment: str
    summary_path: Path | None
    metadata_path: Path | None
    csv_path: Path | None
    config_path: Path | None


@dataclass
class RunRecord:
    """One experiment run loaded from disk (read-only)."""

    paths: RunPaths
    summary: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    csv_rows: list[dict[str, str]] = field(default_factory=list)
    parse_warnings: list[str] = field(default_factory=list)

    @property
    def experiment(self) -> str:
        return self.paths.experiment

    @property
    def dry_run(self) -> bool:
        if "dry_run" in self.summary:
            return bool(self.summary["dry_run"])
        return bool(self.metadata.get("dry_run", False))

    @property
    def ok(self) -> bool | None:
        if "ok" in self.summary:
            return bool(self.summary["ok"])
        return None
