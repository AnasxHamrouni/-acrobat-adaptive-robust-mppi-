"""Closed-loop nominal MPPI: regulate, pump, or swing-up (planar then MuJoCo)."""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from acrobat.dynamics import AcrobatDynamics
from acrobat.mppi import MPPI, MPPIConfig
from acrobat.mppi_cost import make_cost, wrap_pi
from acrobat.plant import DEFAULT_PLANT_PATH, REPO_ROOT, load_plant
from acrobat.sim_env import AcrobatEnv, PlanarAcrobatEnv
from acrobat.sim_log import (
    CsvLogger,
    create_sim_run_directory,
    sim_metadata,
    write_json,
    write_sim_config_snapshot,
)
from acrobat.sim_metrics import planner_step_report, summarize_timeseries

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
    "best_cost",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=("regulate", "pump", "swingup"), default=None)
    parser.add_argument(
        "--config",
        type=Path,
        default=REPO_ROOT / "configs" / "sim" / "mppi_nominal.yaml",
    )
    parser.add_argument("--backend", choices=("planar", "mujoco"), default=None)
    parser.add_argument("--duration-s", type=float, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--no-delay", action="store_true")
    parser.add_argument("--encoder-noise", action="store_true")
    parser.add_argument("--data-root", type=Path, default=None)
    parser.add_argument("--no-plot", action="store_true")
    parser.add_argument("--n-samples", type=int, default=None)
    parser.add_argument("--horizon", type=int, default=None)
    parser.add_argument(
        "--device",
        choices=("cpu", "cuda"),
        default="cpu",
        help="cuda runs the fused rollout on the Jetson GPU (sm_72). cpu is NumPy.",
    )
    parser.add_argument(
        "--replay",
        type=Path,
        default=None,
        help="Replay a previous run directory (raw.csv) on the MuJoCo model. Skips MPPI.",
    )
    parser.add_argument(
        "--viewer",
        action="store_true",
        help="Open a MuJoCo 3D replay after the run (or of --replay). macOS GUI may need mjpython.",
    )
    parser.add_argument(
        "--video",
        action="store_true",
        help="Write replay.gif of the 3D robot following the logged q.",
    )
    args = parser.parse_args(argv)

    if args.replay is not None:
        return _replay_only(args)

    cfg = _load_config(args.config)
    plant_path = Path(cfg.get("plant", DEFAULT_PLANT_PATH))
    if not plant_path.is_absolute():
        plant_path = REPO_ROOT / plant_path
    plant = load_plant(plant_path)
    if bool(cfg.get("sample", False)):
        raise SystemExit("nominal MPPI forbids sample: true (use a later robust round)")

    task = args.task or str(cfg.get("task", "regulate"))
    backend = args.backend or str(cfg.get("backend", "planar"))
    seed = args.seed if args.seed is not None else int(cfg.get("seed", 0))
    delay = (not args.no_delay) and bool(cfg.get("delay", True))
    encoder_noise = bool(args.encoder_noise or cfg.get("encoder_noise", False))
    if args.duration_s is not None:
        duration = float(args.duration_s)
    else:
        task_durs = cfg.get("task_duration_s", {})
        duration = float(task_durs.get(task, cfg.get("duration_s", 4.0)))
    data_root = args.data_root or Path(cfg.get("data_root", "data/sim"))

    mppi_raw = dict(cfg.get("mppi", {}))
    if args.n_samples is not None:
        mppi_raw["n_samples"] = args.n_samples
    if args.horizon is not None:
        mppi_raw["horizon"] = args.horizon
    mppi_cfg = MPPIConfig.from_mapping(
        mppi_raw,
        sim_dt=plant.effects.timestep_s,
        tau_max=plant.tau_max_nm,
    )
    dyn = AcrobatDynamics.from_plant(plant)
    cost_cfg = dict(cfg.get("costs", {}))
    # Stage cost summed per control step, not per sim substep (see mppi_cost).
    stage_scale = 1.0 / mppi_cfg.substeps
    cost = make_cost(task, dyn, cost_cfg, stage_scale=stage_scale)
    device_eval = None
    device_label = "cpu"
    if args.device == "cuda":
        from acrobat.gpu_rollout import CudaRollout

        device_eval = CudaRollout(dyn, task, cost_cfg, stage_scale=stage_scale)
        prefix = plant.effects.delay_steps if delay else 0
        sim_steps = prefix + mppi_cfg.horizon * mppi_cfg.substeps
        device_eval.warmup(mppi_cfg.n_samples, sim_steps, mppi_cfg.sim_dt)
        device_label = f"cuda {device_eval.device_name}"
    controller = MPPI(dyn, mppi_cfg, cost, seed=seed, device_eval=device_eval)

    env = _make_env(backend, plant, delay=delay, encoder_noise=encoder_noise, seed=seed)
    q0 = np.zeros(2)
    if task == "regulate":
        q0 = np.array([0.0, 0.0])
    result = env.reset(q0, np.zeros(2))

    run = create_sim_run_directory(f"mppi_{task}", data_root=data_root)
    snapshot = {
        "task": task,
        "backend": backend,
        "config": str(args.config),
        "plant": str(plant_path),
        "seed": seed,
        "delay": delay,
        "encoder_noise": encoder_noise,
        "duration_s": duration,
        "device": device_label,
        "mppi": {
            "n_samples": mppi_cfg.n_samples,
            "horizon": mppi_cfg.horizon,
            "mppi_dt": mppi_cfg.mppi_dt,
            "substeps": mppi_cfg.substeps,
            "lam": mppi_cfg.lam,
            "sigma": mppi_cfg.sigma,
            "sigma_hold": mppi_cfg.sigma_hold,
            "hold_band": mppi_cfg.hold_band,
        },
        "sample": False,
    }
    write_sim_config_snapshot(run, snapshot)
    write_json(run.metadata_path, sim_metadata(run.test_name, extra=snapshot))

    steps = int(round(duration / plant.effects.timestep_s))
    sub = mppi_cfg.substeps
    times, qs, qds, qmeas, ucmd, uapp, energy, best = [], [], [], [], [], [], [], []

    def _record(res, u_c: float) -> None:
        times.append(res.time)
        qs.append(res.q)
        qds.append(res.qd)
        qmeas.append(res.q_meas)
        ucmd.append(u_c)
        uapp.append(res.u_applied)
        energy.append(float(dyn.energy(res.q, res.qd)))
        best.append(float(np.min(controller.last_costs)) if controller.last_costs.size else 0.0)

    _record(result, 0.0)
    u_c = 0.0
    k = 0
    # The first command pays one-time allocation. On the mode 6 run
    # mppi_regulate_233138 that call was step 0 at 25.4 ms, and it was the
    # only step over 20 ms. Time the periodic calls after this discarded one.
    rng_state = controller.rng.bit_generator.state
    controller.command(np.concatenate((result.q, result.qd)), env.delay.committed())
    controller.reset()
    controller.rng.bit_generator.state = rng_state
    planner_s: list[float] = []
    while k < steps:
        x = np.concatenate((result.q, result.qd))
        if encoder_noise:
            x = np.concatenate((result.q_meas, result.qd))
        t0 = time.perf_counter()
        u_c = controller.command(x, env.delay.committed())
        planner_s.append(time.perf_counter() - t0)
        for _ in range(sub):
            if k >= steps:
                break
            result = env.step(u_c)
            _record(result, u_c)
            k += 1

    q = np.vstack(qs)
    qd = np.vstack(qds)
    t = np.asarray(times)
    u_cmd = np.asarray(ucmd)
    u_applied = np.asarray(uapp)
    e = np.asarray(energy)
    q2_des = None
    if task == "regulate":
        q2_des = float(cfg.get("costs", {}).get("regulate", {}).get("q2_des", 0.25))
    summary = summarize_timeseries(
        t, q, qd, u_cmd, u_applied, e, dt=plant.effects.timestep_s, q2_des=q2_des
    )
    e1 = wrap_pi(q[:, 0] - np.pi)
    inverted_band = np.abs(e1) < 0.4
    planner = planner_step_report(np.asarray(planner_s))
    summary.update(
        {
            "task": task,
            "backend": backend,
            "planner_steps": planner,
            "u_cmd_max_abs": float(np.max(np.abs(u_cmd))),
            "inverted_cos": float(np.min(np.cos(q[:, 0]))),
            "energy_gain": float(e[-1] - e[0]),
            "inverted_time_s": float(np.mean(inverted_band) * (t[-1] - t[0]) if len(t) else 0.0),
            "device": device_label,
            "planner_warmup_discarded": 1,
        }
    )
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
                    "best_cost": best[i],
                }
            )
    if not args.no_plot:
        _plot(run.path / "timeseries.png", task, t, q, u_cmd, u_applied, e)

    if args.viewer or args.video:
        _visualize(q, plant.effects.timestep_s, run.path, viewer=args.viewer, video=args.video)

    print(
        f"{task}/{backend} finite={summary['finite']} "
        f"|u|_max={summary['u_cmd_max_abs']:.3g} energy_gain={summary['energy_gain']:.4g} "
        f"min_cos_q1={summary['inverted_cos']:.4g} inverted_time_s={summary['inverted_time_s']:.3g}"
    )
    if planner["p99_ms"] is None:
        print(f"  planner steps {planner['n']}  H1 FAIL")
    else:
        print(
            f"  planner device {device_label}  steps {planner['n']}  p50 {planner['p50_ms']:.3g} ms  "
            f"p99 {planner['p99_ms']:.3g} ms  max {planner['max_ms']:.3g} ms  "
            f"over_20ms {planner['n_over_20ms']} late {' '.join(str(i) for i in planner['late_steps']) or 'none'}  "
            f"H1 {'PASS' if planner['h1_pass'] else 'FAIL'}"
        )
    if q2_des is not None:
        print(f"  pd_q2_rms={summary.get('pd_q2_rms'):.4g}")
    print(f"wrote {run.path}")
    return 0 if summary["finite"] and summary["u_cmd_max_abs"] <= plant.tau_max_nm + 1e-6 else 1


