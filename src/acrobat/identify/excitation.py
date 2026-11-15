"""Multi-sine references for a later fit, and a separate current waveform.

Position files are incremental ``0xA8`` commands. Their peak excursion stays
inside the travel cap (default 30°). Current files are integer ``iqControl``
values for ``0xA1`` and are not played unless a torque-probe summary on this
arm has verdict ``iq_feedback_present``.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from acrobat.exceptions import SafetyError
from acrobat.protocol import TORQUE_PROBE_MAX_ABS_IQ

DEFAULT_TRAVEL_CAP_DEG = 30.0
DEFAULT_MAX_SPEED_DPS = 2.0
DEFAULT_MIN_SPEED_DPS = 2.0
DEFAULT_MAX_STEP_DEG = 1.0
DEFAULT_DT_S = 0.05
DEFAULT_DURATION_S = 40.0
DEFAULT_IQ_AMPLITUDE = 8

# Incommensurate-ish sets so the holdout is not a copy of the fit.
FIT_FREQ_HZ = (0.04, 0.07, 0.11, 0.16)
HOLDOUT_FREQ_HZ = (0.05, 0.09, 0.14, 0.19)
FIT_PHASE_RAD = (0.0, 0.6, 1.4, 2.2)
HOLDOUT_PHASE_RAD = (0.3, 1.1, 1.9, 2.6)


@dataclass(frozen=True)
class PositionReference:
    t_s: np.ndarray
    cmd_delta_deg: np.ndarray
    cmd_speed_dps: np.ndarray
    freqs_hz: tuple[float, ...]

    @property
    def position_deg(self) -> np.ndarray:
        return np.cumsum(self.cmd_delta_deg)


@dataclass(frozen=True)
class CurrentReference:
    t_s: np.ndarray
    iq_cmd: np.ndarray
    freqs_hz: tuple[float, ...]


def make_position_reference(
    *,
    freqs_hz: tuple[float, ...] = FIT_FREQ_HZ,
    phases_rad: tuple[float, ...] = FIT_PHASE_RAD,
    duration_s: float = DEFAULT_DURATION_S,
    dt_s: float = DEFAULT_DT_S,
    travel_cap_deg: float = DEFAULT_TRAVEL_CAP_DEG,
    max_speed_dps: float = DEFAULT_MAX_SPEED_DPS,
    max_step_deg: float = DEFAULT_MAX_STEP_DEG,
) -> PositionReference:
    """Summed sines, scaled so peak angle, rate, and each increment stay in cap."""

    _check_sines(freqs_hz, phases_rad)
    if (
        travel_cap_deg <= 0.0
        or max_speed_dps <= 0.0
        or max_step_deg <= 0.0
        or dt_s <= 0.0
        or duration_s <= 0.0
    ):
        raise SafetyError("duration, dt, travel cap, step cap, and speed cap must be positive")
    t = np.arange(0.0, duration_s + 0.5 * dt_s, dt_s)
    rel, raw_rate = _two_sided(t, freqs_hz, phases_rad)
    peak = float(np.max(np.abs(rel)))
    peak_rate = float(np.max(np.abs(raw_rate)))
    if peak <= 0.0 or peak_rate <= 0.0:
        raise SafetyError("sine sum is identically zero")
    scale = min(travel_cap_deg / peak, max_speed_dps / peak_rate)
    position = scale * rel
    peak_rel = float(np.max(np.abs(position)))
    if peak_rel > travel_cap_deg:
        position *= travel_cap_deg / peak_rel
    delta = np.zeros_like(position)
    delta[1:] = np.diff(position)
    peak_step = float(np.max(np.abs(delta)))
    if peak_step > max_step_deg:
        position *= max_step_deg / peak_step
        delta = np.zeros_like(position)
        delta[1:] = np.diff(position)
    speed = np.full(t.shape, float(max_speed_dps))
    ref = PositionReference(
        t_s=t,
        cmd_delta_deg=delta,
        cmd_speed_dps=speed,
        freqs_hz=tuple(float(f) for f in freqs_hz),
    )
    validate_position_reference(
        ref,
        travel_cap_deg=travel_cap_deg,
        min_speed_dps=min(DEFAULT_MIN_SPEED_DPS, max_speed_dps),
        max_speed_dps=max_speed_dps,
        max_step_deg=max_step_deg,
    )
    return ref


def make_current_reference(
    *,
    freqs_hz: tuple[float, ...] = FIT_FREQ_HZ,
    phases_rad: tuple[float, ...] = FIT_PHASE_RAD,
    duration_s: float = DEFAULT_DURATION_S,
    dt_s: float = DEFAULT_DT_S,
    iq_amplitude: int = DEFAULT_IQ_AMPLITUDE,
) -> CurrentReference:
    """Small multi-sine in integer iqControl. Both signs. Capped at the probe cap."""

    _check_sines(freqs_hz, phases_rad)
    amplitude = int(iq_amplitude)
    if amplitude <= 0 or amplitude > TORQUE_PROBE_MAX_ABS_IQ:
        raise SafetyError(
            f"iq amplitude must be in 1..{TORQUE_PROBE_MAX_ABS_IQ}, got {amplitude}"
        )
    t = np.arange(0.0, duration_s + 0.5 * dt_s, dt_s)
    rel, _rate = _two_sided(t, freqs_hz, phases_rad)
    peak = float(np.max(np.abs(rel)))
    iq = np.rint(amplitude * rel / peak).astype(int)
    iq = np.clip(iq, -TORQUE_PROBE_MAX_ABS_IQ, TORQUE_PROBE_MAX_ABS_IQ)
    if not np.any(iq > 0) or not np.any(iq < 0):
        raise SafetyError(
            "current reference does not use both signs; lengthen the duration"
        )
    return CurrentReference(
        t_s=t,
        iq_cmd=iq,
        freqs_hz=tuple(float(f) for f in freqs_hz),
    )


def validate_position_reference(
    ref: PositionReference,
    *,
    travel_cap_deg: float,
    min_speed_dps: float,
    max_speed_dps: float,
    max_step_deg: float,
) -> None:
    """Refuse a position file that leaves the mounted-arm caps."""

    position = ref.position_deg
    peak = float(np.max(np.abs(position))) if position.size else 0.0
    if peak > travel_cap_deg + 1e-6:
        raise SafetyError(
            f"reference peak |angle| {peak:.3f}° exceeds travel cap {travel_cap_deg:.3f}°"
        )
    if np.any(np.abs(ref.cmd_delta_deg) > max_step_deg + 1e-9):
        raise SafetyError(
            f"a position increment exceeds the per-command cap {max_step_deg:.3f}°"
        )
    if np.any(ref.cmd_speed_dps < min_speed_dps - 1e-9) or np.any(
        ref.cmd_speed_dps > max_speed_dps + 1e-9
    ):
        raise SafetyError(
            f"command speed must stay in [{min_speed_dps:.3f}, {max_speed_dps:.3f}] deg/s"
        )
    if not np.any(position > 1e-6) or not np.any(position < -1e-6):
        raise SafetyError("reference must move in both directions")


def write_position_csv(path: Path, ref: PositionReference) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=("t_s", "cmd_delta_deg", "cmd_speed_dps")
        )
        writer.writeheader()
        for t, delta, speed in zip(ref.t_s, ref.cmd_delta_deg, ref.cmd_speed_dps, strict=True):
            writer.writerow(
                {
                    "t_s": f"{float(t):.4f}",
                    "cmd_delta_deg": f"{float(delta):.6f}",
                    "cmd_speed_dps": f"{float(speed):.4f}",
                }
            )
    return path


def write_current_csv(path: Path, ref: CurrentReference) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=("t_s", "iq_cmd"))
        writer.writeheader()
        for t, iq in zip(ref.t_s, ref.iq_cmd, strict=True):
            writer.writerow({"t_s": f"{float(t):.4f}", "iq_cmd": int(iq)})
    return path


def load_position_csv(path: Path) -> PositionReference:
    t_list: list[float] = []
    d_list: list[float] = []
    s_list: list[float] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        names = reader.fieldnames or []
        for column in ("t_s", "cmd_delta_deg", "cmd_speed_dps"):
            if column not in names:
                raise SafetyError(f"{path} missing {column}")
        for row in reader:
            t_list.append(float(row["t_s"]))
            d_list.append(float(row["cmd_delta_deg"]))
            s_list.append(float(row["cmd_speed_dps"]))
    if len(t_list) < 2:
        raise SafetyError(f"{path} needs at least two rows")
    return PositionReference(
        t_s=np.asarray(t_list, dtype=float),
        cmd_delta_deg=np.asarray(d_list, dtype=float),
        cmd_speed_dps=np.asarray(s_list, dtype=float),
        freqs_hz=(),
    )


def load_current_csv(path: Path) -> CurrentReference:
    t_list: list[float] = []
    iq_list: list[int] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        names = reader.fieldnames or []
        for column in ("t_s", "iq_cmd"):
            if column not in names:
                raise SafetyError(f"{path} missing {column}")
        for row in reader:
            t_list.append(float(row["t_s"]))
            iq_list.append(int(float(row["iq_cmd"])))
    if not t_list:
        raise SafetyError(f"{path} is empty")
    iq = np.asarray(iq_list, dtype=int)
    if np.any(np.abs(iq) > TORQUE_PROBE_MAX_ABS_IQ):
        raise SafetyError(
            f"{path} has |iqControl| above the probe cap {TORQUE_PROBE_MAX_ABS_IQ}"
        )
    return CurrentReference(t_s=np.asarray(t_list), iq_cmd=iq, freqs_hz=())


def write_reference_pair(
    out_dir: Path,
    *,
    duration_s: float = DEFAULT_DURATION_S,
    dt_s: float = DEFAULT_DT_S,
    travel_cap_deg: float = DEFAULT_TRAVEL_CAP_DEG,
    max_speed_dps: float = DEFAULT_MAX_SPEED_DPS,
) -> tuple[Path, Path]:
    """Write ``fit.csv`` and ``holdout.csv`` with different frequency sets."""

    fit = make_position_reference(
        freqs_hz=FIT_FREQ_HZ,
        phases_rad=FIT_PHASE_RAD,
        duration_s=duration_s,
        dt_s=dt_s,
        travel_cap_deg=travel_cap_deg,
        max_speed_dps=max_speed_dps,
    )
    holdout = make_position_reference(
        freqs_hz=HOLDOUT_FREQ_HZ,
        phases_rad=HOLDOUT_PHASE_RAD,
        duration_s=duration_s,
        dt_s=dt_s,
        travel_cap_deg=travel_cap_deg,
        max_speed_dps=max_speed_dps,
    )
    if fit.freqs_hz == holdout.freqs_hz:
        raise SafetyError("fit and holdout frequency sets must differ")
    fit_path = write_position_csv(Path(out_dir) / "fit.csv", fit)
    holdout_path = write_position_csv(Path(out_dir) / "holdout.csv", holdout)
    return fit_path, holdout_path


def write_iq_pair(
    out_dir: Path,
    *,
    duration_s: float = DEFAULT_DURATION_S,
    dt_s: float = DEFAULT_DT_S,
    iq_amplitude: int = DEFAULT_IQ_AMPLITUDE,
) -> tuple[Path, Path]:
    fit = make_current_reference(
        freqs_hz=FIT_FREQ_HZ,
        phases_rad=FIT_PHASE_RAD,
        duration_s=duration_s,
        dt_s=dt_s,
        iq_amplitude=iq_amplitude,
    )
    holdout = make_current_reference(
        freqs_hz=HOLDOUT_FREQ_HZ,
        phases_rad=HOLDOUT_PHASE_RAD,
        duration_s=duration_s,
        dt_s=dt_s,
        iq_amplitude=iq_amplitude,
    )
    fit_path = write_current_csv(Path(out_dir) / "fit_iq.csv", fit)
    holdout_path = write_current_csv(Path(out_dir) / "holdout_iq.csv", holdout)
    return fit_path, holdout_path


def _two_sided(
    t: np.ndarray,
    freqs_hz: tuple[float, ...],
    phases_rad: tuple[float, ...],
) -> tuple[np.ndarray, np.ndarray]:
    """Phase-shift the sum so the path leaves the start pose in both directions."""

    best: tuple[np.ndarray, np.ndarray] | None = None
    best_score = -1.0
    for step in range(36):
        extra = step * np.pi / 18.0
        shifted = tuple(float(phase) + extra for phase in phases_rad)
        raw, rate = _sum_sines(t, freqs_hz, shifted)
        relative = raw - raw[0]
        score = min(float(np.max(relative)), float(-np.min(relative)))
        if score > best_score:
            best_score = score
            best = (relative, rate)
    if best is None or best_score <= 1e-3:
        raise SafetyError(
            "reference stays on one side of the start pose; lengthen the duration"
        )
    return best


def _sum_sines(
    t: np.ndarray,
    freqs_hz: tuple[float, ...],
    phases_rad: tuple[float, ...],
) -> tuple[np.ndarray, np.ndarray]:
    position = np.zeros_like(t, dtype=float)
    rate = np.zeros_like(t, dtype=float)
    for freq, phase in zip(freqs_hz, phases_rad, strict=True):
        w = 2.0 * np.pi * float(freq)
        position += np.sin(w * t + phase)
        rate += w * np.cos(w * t + phase)
    return position, rate


def _check_sines(freqs_hz: tuple[float, ...], phases_rad: tuple[float, ...]) -> None:
    if not 3 <= len(freqs_hz) <= 5:
        raise SafetyError("use 3 to 5 frequencies")
    if len(phases_rad) != len(freqs_hz):
        raise SafetyError("each frequency needs one phase")
    if any(freq <= 0.0 for freq in freqs_hz):
        raise SafetyError("frequencies must be positive")
