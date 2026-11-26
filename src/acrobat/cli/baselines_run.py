"""Swing-up baselines in simulation: N (MPPI), E (energy, adapted) and X (Xin et al. 2012).

N and E use the shared LQR catch (``acrobat.balance``); X uses its paper's own LQR and switch rule.

Every run starts hanging with a small random offset (seeded) and lasts ``duration_s``.
Primary result: whether and when the arm reaches the top (shoulder within ``success.shoulder_deg``
of upright and link 2 within ``success.link2_deg`` of straight). Secondary: how long it stays
there. Writes one ``.npz`` per run, ``runs.json`` and ``summary.md`` under
``<data_root>/<date>/baselines_<time>/``.
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import replace
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from acrobat.balance import CatchConfig, UprightCatch, upright_error
from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_control import EnergyConfig, EnergySwingUp
from acrobat.energy_xin import XinConfig, XinEnergySwingUp
from acrobat.mppi import MPPI, MPPIConfig, RobustMPPI
from acrobat.mppi_cost import make_cost
from acrobat.plant import REPO_ROOT, AcrobatPlant, load_plant
from acrobat.sim_env import AcrobatEnv, PlanarAcrobatEnv

CONTROLLERS = ("N", "R", "E", "X")
CATCH_EVERY = 2  # sim steps per catch / energy update (250 Hz at 2 ms)


def _repo_path(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO_ROOT / p


def plant_variant(plant: AcrobatPlant, *, tip_g: float = 0.0, tip_r_m: float = 0.18, elbow_friction: float = 1.0) -> AcrobatPlant:
    """Optional point mass on link 2 at ``tip_r_m`` and scaled elbow Coulomb friction."""
    if tip_g > 0.0:
        dm = tip_g / 1000.0
        l2 = plant.link2
        m, lc = l2.mass_scale_kg, l2.com_m[0]
        mn = m + dm
        lcn = (m * lc + dm * tip_r_m) / mn
        add = m * (lc - lcn) ** 2 + dm * (tip_r_m - lcn) ** 2  # parallel axis: iyy and izz
        # -1e-7 on iyy: a flat link sits exactly on MuJoCo's A + B >= C limit (iyy = ixx + izz, iyy the
        # largest) and rounding can fail it; iyy does not enter the planar motion.
        inertia = replace(l2.inertia_used, iyy=l2.inertia_used.iyy + add - 1e-7, izz=l2.inertia_used.izz + add)
        plant = replace(plant, link2=replace(l2, mass_scale_kg=mn, com_m=(lcn, l2.com_m[1], l2.com_m[2]), inertia_used=inertia))
    if elbow_friction != 1.0:
        e = plant.effects
        plant = replace(plant, effects=replace(
            e, coulomb_elbow_nm=e.coulomb_elbow_nm * elbow_friction, stribeck_elbow_nm=e.stribeck_elbow_nm * elbow_friction))
    return plant


def apply_mismatch(plant: AcrobatPlant, *, torque_scale: float = 1.0, delay_s: float | None = None,
                   friction_scale: float = 1.0, tip_g: float = 0.0) -> AcrobatPlant:
    """The simulated robot's deviations from the model the controllers use.

    ``torque_scale``: the robot's drive delivers ``torque_scale`` times the commanded torque (a
    wrong torque constant). Its torque cap scales with it (the same 1024-count cap times the true
    constant); the controllers still clip their commands at the nominal cap.
    ``delay_s``: the robot's command delay; MPPI keeps planning with the nominal delay.
    ``friction_scale``: every friction term of the robot (shoulder, elbow and motor shaft:
    viscous, Coulomb and the velocity-strengthening term) times this factor; same shape.
    ``tip_g``: an unknown point mass on link 2 at 18 cm from the elbow (``plant_variant``).
    """
    if torque_scale <= 0.0:
        raise ValueError("torque_scale must be positive")
    if tip_g < 0.0:
        raise ValueError("tip_g must be >= 0")
    if tip_g > 0.0:
        plant = plant_variant(plant, tip_g=tip_g)
    if friction_scale < 0.0:
        raise ValueError("friction_scale must be >= 0")
    if friction_scale != 1.0:
        e, f = plant.effects, friction_scale
        plant = replace(plant, effects=replace(
            e, damping_shoulder_nms_rad=e.damping_shoulder_nms_rad * f, coulomb_shoulder_nm=e.coulomb_shoulder_nm * f,
            damping_elbow_nms_rad=e.damping_elbow_nms_rad * f, coulomb_elbow_nm=e.coulomb_elbow_nm * f,
            stribeck_elbow_nm=e.stribeck_elbow_nm * f, damping_motor_nms_rad=e.damping_motor_nms_rad * f,
            coulomb_motor_nm=e.coulomb_motor_nm * f, stribeck_motor_nm=e.stribeck_motor_nm * f))
    if delay_s is not None:
        if delay_s < 0.0:
            raise ValueError("delay_s must be >= 0")
        plant = replace(plant, effects=replace(plant.effects, delay_s=float(delay_s)))
    if torque_scale != 1.0:
        e = plant.effects
        plant = replace(plant, tau_max_nm=plant.tau_max_nm * torque_scale,
                        effects=replace(e, torque_gain=e.torque_gain * torque_scale))
    return plant


def run_one(job: dict[str, Any]) -> dict[str, Any]:
    cfg, ctl_name, seed, out = job["cfg"], job["controller"], job["seed"], Path(job["out"])
    plant = plant_variant(load_plant(_repo_path(cfg["plant"])), **job.get("variant", {}))
    # ``plant`` is the controllers' model; the simulated robot may deviate from it on purpose.
    true_plant = apply_mismatch(plant, **job.get("mismatch", {}))
    dyn = AcrobatDynamics.from_plant(plant)
    dt = plant.effects.timestep_s
    model_delay = plant.effects.delay_steps if bool(cfg.get("delay", True)) else 0
    rng = np.random.default_rng(seed)
    q0 = rng.uniform(-1.0, 1.0, size=2) * np.radians(float(cfg.get("initial_angle_deg", 5.0)))
    if cfg.get("backend", "mujoco") == "mujoco":
        env = AcrobatEnv(true_plant, delay=bool(cfg.get("delay", True)), encoder_noise=bool(cfg.get("encoder_noise", False)),
                         seed=seed, xml_path=out / f"model_{ctl_name}_{seed}.xml")
    else:
        env = PlanarAcrobatEnv(true_plant, delay=bool(cfg.get("delay", True)), encoder_noise=bool(cfg.get("encoder_noise", False)), seed=seed)
    res = env.reset(q0, np.zeros(2))
    catch = UprightCatch(dyn, CatchConfig.from_mapping(cfg.get("catch", {}))) if cfg.get("catch_enabled", True) else None

    mppi = energy = xin = None
    substeps = CATCH_EVERY
    if ctl_name == "N":
        mcfg_raw = yaml.safe_load(_repo_path(cfg["mppi_config"]).read_text())
        mcfg_raw["mppi"] = {**mcfg_raw["mppi"], **cfg.get("mppi_overrides", {})}
        mcfg = MPPIConfig.from_mapping(mcfg_raw["mppi"], sim_dt=dt, tau_max=plant.tau_max_nm)
        cost = make_cost("swingup", dyn, mcfg_raw["costs"], stage_scale=1.0 / mcfg.substeps)
        mppi = MPPI(dyn, mcfg, cost, seed=seed)
        substeps = mcfg.substeps
    elif ctl_name == "R":
        rob = cfg.get("robust", {})
        scales = [float(v) for v in rob.get("torque_scales", [1.0])]
        mcfg_raw = yaml.safe_load(_repo_path(cfg["mppi_config"]).read_text())
        mcfg_raw["mppi"] = {**mcfg_raw["mppi"], **cfg.get("mppi_overrides", {}), "n_samples": int(rob.get("n_samples", 96))}
        mcfg = MPPIConfig.from_mapping(mcfg_raw["mppi"], sim_dt=dt, tau_max=plant.tau_max_nm)
        cost = make_cost("swingup", dyn, mcfg_raw["costs"], stage_scale=1.0 / mcfg.substeps)
        ensemble = [AcrobatDynamics.from_plant(apply_mismatch(plant, torque_scale=v)) for v in scales]
        mppi = RobustMPPI(ensemble, mcfg, cost, seed=seed)
        substeps = mcfg.substeps
    elif ctl_name == "X":
        xin = XinEnergySwingUp(dyn, XinConfig.from_mapping(cfg.get("xin", {})))
        catch = None  # X balances with its own LQR and switching rule
    else:
        energy = EnergySwingUp(dyn, EnergyConfig.from_mapping(cfg.get("energy", {})))

    steps = int(round(float(cfg.get("duration_s", 20.0)) / dt))
    q = np.empty((steps, 2)); qd = np.empty((steps, 2)); u_log = np.empty(steps); mode = np.zeros(steps, dtype=np.int8)
    u = 0.0
    held = False
    ess: list[float] = []      # MPPI effective sample count per update (swing-up only)
    plan_u: list[float] = []   # MPPI commands, for smoothness
    for k in range(steps):
        x = np.concatenate((res.q_meas if cfg.get("encoder_noise") else res.q, res.qd))
        if k % CATCH_EVERY == 0 and catch is not None:
            was = held
            held = catch.update(x)
            if was and not held and mppi is not None:
                mppi.reset()
        if xin is not None:
            if k % CATCH_EVERY == 0:
                u = xin.command(x)
            held = xin.balancing
        elif held:
            if k % CATCH_EVERY == 0:
                u = catch.command(x)
        elif mppi is not None:
            if k % substeps == 0 or (k % CATCH_EVERY == 0 and mode[k - 1] == 1):
                # MPPI believes in the nominal delay: only its newest commands are in flight.
                pending = env.delay.committed()
                u = mppi.command(x, pending[len(pending) - model_delay:] if model_delay else pending[:0])
                w = mppi.last_weights
                ess.append(float(1.0 / np.sum(w * w)))
                plan_u.append(u)
        elif k % CATCH_EVERY == 0:
            u = energy.command(x)
        res = env.step(u)
        q[k], qd[k], u_log[k], mode[k] = res.q, res.qd, res.u_applied, int(held)

    t = (np.arange(steps) + 1) * dt
    err = np.array([upright_error(np.concatenate((a, b)))[:2] for a, b in zip(q, qd)])
    succ = cfg.get("success", {})
    at_top = (np.abs(err[:, 0]) < np.radians(float(succ.get("shoulder_deg", 10.0)))) & (
        np.abs(err[:, 1]) < np.radians(float(succ.get("link2_deg", 30.0))))
    longest = cur = 0
    for v in at_top:
        cur = cur + 1 if v else 0
        longest = max(longest, cur)
    c = dyn.motor_shaft_vector
    i_reach = int(np.argmax(at_top)) if at_top.any() else None
    name = f"{ctl_name}_seed{seed:02d}"
    np.savez_compressed(out / f"{name}.npz", t=t, q=q, qd=qd, u=u_log, mode=mode)
    (out / f"model_{ctl_name}_{seed}.xml").unlink(missing_ok=True)
    return {
        "controller": ctl_name, "seed": seed, "q0_deg": np.degrees(q0).round(2).tolist(),
        "reached": bool(at_top.any()), "t_reach_s": float(t[np.argmax(at_top)]) if at_top.any() else None,
        "longest_at_top_s": longest * dt, "at_top_at_end": bool(at_top[-1]),
        "time_at_top_s": float(at_top.sum() * dt), "catch_active_s": float(mode.sum() * dt),
        "caught": bool(mode.any()),
        "arrival_qd_rad_s": None if i_reach is None else np.abs(qd[i_reach]).round(3).tolist(),
        "motor_speed_max_rad_s": float(np.max(np.abs(qd @ c))), "u_rms_nm": float(np.sqrt(np.mean(u_log**2))),
        "ess_median": float(np.median(ess)) if ess else None,
        # rms change between successive MPPI commands (N·m per 20 ms): how jumpy the plan is
        "du_rms_nm": float(np.sqrt(np.mean(np.diff(plan_u) ** 2))) if len(plan_u) > 1 else None,
    }


def summarize(rows: list[dict[str, Any]], duration: float) -> str:
    lines = ["| Controller | Reached the top | Time to reach (s), median [min–max] | Longest at top (s), median [max] | At top at the end |",
             "|---|---|---|---|---|"]
    for ctl in sorted({r["controller"] for r in rows}):
        rs = [r for r in rows if r["controller"] == ctl]
        tr = [r["t_reach_s"] for r in rs if r["reached"]]
        lt = [r["longest_at_top_s"] for r in rs]
        reach = f"{len(tr)}/{len(rs)}"
        tcol = f"{np.median(tr):.1f} [{min(tr):.1f}–{max(tr):.1f}]" if tr else "–"
        lines.append(f"| {ctl} | {reach} | {tcol} | {np.median(lt):.2f} [{max(lt):.2f}] | {sum(r['at_top_at_end'] for r in rs)}/{len(rs)} |")
    lines.append(f"\n{len(rows)} runs of {duration:g} s.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", type=Path, default=REPO_ROOT / "configs" / "sim" / "baselines.yaml")
    ap.add_argument("--controllers", nargs="+", choices=CONTROLLERS, default=None)
    ap.add_argument("--seeds", type=int, default=None)
    ap.add_argument("--duration-s", type=float, default=None)
    ap.add_argument("--backend", choices=("mujoco", "planar"), default=None)
    ap.add_argument("--tip-g", type=float, default=0.0, help="point mass on link 2 at 18 cm (robot variant)")
    ap.add_argument("--elbow-friction", type=float, default=1.0, help="scale on elbow Coulomb friction (robot variant)")
    ap.add_argument("--no-catch", action="store_true")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    cfg = yaml.safe_load(args.config.read_text())
    for key, val in (("seeds", args.seeds), ("duration_s", args.duration_s), ("backend", args.backend)):
        if val is not None:
            cfg[key] = val
    if args.no_catch:
        cfg["catch_enabled"] = False
    controllers = args.controllers or cfg.get("controllers", list(CONTROLLERS))
    stamp = datetime.now()
    out = args.out or _repo_path(cfg.get("data_root", "data/sim")) / stamp.strftime("%Y-%m-%d") / f"baselines_{stamp:%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    variant = {"tip_g": args.tip_g, "elbow_friction": args.elbow_friction}
    jobs = [{"cfg": cfg, "controller": c, "seed": s, "out": str(out), "variant": variant}
            for c in controllers for s in range(int(cfg.get("seeds", 10)))]
    with Pool(min(args.jobs, len(jobs))) as pool:
        rows = []
        for r in pool.imap_unordered(run_one, jobs):
            rows.append(r)
            print(f"{r['controller']} seed {r['seed']:2d}: reached {r['reached']!s:5s} t {r['t_reach_s']}  "
                  f"longest at top {r['longest_at_top_s']:.2f} s  end {r['at_top_at_end']}", flush=True)
    rows.sort(key=lambda r: (r["controller"], r["seed"]))
    (out / "runs.json").write_text(json.dumps({"config": cfg, "variant": variant, "runs": rows}, indent=1))
    table = summarize(rows, float(cfg.get("duration_s", 20.0)))
    (out / "summary.md").write_text(table + "\n")
    print(table)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
