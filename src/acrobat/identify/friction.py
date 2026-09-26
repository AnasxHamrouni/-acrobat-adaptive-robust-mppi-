"""Least-squares friction (and optional torque scale) from a dual-Orbis CSV.

Passive rows use ``u = 0``:

    M(q) q̈ + C(q, q̇) q̇ + G(q) = -F(q̇)
    F_i = b_i q̇_i + fc_i tanh(q̇_i / eps)

When the CSV has a nonzero ``iq_cmd`` column the elbow equation is

    M q̈ + C q̇ + G + F(q̇) = B k_tau iq_cmd

with ``B = [0, 1]``. Masses, lengths, and inertias stay at the CAD plant.
``k_tau`` is newton-metres per integer current count, not a load-cell calibration.
"""

from __future__ import annotations

import csv
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from acrobat.dynamics import AcrobatDynamics
from acrobat.plant import AcrobatPlant

COUNTS_PER_REV = 16384
# Numerical box for k_tau (N·m per iq count). Not a physical calibration range.
K_TAU_ABS_MAX = 5.0


class IdentifyError(ValueError):
    """The CSV cannot support the requested fit."""


@dataclass(frozen=True)
class FrictionFit:
    b1: float
    b2: float
    fc1: float
    fc2: float
    k_tau: float | None
    sample_count: int
    residual_rms_nm: float
    eps: float
    speed_floor_rad_s: float
    holdout: dict[str, float] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "b1": self.b1,
            "b2": self.b2,
            "fc1": self.fc1,
            "fc2": self.fc2,
            "k_tau": self.k_tau,
            "sample_count": self.sample_count,
            "residual_rms_nm": self.residual_rms_nm,
            "coulomb_tanh_eps_rad_s": self.eps,
            "speed_floor_rad_s": self.speed_floor_rad_s,
            "holdout": self.holdout,
            "parameters": ["b1", "b2", "fc1", "fc2"]
            + (["k_tau"] if self.k_tau is not None else []),
            "fixed": "masses, lengths, centers of mass, inertias (CAD)",
        }


def continuous_rad(mt: float, pos: float) -> float:
    """Joint angle in radians from the Orbis multiturn count and 14-bit position.

    ``q = 0`` is the hang zero stored in the encoder. Extra whole turns cancel
    in ``sin`` / ``cos`` and disappear from the derivatives.
    """

    return (float(mt) + float(pos) / COUNTS_PER_REV) * (2.0 * math.pi)


def encode_counts(angle_rad: float) -> tuple[int, int, float]:
    """Inverse of :func:`continuous_rad` for synthetic logs."""

    turns = float(angle_rad) / (2.0 * math.pi)
    mt = math.floor(turns)
    frac = turns - mt
    pos = int(round(frac * COUNTS_PER_REV))
    if pos >= COUNTS_PER_REV:
        pos -= COUNTS_PER_REV
        mt += 1
    if pos < 0:
        pos += COUNTS_PER_REV
        mt -= 1
    deg = pos * 360.0 / COUNTS_PER_REV
    return mt, pos, deg


def box_least_squares(
    design: np.ndarray,
    target: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
) -> np.ndarray:
    """Box-constrained linear least squares for a handful of coefficients.

    Every face of the box is solved unconstrained on its free variables.
    The feasible face with the smallest residual is the global minimizer of
    this convex problem.
    """

    design = np.asarray(design, dtype=float)
    target = np.asarray(target, dtype=float).reshape(-1)
    lower = np.asarray(lower, dtype=float).reshape(-1)
    upper = np.asarray(upper, dtype=float).reshape(-1)
    n = design.shape[1]
    if lower.shape != (n,) or upper.shape != (n,):
        raise IdentifyError(f"bounds must have length {n}")
    if np.any(upper < lower):
        raise IdentifyError("upper bound is below lower bound")

    best: np.ndarray | None = None
    best_cost = math.inf
    states = 3**n
    for mask in range(states):
        free: list[int] = []
        fixed = np.zeros(n, dtype=float)
        code = mask
        for index in range(n):
            state = code % 3
            code //= 3
            if state == 0:
                free.append(index)
            elif state == 1:
                fixed[index] = lower[index]
            else:
                fixed[index] = upper[index]
        if free:
            columns = design[:, free]
            shifted = target - design @ fixed
            coef, *_ = np.linalg.lstsq(columns, shifted, rcond=None)
            lo = lower[free]
            hi = upper[free]
            if np.any(coef < lo - 1e-8) or np.any(coef > hi + 1e-8):
                continue
            theta = fixed.copy()
            theta[free] = np.clip(coef, lo, hi)
        else:
            theta = fixed
        resid = design @ theta - target
        cost = float(resid @ resid)
        if cost < best_cost:
            best_cost = cost
            best = theta
    if best is None:
        raise IdentifyError("bounded least squares found no feasible point")
    return best