def _visualize(q, dt: float, run_path: Path, *, viewer: bool, video: bool) -> None:
    from acrobat.sim_view import visualize_trajectory

    gif = run_path / "replay.gif" if video or viewer else None
    info = visualize_trajectory(
        q,
        dt,
        gif_path=gif if video or viewer else None,
        viewer=viewer,
        matplotlib_fallback=viewer,
    )
    if "gif" in info:
        print(f"3D replay gif {info['gif']}")
    if viewer and info.get("viewer"):
        print("closed MuJoCo Simulate replay")


def _replay_only(args: argparse.Namespace) -> int:
    from acrobat.sim_view import load_run_q, visualize_trajectory

    plant_cfg = _load_config(args.config)
    plant_path = Path(plant_cfg.get("plant", DEFAULT_PLANT_PATH))
    if not plant_path.is_absolute():
        plant_path = REPO_ROOT / plant_path
    plant = load_plant(plant_path)
    t, q = load_run_q(args.replay)
    dt = float(np.median(np.diff(t))) if len(t) > 1 else plant.effects.timestep_s
    run_path = args.replay if args.replay.is_dir() else args.replay.parent
    viewer = bool(args.viewer)
    video = bool(args.video or not args.viewer)
    gif = run_path / "replay.gif" if video else None
    info = visualize_trajectory(
        q,
        dt,
        plant=plant,
        gif_path=gif,
        viewer=viewer,
        matplotlib_fallback=viewer,
    )
    print(f"replay {len(q)} samples from {args.replay}")
    if "gif" in info:
        print(f"3D replay gif {info['gif']}")
    return 0


def _load_config(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


def _make_env(backend: str, plant, *, delay: bool, encoder_noise: bool, seed: int):
    if backend == "planar":
        return PlanarAcrobatEnv(
            plant, delay=delay, encoder_noise=encoder_noise, seed=seed
        )
    return AcrobatEnv(
        plant, delay=delay, encoder_noise=encoder_noise, sample=False, seed=seed
    )


def _plot(path: Path, task: str, t, q, u_cmd, u_applied, energy) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        return
    fig, axes = plt.subplots(3, 1, figsize=(8, 8), sharex=True)
    axes[0].plot(t, q[:, 0], label="q1")
    axes[0].plot(t, q[:, 1], label="q2")
    axes[0].axhline(np.pi, color="0.6", ls="--", lw=0.8, label="upright q1")
    axes[0].set_ylabel("rad")
    axes[0].legend()
    axes[0].set_title(f"MPPI {task}")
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
