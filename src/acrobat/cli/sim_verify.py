"""Verify Acrobat sim: passive hang, open-loop delay, elbow PD, 2D vs MuJoCo match."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from acrobat.dynamics import AcrobatDynamics
from acrobat.plant import DEFAULT_PLANT_PATH, REPO_ROOT, load_plant, sample_plant
from acrobat.sim_env import AcrobatEnv, PlanarAcrobatEnv, match_accelerations
from acrobat.sim_log import (
    CsvLogger,
    create_sim_run_directory,
    sim_metadata,
    write_json,
    write_sim_config_snapshot,
)
from acrobat.sim_metrics import summarize_timeseries

CSV_FIELDS = (
    "t",
    "q1",
    "q2",
    "qd1",
    "qd2",
    "q1_meas",
    "q2_meas",
    "u_cmd",
    "u_applied",
    "energy",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("passive", "open_loop", "pd", "match"), required=True)
    parser.add_argument("--config", type=Path, default=REPO_ROOT / "configs" / "sim" / "nominal.yaml")
    parser.add_argument("--backend", choices=("planar", "mujoco"), default="planar")
    parser.add_argument("--duration-s", type=float, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--no-delay", action="store_true")
    parser.add_argument("--no-encoder-noise", action="store_true")
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--data-root", type=Path, default=None)
    parser.add_argument("--no-plot", action="store_true")
    args = parser.parse_args(argv)

    cfg = _load_config(args.config)
    plant_path = Path(cfg.get("plant", DEFAULT_PLANT_PATH))
    if not plant_path.is_absolute():
        plant_path = REPO_ROOT / plant_path
    plant = load_plant(plant_path)
    seed = args.seed if args.seed is not None else int(cfg.get("seed", 0))
    sample = bool(args.sample or cfg.get("sample", False))
    if sample:
        plant = sample_plant(plant, seed=seed)
    delay = (not args.no_delay) and bool(cfg.get("delay", True))
    encoder_noise = (not args.no_encoder_noise) and bool(cfg.get("encoder_noise", True))
    duration = float(args.duration_s if args.duration_s is not None else cfg.get("duration_s", 4.0))
    data_root = args.data_root or Path(cfg.get("data_root", "data/sim"))
    backend = args.backend
    if args.mode == "match":
        backend = "mujoco"
    if args.mode == "passive":
        delay = False
        encoder_noise = False
    elif args.mode == "pd":
        delay = False

    run = create_sim_run_directory(f"sim_{args.mode}", data_root=data_root)
    snapshot = {
        "mode": args.mode,
        "backend": backend,
        "config": str(args.config),
        "plant": str(plant_path),
        "seed": seed,
        "sample": sample,
        "delay": delay,
        "encoder_noise": encoder_noise,
        "duration_s": duration,
        "effects": {
            "delay_s": plant.effects.delay_s,
            "delay_steps": plant.effects.delay_steps if delay else 0,
            "torque_gain": plant.effects.torque_gain,
            "belt_efficiency": plant.effects.belt_efficiency,
            "damping": [
                plant.effects.damping_shoulder_nms_rad,
                plant.effects.damping_elbow_nms_rad,
            ],
        },
    }
    write_sim_config_snapshot(run, snapshot)
    write_json(run.metadata_path, sim_metadata(run.test_name, extra=snapshot))

    if args.mode == "match":
        summary = _run_match(plant, run)
        write_json(run.summary_path, summary)
        print(f"match rms={summary['rms']:.4g} max_abs={summary['max_abs']:.4g}")
        print(f"wrote {run.path}")
        return 0 if summary["rms"] < 1e-6 else 1

    if args.mode == "passive":
        q0 = np.array([0.25, 0.0])
        qd0 = np.zeros(2)
        integrator = "rk4"
        u_fn = lambda *_: 0.0
        q2_des = None
    elif args.mode == "open_loop":
        q0 = np.zeros(2)
        qd0 = np.zeros(2)
        integrator = "semi_implicit"
        u_fn = lambda t, *_: 1.0 if t >= 0.0 else 0.0
        q2_des = None
    else:
        q0 = np.zeros(2)
        qd0 = np.zeros(2)
        integrator = "semi_implicit"
        q2_des = 0.25
        kp, kd = 12.0, 1.2

        def u_fn(t, result, plant=plant):  # noqa: ARG001
            tau = kp * (q2_des - float(result.q_meas[1])) - kd * float(result.qd[1])
            return float(np.clip(tau, -plant.tau_max_nm, plant.tau_max_nm))

    env = _make_env(
        backend,
        plant,
        delay=delay,
        encoder_noise=encoder_noise,
        seed=seed,
        integrator=integrator,
    )
    dyn = AcrobatDynamics.from_plant(plant)
    result = env.reset(q0, qd0)
    steps = int(round(duration / plant.effects.timestep_s))
    times = []
    qs = []
    qds = []
    qmeas = []
    ucmd = []
    uapp = []
    energy = []

    def _record(res, u_c: float) -> None:
        times.append(res.time)
        qs.append(res.q)
        qds.append(res.qd)
        qmeas.append(res.q_meas)
        ucmd.append(u_c)
        uapp.append(res.u_applied)
        energy.append(float(dyn.energy(res.q, res.qd)))

    _record(result, 0.0)
    u_c = 0.0
    for _ in range(steps):
        u_c = float(u_fn(result.time, result))
        result = env.step(u_c)
        _record(result, u_c)

    q = np.vstack(qs)
    qd = np.vstack(qds)
    t = np.asarray(times)
    u_cmd = np.asarray(ucmd)
    u_applied = np.asarray(uapp)
    e = np.asarray(energy)
    summary = summarize_timeseries(
        t,
        q,
        qd,
        u_cmd,
        u_applied,
        e,
        dt=plant.effects.timestep_s,
        q2_des=q2_des,
    )
    summary["backend"] = backend
    summary["mode"] = args.mode
    write_json(run.summary_path, summary)

    with CsvLogger(run.csv_path, CSV_FIELDS) as log:
        qm = np.vstack(qmeas)
        for i in range(len(t)):
            log.write(
                {
                    "t": t[i],
                    "q1": q[i, 0],
                    "q2": q[i, 1],
                    "qd1": qd[i, 0],
                    "qd2": qd[i, 1],
                    "q1_meas": qm[i, 0],
                    "q2_meas": qm[i, 1],
                    "u_cmd": u_cmd[i],
                    "u_applied": u_applied[i],
                    "energy": e[i],
                }
            )

    if not args.no_plot:
        _plot(run.path / "timeseries.png", args.mode, t, q, u_cmd, u_applied, e)

    print(f"{args.mode} hanging_rms={summary['hanging_residual_rms']:.4g} finite={summary['finite']}")
    if "energy" in summary:
        print(f"  energy max_abs_drift={summary['energy']['max_abs_drift']:.4g}")
    if summary.get("delay_onset_s") is not None:
        print(f"  delay_onset_s={summary['delay_onset_s']:.4g}")
    if q2_des is not None:
        print(f"  pd_q2_rms={summary['pd_q2_rms']:.4g}")
    print(f"wrote {run.path}")
    return 0 if summary["finite"] else 1


def _load_config(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


def _make_env(
    backend: str,
    plant,
    *,
    delay: bool,
    encoder_noise: bool,
    seed: int,
    integrator: str,
):
    if backend == "planar":
        return PlanarAcrobatEnv(
            plant,
            delay=delay,
            encoder_noise=encoder_noise,
            seed=seed,
            integrator=integrator,
        )
    return AcrobatEnv(plant, delay=delay, encoder_noise=encoder_noise, seed=seed)


def _run_match(plant, run) -> dict[str, Any]:
    result = match_accelerations(plant, n=32, seed=0, xml_path=run.path / "match.xml")
    err = result.pop("err")
    result.pop("q")
    result.pop("qd")
    result.pop("u")
    np.savez(run.path / "match_err.npz", err=err)
    result["ok"] = result["rms"] < 1e-6
    return result


def _plot(path: Path, mode: str, t, q, u_cmd, u_applied, energy) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        return
    fig, axes = plt.subplots(3, 1, figsize=(8, 8), sharex=True)
    axes[0].plot(t, q[:, 0], label="q1")
    axes[0].plot(t, q[:, 1], label="q2")
    axes[0].set_ylabel("rad")
    axes[0].legend()
    axes[0].set_title(mode)
    axes[1].plot(t, u_cmd, label="u_cmd")
    axes[1].plot(t, u_applied, label="u_applied")
    axes[1].set_ylabel("N·m")
    axes[1].legend()
    axes[2].plot(t, energy)
    axes[2].set_ylabel("energy")
    axes[2].set_xlabel("t (s)")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