def load_dual_csv(path: Path) -> dict[str, np.ndarray]:
    """Load a dual-Orbis log. Drops rows whose CRC flag is 0."""

    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        names = reader.fieldnames or []
        required = (
            "t_s",
            "shoulder_mt",
            "shoulder_pos",
            "elbow_mt",
            "elbow_pos",
        )
        missing = [name for name in required if name not in names]
        if missing:
            raise IdentifyError(f"{path} missing columns {missing}")
        rows = []
        for row in reader:
            if "shoulder_crc_ok" in names and _flag_off(row.get("shoulder_crc_ok")):
                continue
            if "elbow_crc_ok" in names and _flag_off(row.get("elbow_crc_ok")):
                continue
            item = {
                "t_s": float(row["t_s"]),
                "q1": continuous_rad(float(row["shoulder_mt"]), float(row["shoulder_pos"])),
                "q2": continuous_rad(float(row["elbow_mt"]), float(row["elbow_pos"])),
            }
            if "iq_cmd" in names and str(row.get("iq_cmd", "")).strip() != "":
                item["iq_cmd"] = float(row["iq_cmd"])
            rows.append(item)
    if len(rows) < 8:
        raise IdentifyError(f"{path} has {len(rows)} CRC-good rows; need at least 8")
    out = {
        "t_s": np.array([row["t_s"] for row in rows], dtype=float),
        "q1": np.array([row["q1"] for row in rows], dtype=float),
        "q2": np.array([row["q2"] for row in rows], dtype=float),
    }
    if "iq_cmd" in rows[0]:
        out["iq_cmd"] = np.array([row["iq_cmd"] for row in rows], dtype=float)
    return out


