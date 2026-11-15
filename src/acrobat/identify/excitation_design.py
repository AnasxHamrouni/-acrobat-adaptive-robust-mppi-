"""Multi-sine torque excitation for base-parameter identification, checked in simulation.

A trajectory is good for identification when the regressor built from it is well
conditioned (every base parameter visibly changes the torque balance). It is safe
when, on every simulated plant drawn from the uncertainty ranges, the shoulder stays
inside its cable travel and the torque stays below a cap.

The profile is an applied-torque reference u(t) in N·m: a sum of sines with Schroeder
phases and a raised-cosine fade in and out, so the arm starts and ends at rest.
Converting N·m to motor current counts needs the torque scale and is a hardware step.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np

from acrobat.dynamics import AcrobatDynamics
from acrobat.identify.regressor import DEFAULT_PARAMS, ALL_PARAMS, regressor_rows

FIT_FREQS_HZ: tuple[float, ...] = (0.35, 0.6, 0.95, 1.4, 2.1)
HOLDOUT_FREQS_HZ: tuple[float, ...] = (0.4, 0.75, 1.15, 1.7, 2.5)


@dataclass(frozen=True)
class TorqueProfile:
    t_s: np.ndarray
    tau_nm: np.ndarray
    freqs_hz: tuple[float, ...]
    phases_rad: tuple[float, ...]
    amplitude_nm: float


@dataclass(frozen=True)
class ExcitationCheck:
    max_abs_q1_rad: float
    max_abs_qd_rad_s: float
    max_abs_tau_nm: float
    condition_number: float
    plants_checked: int

    def as_dict(self) -> dict[str, float]:
        return {
            "max_abs_q1_rad": self.max_abs_q1_rad,
            "max_abs_qd_rad_s": self.max_abs_qd_rad_s,
            "max_abs_tau_nm": self.max_abs_tau_nm,
            "condition_number": self.condition_number,
            "plants_checked": float(self.plants_checked),
        }


def schroeder_phases(n: int) -> tuple[float, ...]:
    """Low-crest-factor phases for n equal-amplitude sines."""

    return tuple(float(-np.pi * k * (k - 1) / n) for k in range(1, n + 1))


def make_torque_profile(
    amplitude_nm: float,
    *,
    freqs_hz: Sequence[float] = FIT_FREQS_HZ,
    phases_rad: Sequence[float] | None = None,
    duration_s: float = 40.0,
    fade_s: float = 3.0,
    dt_s: float = 0.002,
) -> TorqueProfile:
    freqs = tuple(float(f) for f in freqs_hz)
    phases = tuple(phases_rad) if phases_rad is not None else schroeder_phases(len(freqs))
    if len(phases) != len(freqs) or not freqs:
        raise ValueError("need one phase per frequency")
    t = np.arange(0.0, duration_s + 0.5 * dt_s, dt_s)
    raw = sum(np.sin(2.0 * np.pi * f * t + p) for f, p in zip(freqs, phases, strict=True))
    raw = raw / np.max(np.abs(raw))
    window = np.ones_like(t)
    if fade_s > 0.0:
        rise = t < fade_s
        fall = t > duration_s - fade_s
        window[rise] = 0.5 * (1.0 - np.cos(np.pi * t[rise] / fade_s))
        window[fall] = 0.5 * (1.0 - np.cos(np.pi * (duration_s - t[fall]) / fade_s))
    return TorqueProfile(t, float(amplitude_nm) * raw * window, freqs, phases, float(amplitude_nm))


def simulate_profile(
    dyn: AcrobatDynamics,
    profile: TorqueProfile,
    *,
    x0: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """RK4 response to the commanded profile. Returns states (N, 4), accelerations (N, 2), commands (N,)."""

    dt = float(profile.t_s[1] - profile.t_s[0])
    x = np.zeros(4) if x0 is None else np.asarray(x0, dtype=float).copy()
    n = profile.t_s.shape[0]
    xs = np.empty((n, 4))
    qdds = np.empty((n, 2))
    for i in range(n):
        u = float(profile.tau_nm[i])
        xs[i] = x
        qdds[i] = dyn.accelerations(x[:2], x[2:], dyn.apply_input(u))
        x = dyn.step_rk4(x, dyn.apply_input(u), dt)
        if not np.all(np.isfinite(x)):
            xs[i + 1 :] = np.nan
            qdds[i + 1 :] = np.nan
            break
    return xs, qdds, profile.tau_nm.copy()


def check_profile(
    plants: Sequence[AcrobatDynamics],
    profile: TorqueProfile,
    *,
    params: Sequence[str] = DEFAULT_PARAMS,
    stride: int = 5,
) -> ExcitationCheck:
    """Worst case over ``plants`` of shoulder excursion and speed; condition number on the first plant."""

    worst_q1 = 0.0
    worst_qd = 0.0
    cond = float("nan")
    for i, dyn in enumerate(plants):
        xs, qdds, u = simulate_profile(dyn, profile)
        if not np.all(np.isfinite(xs)):
            return ExcitationCheck(float("inf"), float("inf"), float(np.max(np.abs(u))), float("inf"), i + 1)
        worst_q1 = max(worst_q1, float(np.max(np.abs(xs[:, 0]))))
        worst_qd = max(worst_qd, float(np.max(np.abs(xs[:, 2:]))))
        if i == 0:
            cond = regressor_condition(dyn, xs[::stride], qdds[::stride], u[::stride], params=params)
    return ExcitationCheck(worst_q1, worst_qd, float(np.max(np.abs(profile.tau_nm))), cond, len(plants))


def regressor_condition(
    dyn: AcrobatDynamics,
    xs: np.ndarray,
    qdds: np.ndarray,
    u: np.ndarray,
    *,
    params: Sequence[str] = DEFAULT_PARAMS,
    scale_param: str = "p5",
) -> float:
    """Condition number of the column-normalized regressor for ``params``.

    The equations are homogeneous, so the true parameter vector is a null direction
    of the full regressor; ``scale_param`` is held fixed (removed) as in the fit.
    """

    full = regressor_rows(xs[:, :2], xs[:, 2:], qdds, u, eps=dyn.coulomb_eps)
    cols = [ALL_PARAMS.index(name) for name in params if name != scale_param]
    a = np.vstack([full[:, 0, cols], full[:, 1, cols]])
    scale = np.linalg.norm(a, axis=0)
    scale[scale == 0.0] = 1.0
    return float(np.linalg.cond(a / scale))


def design_excitation(
    plants: Sequence[AcrobatDynamics],
    *,
    shoulder_limit_rad: float,
    tau_cap_nm: float,
    speed_cap_rad_s: float = 12.0,
    freqs_hz: Sequence[float] = FIT_FREQS_HZ,
    duration_s: float = 40.0,
    phase_trials: int = 6,
    seed: int = 0,
    params: Sequence[str] = DEFAULT_PARAMS,
) -> tuple[TorqueProfile, ExcitationCheck]:
    """Largest safe amplitude per phase set (bisection), then the best-conditioned phase set.

    Safe means: on every plant the shoulder stays within ``shoulder_limit_rad`` of hanging,
    both joint speeds stay below ``speed_cap_rad_s``, and |torque| stays below ``tau_cap_nm``.
    """

    rng = np.random.default_rng(seed)
    candidates = [schroeder_phases(len(freqs_hz))]
    candidates += [tuple(rng.uniform(0.0, 2.0 * np.pi, len(freqs_hz))) for _ in range(phase_trials - 1)]
    best: tuple[TorqueProfile, ExcitationCheck] | None = None
    for phases in candidates:
        lo, hi = 0.0, float(tau_cap_nm)
        chosen: tuple[TorqueProfile, ExcitationCheck] | None = None
        for step in range(10):
            amp = hi if step == 0 else 0.5 * (lo + hi)
            prof = make_torque_profile(amp, freqs_hz=freqs_hz, phases_rad=phases, duration_s=duration_s)
            chk = check_profile(plants, prof, params=params)
            if (
                chk.max_abs_q1_rad <= shoulder_limit_rad
                and chk.max_abs_tau_nm <= tau_cap_nm
                and chk.max_abs_qd_rad_s <= speed_cap_rad_s
            ):
                chosen = (prof, chk)
                lo = amp
            else:
                hi = amp
            if hi - lo < 0.02 * tau_cap_nm:
                break
        if chosen is None:
            continue
        if best is None or chosen[1].condition_number < best[1].condition_number:
            best = chosen
    if best is None:
        raise ValueError("no amplitude satisfies the shoulder, speed and torque limits")
    return best


def write_profile_csv(path: Path, profile: TorqueProfile, *, decimate: int = 5) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("t_s", "tau_nm"))
        for t, tau in zip(profile.t_s[::decimate], profile.tau_nm[::decimate], strict=True):
            writer.writerow((f"{t:.4f}", f"{tau:.5f}"))
    return path
