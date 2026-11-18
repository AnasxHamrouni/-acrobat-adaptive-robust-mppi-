"""Hardware characterization of the drive and the base, from rig logs.

Three analyses, all with link 1 clamped to the frame unless noted:

* ``drive_curves`` on a ``hold`` run (drive powered): the torque-speed limit (samples
  where the drive could not deliver the commanded current), friction at steady speed
  (k·i balances friction when the speed is constant over whole turns) and friction
  during coast-downs at zero command.
* ``coast_curve`` on a ``release`` run (drive unpowered, link 2 spun by hand): friction
  without the drive's electrical braking.
* ``phone_vibration`` on an accelerometer CSV (e.g. phyphox) recorded on the base
  during an excitation run with link 1 free: does the base move enough to explain the
  shoulder's unexplained torque?

With q1 fixed, link 2 obeys p2·θ̈ + p5·sin θ + F(ω) = k·i, where θ = q1 + q2 is the
link-2 (motor-shaft) angle, ω = θ̇ and F is the elbow and motor friction together.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np

from acrobat.identify.regressor import spectral_derivatives
from acrobat.identify.rig import load_run

# Two-day fit (14 + 18 Nov 2026), used unless the caller passes others.
DEFAULT_P2 = 0.00244   # kg m^2, link-2 inertia about the elbow incl. rotor
DEFAULT_P5 = 0.118     # N m, g m2 lc2 (grouped fit)
DEFAULT_K = 0.00223    # N m per current count
G = 9.81


@dataclass(frozen=True)
class LinkTwoLog:
    t: np.ndarray        # s, uniform grid
    theta: np.ndarray    # rad, link-2 absolute angle q1 + q2
    omega: np.ndarray    # rad/s
    alpha: np.ndarray    # rad/s^2
    q1: np.ndarray       # rad, should stay near 0 (clamped)
    i_cmd: np.ndarray    # counts, commanded (zero-order hold)
    i_meas: np.ndarray   # counts, measured by the drive (zero-order hold)


def read_pi_samples(path: Path) -> dict[str, np.ndarray]:
    """The Pi's own encoder log (``orbis_stream`` samples.csv, or a time slice of it)."""
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = [(r["t_real_ns"], r["shoulder_ok"], r["elbow_ok"], r["shoulder_deg"], r["elbow_deg"]) for r in reader]
    arr = np.array(rows, dtype=float)
    ok = (arr[:, 1] > 0.5) & (arr[:, 2] > 0.5)
    return {"t": arr[ok, 0] / 1e9, "shoulder_deg": arr[ok, 3], "elbow_deg": arr[ok, 4]}


