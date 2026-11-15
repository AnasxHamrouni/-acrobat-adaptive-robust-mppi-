"""Base-parameter identification for the remotely driven Acrobot (regressor form).

The equations of motion are linear in a set of base parameters:

    Y(q, q̇, q̈, u) · π = 0,

two rows per sample (shoulder, elbow). For the remote drive with a 1:1 belt
(B = [1, 1], motor angle q1 + q2):

    p1  = Izz1 + m1 lc1² + m2 l1²        link 1 about the shoulder
    p2  = Izz2 + m2 lc2² + J_rotor        link 2 about the elbow, plus rotor
    p3  = m2 l1 lc2                       coupling
    p4  = g (m1 lc1 + m2 l1)              shoulder gravity
    p5  = g m2 lc2                        link-2 gravity
    b1, fc1, b2, fc2                      joint viscous / Coulomb (tanh) friction
    bm, fcm                               motor-shaft drag on q̇1 + q̇2 (optional)
    k                                     torque scale: applied torque = k · u

Row 1:  p1 q̈1 + p2 (q̈1+q̈2) + p3 [c2(2q̈1+q̈2) − s2(2q̇1q̇2+q̇2²)] + p4 s1 + p5 s12
        + b1 q̇1 + fc1 tanh(q̇1/ε) + bm (q̇1+q̇2) + fcm tanh((q̇1+q̇2)/ε) − k u = 0
Row 2:  p2 (q̈1+q̈2) + p3 [c2 q̈1 + s2 q̇1²] + p5 s12
        + b2 q̇2 + fc2 tanh(q̇2/ε) + bm (q̇1+q̇2) + fcm tanh((q̇1+q̇2)/ε) − k u = 0

The rotor inertia only appears inside p2 (the rotor turns with link 2's absolute
angle), so it is not separately identifiable. The system is homogeneous, so one
parameter must be fixed to set the scale: either ``k`` (trust the motor torque
constant) or a gravity term from scale-measured masses (``p4`` or ``p5``).

Row 1 − Row 2 contains no u, k, bm or fcm (the "motor-free" equation); it is
available as ``motor_free_rows`` for an actuator-independent friction check.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Sequence

import numpy as np

from acrobat.dynamics import AcrobatDynamics

ALL_PARAMS: tuple[str, ...] = ("p1", "p2", "p3", "p4", "p5", "b1", "fc1", "b2", "fc2", "bm", "fcm", "k")
DEFAULT_PARAMS: tuple[str, ...] = ("p1", "p2", "p3", "p4", "p5", "b1", "fc1", "b2", "fc2", "k")


class RegressorError(ValueError):
    """The data or request cannot support the fit."""


def base_params_from_dynamics(dyn: AcrobatDynamics) -> dict[str, float]:
    """Ground-truth base parameters of a model (remote drive, 1:1 belt only)."""

    _require_remote(dyn)
    return {
        "p1": dyn.izz1 + dyn.m1 * dyn.lc1**2 + dyn.m2 * dyn.l1**2,
        "p2": dyn.izz2 + dyn.m2 * dyn.lc2**2 + dyn.rotor_inertia,
        "p3": dyn.m2 * dyn.l1 * dyn.lc2,
        "p4": dyn.g * (dyn.m1 * dyn.lc1 + dyn.m2 * dyn.l1),
        "p5": dyn.g * dyn.m2 * dyn.lc2,
        "b1": dyn.b1,
        "fc1": dyn.fc1,
        "b2": dyn.b2,
        "fc2": dyn.fc2,
        "bm": dyn.motor_damping,
        "fcm": dyn.motor_coulomb,
        "k": dyn.transmission_gain * dyn.belt_ratio,
    }


def regressor_rows(
    q: np.ndarray,
    qd: np.ndarray,
    qdd: np.ndarray,
    u: np.ndarray,
    *,
    eps: float,
) -> np.ndarray:
    """Regressor for all of ALL_PARAMS. Returns (N, 2, len(ALL_PARAMS))."""

    q = np.atleast_2d(np.asarray(q, dtype=float))
    qd = np.atleast_2d(np.asarray(qd, dtype=float))
    qdd = np.atleast_2d(np.asarray(qdd, dtype=float))
    u = np.asarray(u, dtype=float).reshape(-1)
    n = q.shape[0]
    if qd.shape != (n, 2) or qdd.shape != (n, 2) or u.shape != (n,):
        raise RegressorError("q, qd, qdd must be (N, 2) and u must be (N,)")
    e = max(float(eps), 1e-9)
    s1, s12 = np.sin(q[:, 0]), np.sin(q[:, 0] + q[:, 1])
    c2, s2 = np.cos(q[:, 1]), np.sin(q[:, 1])
    v1, v2 = qd[:, 0], qd[:, 1]
    a1, a2 = qdd[:, 0], qdd[:, 1]
    vm = v1 + v2
    zero = np.zeros(n)
    row1 = {
        "p1": a1,
        "p2": a1 + a2,
        "p3": c2 * (2.0 * a1 + a2) - s2 * (2.0 * v1 * v2 + v2**2),
        "p4": s1,
        "p5": s12,
        "b1": v1,
        "fc1": np.tanh(v1 / e),
        "b2": zero,
        "fc2": zero,
        "bm": vm,
        "fcm": np.tanh(vm / e),
        "k": -u,
    }
    row2 = {
        "p1": zero,
        "p2": a1 + a2,
        "p3": c2 * a1 + s2 * v1**2,
        "p4": zero,
        "p5": s12,
        "b1": zero,
        "fc1": zero,
        "b2": v2,
        "fc2": np.tanh(v2 / e),
        "bm": vm,
        "fcm": np.tanh(vm / e),
        "k": -u,
    }
    out = np.empty((n, 2, len(ALL_PARAMS)))
    for j, name in enumerate(ALL_PARAMS):
        out[:, 0, j] = row1[name]
        out[:, 1, j] = row2[name]
    return out


def motor_free_rows(full: np.ndarray) -> np.ndarray:
    """Row 1 − Row 2 for each sample, shape (N, len(ALL_PARAMS)). u, k, bm, fcm drop out."""

    return full[:, 0, :] - full[:, 1, :]


@dataclass(frozen=True)
class BaseFit:
    names: tuple[str, ...]
    values: dict[str, float]
    std: dict[str, float]
    fixed: dict[str, float]
    sample_count: int
    residual_rms: tuple[float, float]
    condition_number: float
    warnings: tuple[str, ...] = field(default_factory=tuple)

    def relative_std(self) -> dict[str, float]:
        return {
            name: (self.std[name] / abs(self.values[name]) if self.values[name] != 0.0 else float("inf"))
            for name in self.names
        }

    def as_dict(self) -> dict[str, object]:
        return {
            "values": dict(self.values),
            "std": dict(self.std),
            "relative_std": self.relative_std(),
            "fixed": dict(self.fixed),
            "sample_count": self.sample_count,
            "residual_rms_nm": list(self.residual_rms),
            "condition_number": self.condition_number,
            "warnings": list(self.warnings),
        }


def fit_base_params(
    q: np.ndarray,
    qd: np.ndarray,
    qdd: np.ndarray,
    u: np.ndarray,
    *,
    eps: float,
    fixed: Mapping[str, float],
    params: Sequence[str] = DEFAULT_PARAMS,
    rows: str = "both",
) -> BaseFit:
    """Weighted least squares for ``params``; every name in ``fixed`` is held at its value.

    ``fixed`` must contain at least one of the estimated-scale parameters (e.g. ``k`` or
    ``p5``) because the system is homogeneous. Names not in ``params`` and not in
    ``fixed`` are taken as zero. ``rows`` selects ``"both"``, ``"motor_free"``.
    Each equation is reweighted by the inverse of its first-pass residual RMS.
    """

    params = tuple(params)
    unknown = [name for name in (*params, *fixed) if name not in ALL_PARAMS]
    if unknown:
        raise RegressorError(f"unknown parameters {unknown}")
    if not fixed:
        raise RegressorError("fix at least one parameter (e.g. k or p5) to set the scale")
    free = tuple(name for name in params if name not in fixed)
    full = regressor_rows(q, qd, qdd, u, eps=eps)
    idx = {name: i for i, name in enumerate(ALL_PARAMS)}
    if rows == "both":
        blocks = [full[:, 0, :], full[:, 1, :]]
    elif rows == "motor_free":
        if any(name in free for name in ("k", "bm", "fcm")):
            raise RegressorError("the motor-free rows cannot identify k, bm or fcm")
        blocks = [motor_free_rows(full)]
    else:
        raise RegressorError(f"rows must be 'both' or 'motor_free', got {rows!r}")

    fixed_vec = np.zeros(len(ALL_PARAMS))
    for name, value in fixed.items():
        fixed_vec[idx[name]] = float(value)
    cols = [idx[name] for name in free]
    a_blocks = [blk[:, cols] for blk in blocks]
    y_blocks = [-(blk @ fixed_vec) for blk in blocks]
    finite = np.ones(full.shape[0], dtype=bool)
    for a, y in zip(a_blocks, y_blocks, strict=True):
        finite &= np.all(np.isfinite(a), axis=1) & np.isfinite(y)
    a_blocks = [a[finite] for a in a_blocks]
    y_blocks = [y[finite] for y in y_blocks]
    count = int(np.count_nonzero(finite))
    if count < 3 * len(free):
        raise RegressorError(f"{count} usable samples for {len(free)} parameters")

    weights = [1.0] * len(blocks)
    theta = np.zeros(len(free))
    for _ in range(2):
        a = np.vstack([w * blk for w, blk in zip(weights, a_blocks, strict=True)])
        y = np.concatenate([w * blk for w, blk in zip(weights, y_blocks, strict=True)])
        theta, *_ = np.linalg.lstsq(a, y, rcond=None)
        rms = [float(np.sqrt(np.mean((blk @ theta - yy) ** 2))) for blk, yy in zip(a_blocks, y_blocks, strict=True)]
        weights = [1.0 / max(r, 1e-12) for r in rms]

    a = np.vstack([w * blk for w, blk in zip(weights, a_blocks, strict=True)])
    y = np.concatenate([w * blk for w, blk in zip(weights, y_blocks, strict=True)])
    resid = a @ theta - y
    dof = max(a.shape[0] - a.shape[1], 1)
    sigma2 = float(resid @ resid) / dof
    scale = np.linalg.norm(a, axis=0)
    scale[scale == 0.0] = 1.0
    an = a / scale
    cond = float(np.linalg.cond(an))
    cov = sigma2 * np.linalg.pinv(a.T @ a)
    std = np.sqrt(np.clip(np.diag(cov), 0.0, None))

    values = {name: float(theta[i]) for i, name in enumerate(free)}
    stds = {name: float(std[i]) for i, name in enumerate(free)}
    for name, value in fixed.items():
        values[name] = float(value)
        stds[name] = 0.0
    rms_pair = (rms[0], rms[1] if len(rms) > 1 else float("nan"))
    return BaseFit(
        names=free,
        values=values,
        std=stds,
        fixed=dict(fixed),
        sample_count=count,
        residual_rms=rms_pair,
        condition_number=cond,
        warnings=tuple(physical_warnings(values)),
    )


def physical_warnings(values: Mapping[str, float]) -> list[str]:
    """Physical-consistency checks on identified base parameters."""

    out: list[str] = []
    p1, p2, p3 = values.get("p1"), values.get("p2"), values.get("p3")
    if p2 is not None and p2 <= 0.0:
        out.append("p2 <= 0: mass matrix not positive definite")
    if p1 is not None and p2 is not None and p3 is not None and p1 * p2 <= p3**2:
        out.append("p1*p2 <= p3^2: mass matrix singular for some elbow angle")
    for name in ("b1", "fc1", "b2", "fc2", "bm", "fcm"):
        if name in values and values[name] < 0.0:
            out.append(f"{name} < 0: negative friction")
    if "k" in values and values["k"] <= 0.0:
        out.append("k <= 0: torque scale has the wrong sign")
    return out


def predicted_torque_residual(
    values: Mapping[str, float],
    q: np.ndarray,
    qd: np.ndarray,
    qdd: np.ndarray,
    u: np.ndarray,
    *,
    eps: float,
) -> np.ndarray:
    """Y·π for every sample, (N, 2) in N·m. Zero for a perfect model."""

    full = regressor_rows(q, qd, qdd, u, eps=eps)
    vec = np.array([float(values.get(name, 0.0)) for name in ALL_PARAMS])
    return full @ vec


def physical_from_base(
    values: Mapping[str, float],
    *,
    m1: float,
    m2: float,
    l1: float,
    g: float,
    rotor_inertia: float,
) -> dict[str, float]:
    """Physical parameters for AcrobatDynamics from base parameters and measured m1, m2, l1, J.

    lc2 comes from p3 (cross-checked against p5), lc1 from p4, inertias from p1 and p2.
    """

    lc2 = values["p3"] / (m2 * l1)
    lc2_from_p5 = values["p5"] / (g * m2)
    lc1 = (values["p4"] / g - m2 * l1) / m1
    izz1 = values["p1"] - m1 * lc1**2 - m2 * l1**2
    izz2 = values["p2"] - m2 * lc2**2 - rotor_inertia
    return {
        "lc1": lc1,
        "lc2": lc2,
        "lc2_from_p5": lc2_from_p5,
        "izz1": izz1,
        "izz2": izz2,
    }


def _require_remote(dyn: AcrobatDynamics) -> None:
    if dyn.drive != "remote" or abs(dyn.belt_ratio - 1.0) > 1e-12:
        raise RegressorError("base-parameter form is derived for the remote drive with a 1:1 belt")


def spectral_derivatives(
    x: np.ndarray,
    dt: float,
    *,
    cutoff_hz: float,
    rolloff: float = 0.3,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Zero-phase low-pass of a uniformly sampled signal and its first two derivatives.

    FFT filter with a raised-cosine roll-off from ``cutoff_hz`` to ``cutoff_hz*(1+rolloff)``;
    derivatives are taken in the frequency domain. Edges are distorted (the record is not
    periodic), so trim about one second at both ends before fitting. Apply the same filter
    to the torque command so both sides of the equation see the same delay-free smoothing.
    """

    x = np.asarray(x, dtype=float)
    n = x.shape[0]
    f = np.fft.rfftfreq(n, float(dt))
    fc = float(cutoff_hz)
    gain = np.where(
        f < fc,
        1.0,
        np.where(f < fc * (1.0 + rolloff), 0.5 * (1.0 + np.cos(np.pi * (f - fc) / (fc * rolloff))), 0.0),
    )
    spectrum = np.fft.rfft(x - x[0]) * gain
    w = 2j * np.pi * f
    xs = np.fft.irfft(spectrum, n) + x[0]
    xd = np.fft.irfft(spectrum * w, n)
    xdd = np.fft.irfft(spectrum * w * w, n)
    return xs, xd, xdd


def prepare_log(
    t: np.ndarray,
    q: np.ndarray,
    u: np.ndarray,
    *,
    cutoff_hz: float = 6.0,
    trim_s: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Filtered q, q̇, q̈ (N, 2) and filtered u for a uniformly sampled log, edges trimmed."""

    t = np.asarray(t, dtype=float)
    q = np.asarray(q, dtype=float)
    dts = np.diff(t)
    dt = float(np.median(dts))
    if np.any(np.abs(dts - dt) > 0.25 * dt):
        raise RegressorError("log is not uniformly sampled; resample it first")
    cols = [spectral_derivatives(q[:, j], dt, cutoff_hz=cutoff_hz) for j in range(2)]
    uf = spectral_derivatives(np.asarray(u, dtype=float), dt, cutoff_hz=cutoff_hz)[0]
    k = int(round(trim_s / dt))
    keep = slice(k, q.shape[0] - k if k > 0 else None)
    qs = np.column_stack([cols[0][0], cols[1][0]])[keep]
    qd = np.column_stack([cols[0][1], cols[1][1]])[keep]
    qdd = np.column_stack([cols[0][2], cols[1][2]])[keep]
    return qs, qd, qdd, uf[keep]
