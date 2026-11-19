"""Static torque calibration of the drive with a spring scale (test D1).

Link 1 is clamped hanging; link 2 hangs down and is tied at radius r from the elbow axis by a
horizontal string to a spring scale fixed to the frame. The motor pulls against the string at
increasing current levels; the operator reads the scale during each hold and types the value.

At each level, in steady state (no motion), with link 2's absolute angle φ from hanging:

    k · i_meas = s · F · r · cos φ + p5 · sin φ,      s = sign of the command

(the motor torque balances the string and link 2's gravity; F = scale mass × g). This gives the
torque per count k directly, its linearity, the current the drive actually delivers at
standstill (i_meas against i_cmd) and the difference between the directions, independently of
the dynamic identification.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

from acrobat.exceptions import SafetyError
from acrobat.identify.rig import EncoderSource, Limits, MotorLike, hold_schedule, load_run, run_schedule

G = 9.81
SESSION_FILE = "session.json"
DEFAULT_LEVELS = (50, 100, 150, 200, 300, 400, 500, 600, 800, 1000)


def run_session(
    motor: MotorLike,
    source: EncoderSource,
    *,
    out_dir: Path,
    levels: Sequence[int],
    direction: int,
    radius_m: float,
    read_fn: Callable[[int, float], float | None],
    limits: Limits,
    hold_s: float = 4.0,
    rest_s: float = 2.0,
    repeat: int = 1,
    k_guess: float = 0.00223,
    announce: Callable[[str], None] = print,
    **run_kwargs: Any,
) -> dict[str, Any]:
    """Run each level as its own short hold (motor stopped between levels), ask for the reading."""
    if direction not in (1, -1):
        raise SafetyError("direction must be +1 or -1")
    if radius_m <= 0.02:
        raise SafetyError("radius_m must be the string's distance from the elbow axis (> 2 cm)")
    if any(int(lv) <= 0 for lv in levels):
        raise SafetyError("levels are positive counts; the sign comes from --direction")
    out_dir.mkdir(parents=True, exist_ok=False)
    session: dict[str, Any] = {"test": "torque_cal", "direction": direction, "radius_m": radius_m, "hold_s": hold_s,
                               "levels": [int(v) for v in levels], "repeat": repeat, "entries": []}
    path = out_dir / SESSION_FILE

    def save() -> None:
        path.write_text(json.dumps(session, indent=2), encoding="utf-8")

    save()
    for rep in range(repeat):
        for level in levels:
            iq = direction * int(level)
            expect = k_guess * level / radius_m / G
            announce(f"[{rep + 1}/{repeat}] {iq:+d} counts: expect about {expect:.2f} kg on the scale. "
                     f"Read it during the last 2 s of the {hold_s:g} s hold.")
            res = run_schedule(motor, source, hold_schedule([iq], hold_s=hold_s, rest_s=rest_s, lead_s=0.5),
                               out_dir / f"level_r{rep}_{iq:+05d}", mode="torque_cal", limits=limits, **run_kwargs)
            entry: dict[str, Any] = {"rep": rep, "iq_cmd": iq, "run_dir": res.run_dir.name, "aborted": res.aborted}
            session["entries"].append(entry)
            if res.aborted is not None:
                save()
                announce(f"aborted: {res.aborted}. Session stopped; check the string and the clamp.")
                session["stopped"] = res.aborted
                save()
                return session
            entry["scale_kg"] = read_fn(iq, expect)
            save()
            if entry["scale_kg"] is None and session.get("stop_requested"):
                return session
    return session


def _hold_window(cmd: dict[str, np.ndarray], iq: int, last_s: float) -> np.ndarray:
    seg = cmd["segment"].astype(str)
    t = cmd["t_send_ns"].astype(float) / 1e9
    hold = seg == f"hold{iq:+d}"
    if not np.any(hold):
        return hold
    return hold & (t >= t[hold].max() - last_s)


def analyze_sessions(session_dirs: Sequence[Path], *, p5: float = 0.118, k_ref: float = 0.00223, last_s: float = 2.0,
                     track_tol: float = 0.95) -> dict[str, Any]:
    """Per-level torque, measured current and tracking; fits of k (all, per direction, with offset)."""
    points: list[dict[str, Any]] = []
    for sd in session_dirs:
        sd = Path(sd)
        sess = json.loads((sd / SESSION_FILE).read_text())
        r = float(sess["radius_m"])
        for e in sess["entries"]:
            if e.get("aborted") or e.get("scale_kg") is None:
                continue
            _, cmd, _ = load_run(sd / e["run_dir"])
            w = _hold_window(cmd, int(e["iq_cmd"]), last_s)
            if np.count_nonzero(w) < 5:
                continue
            i_meas = float(np.mean(cmd["current_raw"][w]))
            phi = float(np.mean(cmd["q1_rad"][w] + cmd["q2_rad"][w]))
            sgn = float(np.sign(e["iq_cmd"]))
            force = float(e["scale_kg"]) * G
            torque = sgn * force * r * np.cos(phi) + p5 * np.sin(phi)
            points.append({"session": sd.name, "rep": e["rep"], "iq_cmd": int(e["iq_cmd"]), "i_meas": i_meas,
                           "i_meas_std": float(np.std(cmd["current_raw"][w])), "tracking": i_meas / float(e["iq_cmd"]),
                           "scale_kg": float(e["scale_kg"]), "phi_deg": float(np.degrees(phi)), "torque_nm": float(torque),
                           "k_point": float(torque / i_meas) if abs(i_meas) > 1e-9 else None})
    if len(points) < 2:
        raise ValueError("need at least two readings")
    i = np.array([p["i_meas"] for p in points]); tq = np.array([p["torque_nm"] for p in points])

    def fit(mask: np.ndarray, offset: bool) -> dict[str, float] | None:
        if np.count_nonzero(mask) < (3 if offset else 2):
            return None
        a = np.column_stack([i[mask], np.ones(np.count_nonzero(mask))]) if offset else i[mask][:, None]
        th, *_ = np.linalg.lstsq(a, tq[mask], rcond=None)
        res = tq[mask] - a @ th
        ss = float(np.sum((tq[mask] - tq[mask].mean()) ** 2))
        out = {"k_nm_per_count": float(th[0]), "rms_nm": float(np.sqrt(np.mean(res**2))), "n": int(np.count_nonzero(mask)),
               "r2": float(1.0 - np.sum(res**2) / ss) if ss > 0 else 1.0, "max_abs_residual_nm": float(np.max(np.abs(res)))}
        if offset:
            out["offset_nm"] = float(th[1])
        return out

    allm = np.ones(len(i), bool); pos = i > 0; neg = i < 0
    tracking = sorted({p["iq_cmd"]: p["tracking"] for p in points}.items())
    saturated = [p for p in points if p["tracking"] < track_tol]
    return {
        "params": {"p5_nm": p5, "k_ref_nm_per_count": k_ref, "window_s": last_s},
        "points": points,
        "fit_all_through_origin": fit(allm, False),
        "fit_positive": fit(pos, True), "fit_negative": fit(neg, True),
        "k_vs_identified": (fit(allm, False)["k_nm_per_count"] / k_ref) if fit(allm, False) else None,
        "tracking_by_command": tracking,
        "standstill_current": {
            "max_measured_counts": float(np.max(np.abs(i))),
            "max_torque_nm": float(np.max(np.abs(tq))),
            "first_saturated_command": (min(abs(p["iq_cmd"]) for p in saturated) if saturated else None),
            "note": f"saturated = measured current below {track_tol:.0%} of the command",
        },
    }