def extend_with_pi_log(te: np.ndarray, q1: np.ndarray, q2: np.ndarray, pi: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Continue a run's encoder log with the Pi's own log (e.g. after an e-stop ended the run).

    The map from the Pi's multi-turn degrees to the model angles (sign and offset per
    joint) is fitted on the overlap, so no zero file or sign convention is needed.
    """
    overlap = (pi["t"] >= te[0]) & (pi["t"] <= te[-1])
    if np.count_nonzero(overlap) < 200:
        raise ValueError("the Pi log does not overlap the run")
    out = []
    for q, key in ((q1, "shoulder_deg"), (q2, "elbow_deg")):
        x = np.radians(pi[key][overlap])
        y = np.interp(pi["t"][overlap], te, q)
        sign = 1.0 if np.dot(x - x.mean(), y - y.mean()) >= 0 else -1.0
        offset = float(np.median(y - sign * x))
        out.append(sign * np.radians(pi[key]) + offset)
    after = pi["t"] > te[-1]
    return (np.r_[te, pi["t"][after]], np.r_[q1, out[0][after]], np.r_[q2, out[1][after]])


def load_link_two(run_dir: Path, *, grid_hz: float = 500.0, cutoff_hz: float = 15.0, trim_s: float = 1.0,
                  pi_log: dict[str, np.ndarray] | None = None) -> LinkTwoLog:
    """Link-2 angle, speed and acceleration on a uniform grid.

    The cutoff is higher than for the regressor fit (6 Hz) because coast-downs from top
    speed last only a few tenths of a second. With ``pi_log`` the encoder log continues
    past the end of the run with zero current (drive unpowered after an e-stop).
    """
    _, cmd, enc = load_run(run_dir)
    ok = enc["valid"] > 0.5
    te = enc["t_real_ns"][ok] / 1e9
    order = np.argsort(te)
    te = te[order]
    q1 = enc["q1_rad"][ok][order]
    q2 = enc["q2_rad"][ok][order]
    tc = cmd["t_reply_ns"] / 1e9 if "t_reply_ns" in cmd and np.any(np.isfinite(cmd["t_reply_ns"])) else cmd["t_send_ns"] / 1e9
    run_end = float(min(te[-1], np.nanmax(tc)))
    if pi_log is not None:
        te, q1, q2 = extend_with_pi_log(te, q1, q2, pi_log)
    t0 = max(te[0], np.nanmin(tc))
    t1 = te[-1] if pi_log is not None else run_end
    dt = 1.0 / grid_hz
    grid = np.arange(t0, t1, dt)
    q1g = np.interp(grid, te, q1)
    th = q1g + np.interp(grid, te, q2)
    idx = np.clip(np.searchsorted(tc, grid, side="right") - 1, 0, len(tc) - 1)
    i_cmd = np.nan_to_num(cmd["iq_cmd"].astype(float))[idx]
    meas = cmd["current_raw"].astype(float) if "current_raw" in cmd else np.zeros(len(tc))
    i_meas = np.nan_to_num(meas)[idx]
    after = grid > run_end          # drive unpowered: no current
    i_cmd[after] = 0.0
    i_meas[after] = 0.0
    ths, om, al = spectral_derivatives(th, dt, cutoff_hz=cutoff_hz)
    k = int(round(trim_s / dt))
    s = slice(k, len(grid) - k)
    return LinkTwoLog(grid[s] - grid[0], ths[s], om[s], al[s], q1g[s], i_cmd[s], i_meas[s])


def friction_samples(log: LinkTwoLog, *, p2: float, p5: float, k: float, use_current: bool) -> np.ndarray:
    """F(ω) at every sample from the link-2 balance (N·m)."""
    drive = k * log.i_meas if use_current else 0.0
    return drive - p2 * log.alpha - p5 * np.sin(log.theta)


def bin_by_speed(omega: np.ndarray, value: np.ndarray, *, width: float = 1.0, min_count: int = 8) -> list[dict[str, float]]:
    """Median of ``value`` in speed bins, separately for each direction."""
    rows = []
    edges = np.arange(0.0, np.nanmax(np.abs(omega)) + width, width)
    for sign in (1.0, -1.0):
        for lo, hi in zip(edges[:-1], edges[1:]):
            m = (np.sign(omega) == sign) & (np.abs(omega) >= lo) & (np.abs(omega) < hi)
            if np.count_nonzero(m) >= min_count:
                rows.append({"speed_rad_s": float(sign * (lo + hi) / 2), "friction_nm": float(np.median(value[m])),
                             "n": int(np.count_nonzero(m))})
    return rows


def _segments(mask: np.ndarray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(edges[::2], edges[1::2]))


def coast_energy_points(log: LinkTwoLog, *, p2: float, p5: float, k: float, coast: np.ndarray,
                        band: float = 2.0, use_current: bool = True) -> list[dict[str, float]]:
    """Friction from the energy lost while coasting, per speed band (no acceleration needed).

    E = p2·ω²/2 − p5·cos θ. Between the moments |ω| crosses two band edges,
    F̄ = (E_start − E_end + W_drive) / |Δθ|, where W_drive = ∫ k·i·ω dt is the work of the
    current the drive still reports at zero command (counted as drive braking when
    ``use_current`` is False).
    """
    e = 0.5 * p2 * log.omega**2 - p5 * np.cos(log.theta)
    dt = float(np.median(np.diff(log.t)))
    power = k * log.i_meas * log.omega if use_current else np.zeros_like(log.omega)
    out = []
    for a, b in _segments(coast):
        w = np.abs(log.omega[a:b])
        if b - a < 10 or w[0] < band:
            continue
        sign = float(np.sign(log.omega[a]))
        hi = np.floor(w[0] / band) * band - band   # skip the band at the switch (filter smear)
        while hi - band >= 0.0:
            lo = hi - band
            i0 = np.flatnonzero(w <= hi)
            i1 = np.flatnonzero(w <= lo) if lo > 0 else np.flatnonzero(w <= 0.3)
            if i0.size == 0 or i1.size == 0:
                break
            j0, j1 = a + i0[0], a + i1[0]
            dtheta = abs(log.theta[j1] - log.theta[j0])
            if j1 > j0 and dtheta > 0.05:
                work = float(np.sum(power[j0:j1]) * dt)
                out.append({"speed_rad_s": sign * (hi + lo) / 2, "friction_nm": sign * (e[j0] - e[j1] + work) / dtheta})
            hi = lo
    return out


def fit_friction(points: Sequence[dict[str, float]], *, eps: float = 0.05) -> dict[str, float]:
    """Least-squares viscous + Coulomb fit to (speed, friction) points."""
    if len(points) < 4:
        return {}
    v = np.array([p["speed_rad_s"] for p in points])
    f = np.array([p["friction_nm"] for p in points])
    a = np.column_stack([v, np.tanh(v / eps)])
    (b, fc), *_ = np.linalg.lstsq(a, f, rcond=None)
    return {"viscous_nms_rad": float(b), "coulomb_nm": float(fc), "rms_nm": float(np.sqrt(np.mean((a @ [b, fc] - f) ** 2))), "n": len(points)}


def steady_points(log: LinkTwoLog, *, k: float, tail_s: float = 2.0) -> list[dict[str, float]]:
    """Friction at constant speed: mean k·i_meas over whole turns at the end of each hold or stair."""
    dt = float(np.median(np.diff(log.t)))
    out = []
    change = np.flatnonzero(np.diff(log.i_cmd) != 0) + 1
    bounds = np.r_[0, change, len(log.i_cmd)]
    for a, b in zip(bounds[:-1], bounds[1:]):
        if log.i_cmd[a] == 0:
            continue
        tail = slice(max(a, b - int(round(tail_s / dt))), b)
        th, om = log.theta[tail], log.omega[tail]
        turns = (th[-1] - th[0]) / (2 * np.pi)
        if abs(turns) < 1.0 or np.std(om) > 0.15 * abs(np.mean(om)):
            continue  # not spinning steadily
        n_whole = int(abs(turns))
        stop = np.flatnonzero(np.abs(th - th[0]) >= n_whole * 2 * np.pi)
        sel = slice(0, stop[0] if stop.size else len(th))
        out.append({"i_cmd": float(log.i_cmd[a]), "speed_rad_s": float(np.mean(om[sel])),
                    "i_meas": float(np.mean(log.i_meas[tail][sel])),
                    "friction_nm": float(k * np.mean(log.i_meas[tail][sel]))})
    return out


def torque_speed_limit(log: LinkTwoLog, *, margin_counts: float = 8.0, min_speed: float = 2.0) -> dict[str, object]:
    """Samples where the drive delivers less than commanded while moving the commanded way."""
    w = log.omega
    sat = (np.abs(log.i_cmd) > np.abs(log.i_meas) + margin_counts) & (np.sign(log.i_cmd) == np.sign(w)) & (np.abs(w) > min_speed)
    out: dict[str, object] = {"n": int(np.count_nonzero(sat))}
    for sign, name in ((1.0, "positive"), (-1.0, "negative")):
        m = sat & (np.sign(w) == sign)
        top = float(np.max(np.abs(w[np.sign(w) == sign]))) if np.any(np.sign(w) == sign) else float("nan")
        entry: dict[str, float | None] = {"top_speed_rad_s": top, "n": int(np.count_nonzero(m))}
        if np.count_nonzero(m) > 20:
            slope, icpt = np.polyfit(np.abs(w[m]), np.abs(log.i_meas[m]), 1)
            entry.update(current_at_zero_speed=float(icpt), slope_counts_per_rad_s=float(slope),
                         no_load_speed_rad_s=float(-icpt / slope) if slope < 0 else None,
                         speed_range=[float(np.abs(w[m]).min()), float(np.abs(w[m]).max())])
        out[name] = entry
    return out


def drive_curves(run_dir: Path, *, p2: float = DEFAULT_P2, p5: float = DEFAULT_P5, k: float = DEFAULT_K) -> dict[str, object]:
    """Powered hold run: torque-speed limit, steady-speed friction, powered coast-downs."""
    log = load_link_two(run_dir)
    coast = (log.i_cmd == 0) & (np.abs(log.omega) > 0.3)
    result = {
        "run": str(run_dir),
        "params": {"p2": p2, "p5": p5, "k": k},
        "shoulder_motion_deg": float(np.degrees(np.ptp(log.q1))),
        "torque_speed": torque_speed_limit(log),
        "steady": steady_points(log, k=k),
        "coast_powered": coast_energy_points(log, p2=p2, p5=p5, k=k, coast=log.i_cmd == 0, use_current=False),
        "coast_powered_mechanical": coast_energy_points(log, p2=p2, p5=p5, k=k, coast=log.i_cmd == 0, use_current=True),
        "drive_current_at_zero_command": bin_by_speed(log.omega[coast], k * log.i_meas[coast]),
    }
    result["fit_coast_powered"] = fit_friction(result["coast_powered"])
    result["fit_steady_and_coast"] = fit_friction(result["coast_powered"] + result["steady"])
    return result


def coast_curve(run_dir: Path, *, pi_log: dict[str, np.ndarray], p2: float = DEFAULT_P2, p5: float = DEFAULT_P5) -> dict[str, object]:
    """Unpowered coast-down: a hold run ended by the e-stop at speed, continued with the Pi log."""
    log = load_link_two(run_dir, pi_log=pi_log)
    run_end = float(load_link_two(run_dir).t[-1])
    moving = (np.abs(log.omega) > 0.3) & (log.t > run_end + 0.05)
    points = coast_energy_points(log, p2=p2, p5=p5, k=0.0, coast=log.t > run_end + 0.05, use_current=False)
    return {"run": str(run_dir), "params": {"p2": p2, "p5": p5},
            "shoulder_motion_deg": float(np.degrees(np.ptp(log.q1))),
            "top_speed_rad_s": float(np.max(np.abs(log.omega[moving]))) if np.any(moving) else 0.0,
            "coast_unpowered": points, "fit_coast_unpowered": fit_friction(points)}


def friction_model(v: np.ndarray, *, b: float, fc: float, fs: float = 0.0, vs: float = 1.6, eps: float = 0.05) -> np.ndarray:
    """Identified friction shape: viscous + Coulomb (+ velocity-strengthening term)."""
    return b * v + fc * np.tanh(v / eps) + fs * np.exp(-(v / vs) ** 2) * np.tanh(v / 0.02)


# ---------------------------------------------------------------- phone accelerometer

def read_phone_csv(path: Path) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Time and three acceleration axes from a phone CSV (phyphox and similar exports)."""
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        rows = list(csv.reader(handle, dialect))
    header = [h.strip() for h in rows[0]]
    data = np.array([[float(x.replace(",", ".")) if dialect.delimiter != "," else float(x) for x in r] for r in rows[1:] if len(r) == len(header)])
    tcol = next(i for i, h in enumerate(header) if h.lower().startswith("time"))
    acols = [i for i, h in enumerate(header) if i != tcol and "acc" in h.lower()][:3]
    if len(acols) < 3:
        acols = [i for i in range(len(header)) if i != tcol][:3]
    return data[:, tcol], data[:, acols], [header[i] for i in acols]