def polynomial_derivatives(
    t: np.ndarray,
    q: np.ndarray,
    *,
    window: int = 9,
    degree: int = 3,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Local polynomial q, q̇, q̈. ``window`` is odd and at least ``degree + 1``."""

    if window % 2 == 0 or window < degree + 1:
        raise IdentifyError("derivative window must be odd and longer than the polynomial")
    t = np.asarray(t, dtype=float)
    q = np.asarray(q, dtype=float)
    n = t.shape[0]
    half = window // 2
    qs = np.full(n, np.nan)
    qd = np.full(n, np.nan)
    qdd = np.full(n, np.nan)
    for index in range(half, n - half):
        span = slice(index - half, index + half + 1)
        tt = t[span] - t[index]
        coef = np.polyfit(tt, q[span], degree)
        qs[index] = coef[-1]
        qd[index] = coef[-2]
        qdd[index] = 2.0 * coef[-3]
    return qs, qd, qdd


def fit_friction(
    csv_path: Path,
    plant: AcrobatPlant,
    *,
    holdout_path: Path | None = None,
    speed_floor_rad_s: float = 0.05,
    window: int = 9,
) -> FrictionFit:
    """Estimate ``b1, b2, fc1, fc2`` and, when ``iq_cmd`` is present, ``k_tau``."""

    series = load_dual_csv(csv_path)
    theta, sample_count, residual_rms, eps = _solve(
        series, plant, speed_floor_rad_s=speed_floor_rad_s, window=window
    )
    k_tau = None if theta.shape[0] == 4 else float(theta[4])
    holdout = None
    if holdout_path is not None:
        holdout = replay_holdout(
            holdout_path,
            plant,
            b1=float(theta[0]),
            b2=float(theta[1]),
            fc1=float(theta[2]),
            fc2=float(theta[3]),
            k_tau=k_tau,
            speed_floor_rad_s=speed_floor_rad_s,
            window=window,
        )
    return FrictionFit(
        b1=float(theta[0]),
        b2=float(theta[1]),
        fc1=float(theta[2]),
        fc2=float(theta[3]),
        k_tau=k_tau,
        sample_count=sample_count,
        residual_rms_nm=residual_rms,
        eps=eps,
        speed_floor_rad_s=speed_floor_rad_s,
        holdout=holdout,
    )


def replay_holdout(
    csv_path: Path,
    plant: AcrobatPlant,
    *,
    b1: float,
    b2: float,
    fc1: float,
    fc2: float,
    k_tau: float | None = None,
    speed_floor_rad_s: float = 0.05,
    window: int = 9,
) -> dict[str, float]:
    """Integrate the identified friction from the file's initial state.

    The passive check uses ``u = 0``. When ``k_tau`` and ``iq_cmd`` are both
    present, a second pass applies ``u = k_tau * iq_cmd``.
    """

    series = load_dual_csv(csv_path)
    prepared = _prepare(series, speed_floor_rad_s=speed_floor_rad_s, window=window)
    dyn = _dynamics_with_friction(plant, b1=b1, b2=b2, fc1=fc1, fc2=fc2)
    passive = _replay(dyn, prepared, u=np.zeros(prepared["t"].shape[0]))
    report = {f"passive_{key}": value for key, value in passive.items()}
    iq = prepared["iq"]
    if k_tau is not None and iq is not None and np.any(iq != 0.0):
        driven = _replay(dyn, prepared, u=float(k_tau) * iq)
        for key, value in driven.items():
            report[f"driven_{key}"] = value
    return report


def write_fit(result: FrictionFit, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "friction.json"
    payload = result.as_dict()
    payload["written_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def apply_friction_to_plant_text(text: str, result: FrictionFit) -> str:
    """Replace the four friction numbers and mark those bounds identified."""

    updated = text
    replacements = {
        "damping_shoulder_nms_rad": result.b1,
        "damping_elbow_nms_rad": result.b2,
        "coulomb_shoulder_nm": result.fc1,
        "coulomb_elbow_nm": result.fc2,
    }
    for key, value in replacements.items():
        pattern = rf"^(\s*{re.escape(key)}:\s*)([^\s#]+)"
        updated, count = re.subn(
            pattern,
            rf"\g<1>{value:.8g}",
            updated,
            count=1,
            flags=re.MULTILINE,
        )
        if count != 1:
            raise IdentifyError(f"plant YAML is missing {key}")
    for key in ("damping_nms_rad", "coulomb_nm"):
        pattern = rf"^(\s*{re.escape(key)}:\s*\{{[^}}\n]*status:\s*)([A-Za-z_]+)"
        updated, count = re.subn(
            pattern,
            r"\g<1>identified",
            updated,
            count=1,
            flags=re.MULTILINE,
        )
        if count != 1:
            raise IdentifyError(f"plant YAML is missing uncertainty.{key}")
    return updated


def write_plant_friction(path: Path, result: FrictionFit) -> None:
    file_path = Path(path)
    file_path.write_text(
        apply_friction_to_plant_text(file_path.read_text(encoding="utf-8"), result),
        encoding="utf-8",
    )


def plot_unwrapped(series: Mapping[str, np.ndarray], path: Path) -> Path | None:
    """Save shoulder and elbow angle in degrees, unwrapped. Skip if matplotlib is absent."""

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.asarray(series["t_s"], dtype=float)
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.plot(t, np.rad2deg(series["q1"]), label="shoulder q1")
    ax.plot(t, np.rad2deg(series["q2"]), label="elbow q2")
    ax.set_xlabel("t (s)")
    ax.set_ylabel("unwrapped angle (deg)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def _solve(
    series: Mapping[str, np.ndarray],
    plant: AcrobatPlant,
    *,
    speed_floor_rad_s: float,
    window: int,
) -> tuple[np.ndarray, int, float, float]:
    prepared = _prepare(series, speed_floor_rad_s=speed_floor_rad_s, window=window)
    nominal = AcrobatDynamics.from_plant(plant)
    eps = float(nominal.coulomb_eps)
    q = np.column_stack((prepared["q1"], prepared["q2"]))
    qd = np.column_stack((prepared["qd1"], prepared["qd2"]))
    qdd = np.column_stack((prepared["qdd1"], prepared["qdd2"]))
    mass = nominal.mass_matrix(q)
    residual = (
        np.einsum("nij,nj->ni", mass, qdd)
        + nominal.coriolis(q, qd)
        + nominal.gravity(q)
    )
    tanh_qd = np.tanh(qd / max(eps, 1e-9))
    use1 = prepared["use1"]
    use2 = prepared["use2"]
    if int(np.count_nonzero(use1)) < 20 or int(np.count_nonzero(use2)) < 20:
        raise IdentifyError(
            "Not enough samples above the speed floor on both joints. "
            "Release the arm so the shoulder and the elbow both swing."
        )
    iq = prepared["iq"]
    estimate_k = iq is not None and bool(np.any(np.abs(iq) > 0.0))
    rows_y: list[float] = []
    rows_a: list[list[float]] = []
    n_par = 5 if estimate_k else 4
    for index in range(q.shape[0]):
        if use1[index]:
            row = [0.0] * n_par
            row[0] = -qd[index, 0]
            row[2] = -tanh_qd[index, 0]
            rows_a.append(row)
            rows_y.append(float(residual[index, 0]))
        if use2[index]:
            row = [0.0] * n_par
            row[1] = -qd[index, 1]
            row[3] = -tanh_qd[index, 1]
            if estimate_k:
                row[4] = float(iq[index])
            rows_a.append(row)
            rows_y.append(float(residual[index, 1]))
    design = np.asarray(rows_a, dtype=float)
    target = np.asarray(rows_y, dtype=float)
    bounds = plant.uncertainty
    lower = np.array(
        [
            bounds.damping_nms_rad.low,
            bounds.damping_nms_rad.low,
            bounds.coulomb_nm.low,
            bounds.coulomb_nm.low,
        ],
        dtype=float,
    )
    upper = np.array(
        [
            bounds.damping_nms_rad.high,
            bounds.damping_nms_rad.high,
            bounds.coulomb_nm.high,
            bounds.coulomb_nm.high,
        ],
        dtype=float,
    )
    if estimate_k:
        lower = np.append(lower, -K_TAU_ABS_MAX)
        upper = np.append(upper, K_TAU_ABS_MAX)
    theta = box_least_squares(design, target, lower, upper)
    resid = design @ theta - target
    rms = float(np.sqrt(np.mean(resid**2)))
    return theta, int(q.shape[0]), rms, eps


def _prepare(
    series: Mapping[str, np.ndarray],
    *,
    speed_floor_rad_s: float,
    window: int,
) -> dict[str, np.ndarray | None]:
    t = np.asarray(series["t_s"], dtype=float)
    order = np.argsort(t)
    t = t[order]
    q1 = np.asarray(series["q1"], dtype=float)[order]
    q2 = np.asarray(series["q2"], dtype=float)[order]
    iq = None
    if "iq_cmd" in series:
        iq = np.asarray(series["iq_cmd"], dtype=float)[order]
    if np.any(np.diff(t) <= 0.0):
        raise IdentifyError("sample times must be strictly increasing")
    _, qd1, qdd1 = polynomial_derivatives(t, q1, window=window)
    _, qd2, qdd2 = polynomial_derivatives(t, q2, window=window)
    finite = np.isfinite(qd1) & np.isfinite(qd2) & np.isfinite(qdd1) & np.isfinite(qdd2)
    if int(np.count_nonzero(finite)) < window:
        raise IdentifyError("not enough finite derivatives")
    floor = float(speed_floor_rad_s)
    return {
        "t": t[finite],
        "q1": q1[finite],
        "q2": q2[finite],
        "qd1": qd1[finite],
        "qd2": qd2[finite],
        "qdd1": qdd1[finite],
        "qdd2": qdd2[finite],
        "use1": np.abs(qd1[finite]) >= floor,
        "use2": np.abs(qd2[finite]) >= floor,
        "iq": None if iq is None else iq[finite],
    }


def _dynamics_with_friction(
    plant: AcrobatPlant,
    *,
    b1: float,
    b2: float,
    fc1: float,
    fc2: float,
) -> AcrobatDynamics:
    nominal = AcrobatDynamics.from_plant(plant)
    return AcrobatDynamics(
        m1=nominal.m1,
        m2=nominal.m2,
        l1=nominal.l1,
        lc1=nominal.lc1,
        lc2=nominal.lc2,
        izz1=nominal.izz1,
        izz2=nominal.izz2,
        g=nominal.g,
        b1=b1,
        b2=b2,
        fc1=fc1,
        fc2=fc2,
        coulomb_eps=nominal.coulomb_eps,
        tau_max=nominal.tau_max,
        transmission_gain=1.0,
        belt_ratio=nominal.belt_ratio,
        backlash_rad=0.0,
    )


def _replay(
    dyn: AcrobatDynamics,
    prepared: Mapping[str, np.ndarray | None],
    *,
    u: np.ndarray,
) -> dict[str, float]:
    t = np.asarray(prepared["t"], dtype=float)
    q1 = np.asarray(prepared["q1"], dtype=float)
    q2 = np.asarray(prepared["q2"], dtype=float)
    qd1 = np.asarray(prepared["qd1"], dtype=float)
    qd2 = np.asarray(prepared["qd2"], dtype=float)
    x = np.array([q1[0], q2[0], qd1[0], qd2[0]], dtype=float)
    sim_q = np.empty((t.shape[0], 2), dtype=float)
    sim_q[0] = x[:2]
    for index in range(t.shape[0] - 1):
        dt = float(t[index + 1] - t[index])
        x = dyn.step_rk4(x, float(u[index]), dt)
        sim_q[index + 1] = x[:2]
    err = sim_q - np.column_stack((q1, q2))
    err_deg = np.rad2deg(err)
    return {
        "shoulder_rms_deg": float(np.sqrt(np.mean(err_deg[:, 0] ** 2))),
        "elbow_rms_deg": float(np.sqrt(np.mean(err_deg[:, 1] ** 2))),
        "shoulder_final_deg": float(err_deg[-1, 0]),
        "elbow_final_deg": float(err_deg[-1, 1]),
        "samples": float(t.shape[0]),
    }


def _flag_off(value: str | None) -> bool:
    if value is None:
        return False
    text = str(value).strip().lower()
    return text in {"0", "false", "no"}


def default_output_dir(root: Path | None = None) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = Path("data/identification") if root is None else Path(root)
    return base / stamp


def write_synthetic_csv(
    path: Path,
    t: Sequence[float],
    q: np.ndarray,
    *,
    iq: np.ndarray | None = None,
) -> None:
    """Write a dual-Orbis-shaped CSV from radians. ``q`` is (N, 2)."""

    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "t_s",
        "elbow_mt",
        "elbow_pos",
        "elbow_deg",
        "elbow_crc_ok",
        "shoulder_mt",
        "shoulder_pos",
        "shoulder_deg",
        "shoulder_crc_ok",
        "motor_deg",
        "cmd_delta_deg",
        "cmd_speed_dps",
        "iq_cmd",
    ]
    q = np.asarray(q, dtype=float)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for index, time_s in enumerate(t):
            s_mt, s_pos, s_deg = encode_counts(float(q[index, 0]))
            e_mt, e_pos, e_deg = encode_counts(float(q[index, 1]))
            iq_text = "" if iq is None else f"{float(iq[index]):.4f}"
            writer.writerow(
                {
                    "t_s": f"{float(time_s):.4f}",
                    "elbow_mt": e_mt,
                    "elbow_pos": e_pos,
                    "elbow_deg": f"{e_deg:.4f}",
                    "elbow_crc_ok": 1,
                    "shoulder_mt": s_mt,
                    "shoulder_pos": s_pos,
                    "shoulder_deg": f"{s_deg:.4f}",
                    "shoulder_crc_ok": 1,
                    "motor_deg": "",
                    "cmd_delta_deg": "0",
                    "cmd_speed_dps": "0",
                    "iq_cmd": iq_text,
                }
            )


def simulate_passive(
    plant: AcrobatPlant,
    *,
    x0: np.ndarray,
    duration_s: float,
    dt: float,
    b1: float,
    b2: float,
    fc1: float,
    fc2: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Passive decay. Returns ``t`` (N,) and ``q`` (N, 2)."""

    dyn = _dynamics_with_friction(plant, b1=b1, b2=b2, fc1=fc1, fc2=fc2)
    steps = int(round(duration_s / dt))
    x = np.asarray(x0, dtype=float).copy()
    t = np.linspace(0.0, steps * dt, steps + 1)
    q = np.empty((steps + 1, 2), dtype=float)
    q[0] = x[:2]
    for index in range(steps):
        x = dyn.step_rk4(x, 0.0, dt)
        q[index + 1] = x[:2]
    return t, q


def simulate_driven(
    plant: AcrobatPlant,
    *,
    x0: np.ndarray,
    t: np.ndarray,
    iq: np.ndarray,
    k_tau: float,
    b1: float,
    b2: float,
    fc1: float,
    fc2: float,
) -> np.ndarray:
    """Integrate ``u = k_tau * iq``. Returns ``q`` (N, 2)."""

    dyn = _dynamics_with_friction(plant, b1=b1, b2=b2, fc1=fc1, fc2=fc2)
    x = np.asarray(x0, dtype=float).copy()
    q = np.empty((t.shape[0], 2), dtype=float)
    q[0] = x[:2]
    for index in range(t.shape[0] - 1):
        dt = float(t[index + 1] - t[index])
        x = dyn.step_rk4(x, float(k_tau) * float(iq[index]), dt)
        q[index + 1] = x[:2]
    return q
