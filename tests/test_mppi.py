"""Nominal MPPI: softmax, delay prefix, clip, regulate smoke."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from acrobat.dynamics import AcrobatDynamics
from acrobat.mppi import MPPI, MPPIConfig, build_sim_controls, softmax_weights
from acrobat.mppi_cost import make_cost, wrap_pi
from acrobat.plant import load_plant
from acrobat.sim_metrics import planner_step_report
from acrobat.sim_env import DelayFIFO, PlanarAcrobatEnv

ROOT = Path(__file__).resolve().parents[1]
PLANT = ROOT / "params" / "acrobat_plant.yaml"


def test_planner_step_report_h1_lines() -> None:
    fast = np.full(100, 0.010)
    assert planner_step_report(fast)["h1_pass"] is True
    slow = np.full(100, 0.016)
    slow_report = planner_step_report(slow)
    assert slow_report["n_over_20ms"] == 0
    assert slow_report["h1_pass"] is False
    one_late = np.concatenate((np.full(99, 0.010), np.array([0.021])))
    report = planner_step_report(one_late)
    assert report["n_over_20ms"] == 1
    assert report["late_steps"] == [99]
    assert report["h1_pass"] is False
    assert planner_step_report(fast)["late_steps"] == []
    assert planner_step_report(np.array([]))["h1_pass"] is False


def test_softmax_weights_sum_to_one() -> None:
    w = softmax_weights(np.array([1.0, 2.0, 0.5, 4.0]), lam=0.7)
    assert w.shape == (4,)
    assert w.sum() == pytest.approx(1.0)
    assert np.argmax(w) == 2


def test_softmax_ignores_nonfinite() -> None:
    w = softmax_weights(np.array([1.0, np.inf, 0.2, np.nan]), lam=0.5)
    assert w.sum() == pytest.approx(1.0)
    assert w[1] == pytest.approx(0.0)
    assert w[3] == pytest.approx(0.0)
    assert np.argmax(w) == 2


def test_delay_prefix_identical_across_samples() -> None:
    committed = np.array([0.1, -0.2, 0.3])
    sampled = np.array([[1.0, 2.0], [3.0, 4.0], [-1.0, 0.5]])
    u = build_sim_controls(committed, sampled, substeps=2)
    assert u.shape == (3, 3 + 4)
    assert np.allclose(u[:, :3], committed)
    assert np.allclose(u[0, 3:], [1.0, 1.0, 2.0, 2.0])


def test_fifo_committed_order() -> None:
    fifo = DelayFIFO(3)
    fifo.push(1.0)
    fifo.push(2.0)
    fifo.push(3.0)
    # next applied are the three values currently queued (oldest first)
    c = fifo.committed()
    assert c.shape == (3,)
    applied = fifo.push(9.0)
    assert applied == pytest.approx(c[0])


def test_mppi_clips_tau_max() -> None:
    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    cfg = MPPIConfig(
        n_samples=32,
        horizon=8,
        mppi_dt=0.02,
        lam=0.5,
        sigma=5.0,
        tau_max=plant.tau_max_nm,
        sim_dt=plant.effects.timestep_s,
    )
    cost = make_cost("regulate", dyn, {"q2_des": 0.25, "w_q2": 1.0, "w_q1": 0.0, "w_qd": 0.0, "w_u": 0.0, "w_term": 0.0})
    mppi = MPPI(dyn, cfg, cost, seed=0)
    env = PlanarAcrobatEnv(plant, delay=True, encoder_noise=False, seed=0)
    env.reset()
    u = mppi.command(env.x, env.delay.committed())
    assert abs(u) <= plant.tau_max_nm + 1e-9
    assert mppi.last_u_sim is not None
    assert np.max(np.abs(mppi.last_u_sim)) <= plant.tau_max_nm + 1e-9
    d = plant.effects.delay_steps
    assert np.allclose(mppi.last_u_sim[:, :d], mppi.last_u_sim[0, :d])


def test_wrap_pi() -> None:
    assert wrap_pi(np.array(np.pi + 0.1)) == pytest.approx(-np.pi + 0.1, abs=1e-8)


def test_swingup_cost_lower_at_upright() -> None:
    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    cost = make_cost("swingup", dyn, {})
    u = np.zeros((1, 12))
    hang = dyn.rollout(np.zeros((1, 4)), u, plant.effects.timestep_s, command=True)
    up = dyn.rollout(np.array([[np.pi, 0.0, 0.0, 0.0]]), u, plant.effects.timestep_s, command=True)
    assert float(cost(up, u)[0]) < float(cost(hang, u)[0])


def test_regulate_planar_smoke() -> None:
    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    cfg = MPPIConfig(
        n_samples=96,
        horizon=20,
        mppi_dt=0.02,
        lam=0.4,
        sigma=0.9,
        tau_max=plant.tau_max_nm,
        sim_dt=plant.effects.timestep_s,
    )
    cost = make_cost(
        "regulate",
        dyn,
        {
            "q2_des": 0.25,
            "w_q1": 0.3,
            "w_q2": 12.0,
            "w_qd": 0.03,
            "w_u": 0.002,
            "w_term": 8.0,
        },
    )
    mppi = MPPI(dyn, cfg, cost, seed=1)
    env = PlanarAcrobatEnv(plant, delay=True, encoder_noise=False, seed=1)
    result = env.reset()
    q2_des = 0.25
    # The remote drive shares torque across both joints, so the elbow settles later.
    duration = 3.2
    steps = int(round(duration / plant.effects.timestep_s))
    sub = cfg.substeps
    k = 0
    q2_hist = []
    while k < steps:
        u = mppi.command(np.concatenate((result.q, result.qd)), env.delay.committed())
        for _ in range(sub):
            if k >= steps:
                break
            result = env.step(u)
            q2_hist.append(result.q[1])
            k += 1
            assert abs(result.u_cmd) <= plant.tau_max_nm + 1e-9
            assert np.all(np.isfinite(result.q))
    q2 = np.asarray(q2_hist)
    tail = q2[int(0.7 * len(q2)) :]
    assert np.mean(np.abs(tail - q2_des)) < np.mean(np.abs(q2[:20] - q2_des)) + 0.05
    assert np.mean(np.abs(tail - q2_des)) < 0.22


def test_mppi_mujoco_smoke(tmp_path: Path) -> None:
    pytest.importorskip("mujoco")
    from acrobat.sim_env import AcrobatEnv

    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    cfg = MPPIConfig(
        n_samples=24,
        horizon=6,
        mppi_dt=0.02,
        lam=0.5,
        sigma=0.5,
        tau_max=plant.tau_max_nm,
        sim_dt=plant.effects.timestep_s,
    )
    cost = make_cost("regulate", dyn, {"q2_des": 0.2, "w_q2": 8.0, "w_q1": 0.2, "w_qd": 0.02, "w_u": 0.002, "w_term": 2.0})
    mppi = MPPI(dyn, cfg, cost, seed=0)
    env = AcrobatEnv(
        plant,
        delay=True,
        encoder_noise=False,
        sample=False,
        xml_path=tmp_path / "acrobat.xml",
        seed=0,
    )
    result = env.reset()
    for _ in range(3):
        u = mppi.command(np.concatenate((result.q, result.qd)), env.delay.committed())
        for _s in range(cfg.substeps):
            result = env.step(u)
            assert np.all(np.isfinite(result.q))
            assert abs(u) <= plant.tau_max_nm + 1e-9


def test_pump_energy_rises_vs_passive() -> None:
    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    cfg = MPPIConfig(
        n_samples=96,
        horizon=20,
        mppi_dt=0.02,
        lam=0.5,
        sigma=0.8,
        tau_max=plant.tau_max_nm,
        sim_dt=plant.effects.timestep_s,
    )
    cost = make_cost("pump", dyn, {})
    mppi = MPPI(dyn, cfg, cost, seed=3)
    env = PlanarAcrobatEnv(plant, delay=True, encoder_noise=False, seed=3)
    result = env.reset()
    duration = 1.2
    steps = int(round(duration / plant.effects.timestep_s))
    k = 0
    e_ctrl = []
    while k < steps:
        u = mppi.command(np.concatenate((result.q, result.qd)), env.delay.committed())
        for _ in range(cfg.substeps):
            if k >= steps:
                break
            result = env.step(u)
            e_ctrl.append(float(dyn.energy(result.q, result.qd)))
            k += 1
            assert np.all(np.isfinite(result.q))
            assert abs(result.u_cmd) <= plant.tau_max_nm + 1e-9

    env_p = PlanarAcrobatEnv(plant, delay=True, encoder_noise=False, seed=3)
    res_p = env_p.reset()
    e_pass = []
    for _ in range(steps):
        res_p = env_p.step(0.0)
        e_pass.append(float(dyn.energy(res_p.q, res_p.qd)))
    gain_ctrl = float(e_ctrl[-1] - e_ctrl[0])
    gain_pass = float(e_pass[-1] - e_pass[0])
    assert np.isfinite(gain_ctrl)
    assert gain_ctrl > gain_pass + 0.02


def test_cli_rejects_sample_true(tmp_path: Path) -> None:
    from acrobat.cli.mppi_run import main

    cfg = tmp_path / "sampled.yaml"
    cfg.write_text("sample: true\nplant: params/acrobat_plant.yaml\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="sample"):
        main(["--config", str(cfg), "--data-root", str(tmp_path), "--no-plot"])


def test_cli_regulate_short(tmp_path: Path) -> None:
    from acrobat.cli.mppi_run import main

    rc = main(
        [
            "--task",
            "regulate",
            "--backend",
            "planar",
            "--duration-s",
            "0.4",
            "--n-samples",
            "32",
            "--horizon",
            "8",
            "--data-root",
            str(tmp_path),
            "--no-plot",
            "--seed",
            "0",
        ]
    )
    assert rc == 0
    summaries = list(tmp_path.rglob("summary.json"))
    assert summaries


def test_cuda_param_block_matches_remote_plant() -> None:
    from acrobat.gpu_rollout import PARAM_COUNT, PARAM_NAMES, pack_cuda_params

    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    packed = pack_cuda_params(
        dyn,
        "regulate",
        {"regulate": {"q2_des": 0.25, "w_q2": 10.0}},
    )
    assert packed.shape == (PARAM_COUNT,)
    assert packed.dtype == np.float32
    assert packed[PARAM_NAMES.index("b0")] == pytest.approx(1.0)
    assert packed[PARAM_NAMES.index("b1_in")] == pytest.approx(1.0)
    assert packed[PARAM_NAMES.index("c0")] == pytest.approx(1.0)
    assert packed[PARAM_NAMES.index("rotor_inertia")] == pytest.approx(5.5e-4)
    assert packed[PARAM_NAMES.index("task")] == pytest.approx(0.0)
    assert packed[PARAM_NAMES.index("w_q2")] == pytest.approx(10.0)
    assert packed[PARAM_NAMES.index("e_hang")] == pytest.approx(float(dyn.potential(np.zeros(2))))


def test_command_uses_device_costs(monkeypatch: pytest.MonkeyPatch) -> None:
    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    cfg = MPPIConfig(
        n_samples=4,
        horizon=3,
        mppi_dt=0.02,
        lam=0.5,
        sigma=0.0,
        tau_max=plant.tau_max_nm,
        sim_dt=0.01,
    )
    seen: dict[str, object] = {}

    class Eval:
        def costs(self, x0, controls, dt):
            seen["x0"] = np.asarray(x0).copy()
            seen["controls"] = np.asarray(controls).copy()
            seen["dt"] = float(dt)
            return np.zeros(controls.shape[0])

    def boom(self, *args, **kwargs):
        raise AssertionError("cpu rollout")

    monkeypatch.setattr(AcrobatDynamics, "rollout", boom)
    controller = MPPI(dyn, cfg, make_cost("regulate", dyn, {}), seed=0, device_eval=Eval())
    u = controller.command(np.zeros(4), np.zeros(0))
    assert np.isfinite(u)
    controls = seen["controls"]
    assert isinstance(controls, np.ndarray)
    assert controls.shape == (4, 6)
    assert seen["dt"] == pytest.approx(0.01)


def test_cuda_rollout_matches_numpy_cost() -> None:
    from acrobat.gpu_rollout import CudaRollout, nvcc_path

    if nvcc_path() is None:
        pytest.skip("nvcc not installed")
    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    costs = {
        "regulate": {
            "q2_des": 0.25,
            "w_q1": 0.5,
            "w_q2": 10.0,
            "w_qd": 0.04,
            "w_u": 0.003,
            "w_term": 6.0,
        }
    }
    cuda = CudaRollout(dyn, "regulate", costs)
    rng = np.random.default_rng(0)
    n, steps = 8, 20
    x0 = np.array([0.2, -0.1, 0.05, -0.02])
    controls = rng.normal(scale=0.4, size=(n, steps))
    got = cuda.costs(x0, controls, 0.002)
    traj = dyn.rollout(
        np.broadcast_to(x0, (n, 4)).copy(),
        controls,
        0.002,
        method="semi_implicit",
        command=True,
    )
    expect = make_cost("regulate", dyn, costs)(traj, controls)
    assert np.all(np.isfinite(got))
    np.testing.assert_allclose(got, expect, rtol=1e-2, atol=1e-2)
    exploded = cuda.costs(np.array([0.0, 0.0, 100.0, 0.0]), np.zeros((2, 4)), 0.002)
    assert np.all(~np.isfinite(exploded))


CONFIG = ROOT / "configs" / "sim" / "mppi_nominal.yaml"
OLD_PER_SUBSTEP_COSTS = {
    "regulate": {"q2_des": 0.25, "w_q1": 0.5, "w_q2": 10.0, "w_qd": 0.04, "w_u": 0.003, "w_term": 6.0},
    "pump": {"w_hang": 1.0, "w_energy": 1.2, "w_qd": 0.002, "e_max": 8.0, "w_u": 0.0004, "w_term": 4.0},
    "swingup": {
        "w_q1": 6.0,
        "w_q2": 3.0,
        "w_qd": 0.004,
        "w_qd_hold": 0.45,
        "w_energy": 0.8,
        "w_over": 0.12,
        "w_u": 0.0004,
        "w_term": 40.0,
    },
}
OLD_LAM = 0.45


def _rollout_batch(dyn: AcrobatDynamics, x0: np.ndarray, controls: np.ndarray, dt: float) -> np.ndarray:
    n = controls.shape[0]
    return dyn.rollout(np.broadcast_to(x0, (n, 4)).copy(), controls, dt, method="semi_implicit", command=True)


@pytest.mark.parametrize("task", ["regulate", "pump", "swingup"])
def test_per_step_config_keeps_sample_weights(task: str) -> None:
    """Rescaled config (stage / substeps, lam and terminal / substeps) weights samples as before."""
    import yaml

    cfg = yaml.safe_load(CONFIG.read_text())
    plant = load_plant(PLANT)
    dyn = AcrobatDynamics.from_plant(plant)
    substeps = int(round(cfg["mppi"]["mppi_dt"] / plant.effects.timestep_s))
    rng = np.random.default_rng(4)
    controls = np.repeat(rng.normal(scale=1.0, size=(64, 8)), substeps, axis=1)
    x0 = np.array([2.6, 0.3, 1.5, -2.0]) if task == "swingup" else np.array([0.4, -0.2, 0.8, 0.5])
    traj = _rollout_batch(dyn, x0, controls, plant.effects.timestep_s)

    old = make_cost(task, dyn, OLD_PER_SUBSTEP_COSTS)(traj, controls)
    new = make_cost(task, dyn, cfg["costs"], stage_scale=1.0 / substeps)(traj, controls)
    np.testing.assert_allclose(new, old / substeps, rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(
        softmax_weights(new, cfg["mppi"]["lam"]),
        softmax_weights(old, OLD_LAM),
        rtol=1e-9,
        atol=1e-12,
    )


@pytest.mark.parametrize("task", ["regulate", "pump", "swingup"])
def test_cuda_rollout_matches_numpy_cost_all_tasks(task: str) -> None:
    """FP32 kernel vs NumPy on the identified plant (friction, remote drive, rotor), every task."""
    import yaml

    from acrobat.gpu_rollout import CudaRollout, nvcc_path

    if nvcc_path() is None:
        pytest.skip("nvcc not installed")
    cfg = yaml.safe_load(CONFIG.read_text())
    plant = load_plant(PLANT)
    from dataclasses import replace

    # Exercise every friction path of the kernel, whatever the identified plant has (fc1 is ~0).
    dyn = replace(AcrobatDynamics.from_plant(plant), fc1=0.02, motor_damping=0.002, motor_coulomb=0.03)
    assert dyn.fc1 > 0.0 and dyn.b2 > 0.0 and dyn.motor_coulomb > 0.0
    # velocity-strengthening friction and the voltage limit (controls of ~1 N*m hit it)
    assert dyn.fs2 != 0.0 and dyn.fsm != 0.0 and dyn.stall_torque > 0.0
    dt = plant.effects.timestep_s
    stage_scale = 0.1
    cuda = CudaRollout(dyn, task, cfg["costs"], stage_scale=stage_scale)
    rng = np.random.default_rng(7)
    n, steps = 64, 200
    controls = rng.normal(scale=1.0, size=(n, steps))
    x0 = np.array([2.6, 0.3, 1.5, -2.0]) if task == "swingup" else np.array([0.2, -0.1, 0.05, -0.02])
    got = cuda.costs(x0, controls, dt)
    expect = make_cost(task, dyn, cfg["costs"], stage_scale=stage_scale)(_rollout_batch(dyn, x0, controls, dt), controls)
    assert np.all(np.isfinite(got))
    np.testing.assert_allclose(got, expect, rtol=2e-3, atol=2e-3)
    # Same ranking of samples is what MPPI actually uses.
    lam = float(cfg["mppi"]["lam"])
    np.testing.assert_allclose(softmax_weights(got, lam), softmax_weights(expect, lam), atol=5e-3)