def band_rms(x: np.ndarray, dt: float, lo: float, hi: float) -> float:
    f = np.fft.rfftfreq(len(x), dt)
    spec = np.fft.rfft(x - np.mean(x))
    spec[(f < lo) | (f >= hi)] = 0.0
    return float(np.std(np.fft.irfft(spec, len(x))))


def phone_vibration(path: Path, *, idle_s: float, p4: float = 3.5863, residual_nm: float = 0.15,
                    bands: Sequence[tuple[float, float]] = ((0.3, 3.0), (3.0, 15.0), (15.0, 50.0))) -> dict[str, object]:
    """Base acceleration while idle (first ``idle_s``) and while the arm moves (the rest).

    The shoulder sees an extra torque of about (p4/g)·a when the base accelerates
    horizontally by a (m1·lc1 + m2·l1 = p4/g). Compared with the fit residual.
    """
    t, a, names = read_phone_csv(path)
    order = np.argsort(t)
    t, a = t[order] - t[order][0], a[order]
    dt = float(np.median(np.diff(t)))
    grid = np.arange(0.0, t[-1], dt)
    a = np.column_stack([np.interp(grid, t, a[:, j]) for j in range(3)])
    idle, active = grid < idle_s, grid >= idle_s + 2.0
    out: dict[str, object] = {"file": str(path), "sample_rate_hz": round(1.0 / dt, 1), "axes": names,
                              "idle_s": idle_s, "active_s": float(np.count_nonzero(active) * dt), "bands": []}
    for lo, hi in bands:
        if hi > 0.5 / dt:
            continue
        idle_rms = [band_rms(a[idle, j], dt, lo, hi) for j in range(3)] if np.count_nonzero(idle) > 2 / dt else [float("nan")] * 3
        act_rms = [band_rms(a[active, j], dt, lo, hi) for j in range(3)]
        horiz = float(np.hypot(act_rms[0], act_rms[1]))   # phone flat: x, y horizontal
        out["bands"].append({"band_hz": [lo, hi], "idle_rms_m_s2": idle_rms, "active_rms_m_s2": act_rms,
                             "horizontal_rms_m_s2": horiz,
                             "equivalent_shoulder_torque_nm": float(p4 / G * horiz),
                             "share_of_residual": float(p4 / G * horiz / residual_nm)})
    return out
