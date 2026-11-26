"""Deliberate model mismatch: the simulated robot deviates, the controllers keep the nominal model."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

from acrobat.cli.baselines_run import apply_mismatch, run_one
from acrobat.cli.mismatch_sweep import wilson
from acrobat.dynamics import AcrobatDynamics
from acrobat.plant import load_plant

ROOT = Path(__file__).resolve().parents[1]
PLANT = ROOT / "params" / "acrobat_plant.yaml"


@pytest.fixture(scope="module")
def plant():
    return load_plant(PLANT)


def test_torque_scale_changes_only_the_robot_drive(plant) -> None:
    weak = apply_mismatch(plant, torque_scale=0.6)
    nominal, robot = AcrobatDynamics.from_plant(plant), AcrobatDynamics.from_plant(weak)
    qd = np.array([0.0, 0.5])
    assert robot.apply_input(1.0, qd) == pytest.approx(0.6 * nominal.apply_input(1.0, qd))
    # Cap: the same command limit times the true constant.
    assert weak.tau_max_nm == pytest.approx(0.6 * plant.tau_max_nm)
    strong = AcrobatDynamics.from_plant(apply_mismatch(plant, torque_scale=1.2))
    assert strong.apply_input(plant.tau_max_nm, np.zeros(2)) == pytest.approx(1.2 * plant.tau_max_nm)
    # Everything else is untouched, and the original plant is unchanged.
    assert weak.link2 == plant.link2 and plant.effects.torque_gain == 1.0
    assert apply_mismatch(plant) is plant
    with pytest.raises(ValueError):
        apply_mismatch(plant, torque_scale=0.0)


def test_run_one_applies_the_mismatch_to_the_robot_only(tmp_path) -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "sim" / "baselines.yaml").read_text())
    cfg.update(backend="planar", duration_s=3.0, plant=str(PLANT))
    job = {"cfg": cfg, "controller": "E", "seed": 0, "out": str(tmp_path), "variant": {}}
    base = run_one(job)
    weak = run_one({**job, "mismatch": {"torque_scale": 0.5}})
    ref = np.load(tmp_path / "E_seed00.npz")
    assert base["u_rms_nm"] > 0.0 and weak["u_rms_nm"] != pytest.approx(base["u_rms_nm"])
    assert ref["q"].shape[0] == 1500


def test_wilson_interval() -> None:
    lo, hi = wilson(10, 10)
    assert hi == 1.0 and 0.69 < lo < 0.73
    lo, hi = wilson(0, 10)
    assert lo == 0.0 and 0.27 < hi < 0.31


def test_delay_mismatch_changes_only_the_robot(plant) -> None:
    slow = apply_mismatch(plant, delay_s=0.04)
    assert slow.effects.delay_steps == 20 and plant.effects.delay_steps == 2
    with pytest.raises(ValueError):
        apply_mismatch(plant, delay_s=-0.01)


def test_mppi_sees_only_the_nominal_delay_queue(tmp_path, monkeypatch) -> None:
    from acrobat import mppi as mppi_mod

    seen = []
    original = mppi_mod.MPPI.command

    def spy(self, x, committed):
        seen.append(len(committed))
        return original(self, x, committed)

    monkeypatch.setattr(mppi_mod.MPPI, "command", spy)
    cfg = yaml.safe_load((ROOT / "configs" / "sim" / "baselines.yaml").read_text())
    cfg.update(backend="planar", duration_s=0.1, plant=str(PLANT))
    run_one({"cfg": cfg, "controller": "N", "seed": 0, "out": str(tmp_path), "variant": {},
             "mismatch": {"delay_s": 0.04}})
    assert seen and set(seen) == {2}


def test_robust_mppi_scores_each_sequence_by_its_mean_over_the_ensemble(plant) -> None:
    from acrobat.mppi import MPPI, MPPIConfig, RobustMPPI, rollout_costs
    from acrobat.mppi_cost import make_cost

    cfg = yaml.safe_load((ROOT / "configs" / "sim" / "mppi_swingup_tuned.yaml").read_text())
    mcfg = MPPIConfig.from_mapping({**cfg["mppi"], "n_samples": 16, "horizon": 5}, sim_dt=0.002, tau_max=plant.tau_max_nm)
    nominal = AcrobatDynamics.from_plant(plant)
    cost = make_cost("swingup", nominal, cfg["costs"], stage_scale=0.1)
    members = [AcrobatDynamics.from_plant(apply_mismatch(plant, torque_scale=v)) for v in (0.5, 1.0)]
    r = RobustMPPI(members, mcfg, cost, seed=1)
    x = np.array([0.3, 0.0, 1.0, 0.0])
    u_sim = np.random.default_rng(0).normal(0.0, 1.0, size=(16, 50))
    expected = np.mean([rollout_costs(m, cost, x, u_sim, 0.002) for m in members], axis=0)
    assert np.allclose(r.sequence_costs(x, u_sim), expected)
    # A one-member ensemble on the nominal model is exactly N.
    n = MPPI(nominal, mcfg, cost, seed=3)
    r1 = RobustMPPI([nominal], mcfg, cost, seed=3)
    assert n.command(x, np.zeros(2)) == pytest.approx(r1.command(x, np.zeros(2)))


def test_runner_builds_r(tmp_path) -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "sim" / "baselines.yaml").read_text())
    cfg.update(backend="planar", duration_s=0.1, plant=str(PLANT))
    cfg["robust"] = {"n_samples": 8, "torque_scales": [0.5, 1.0]}
    row = run_one({"cfg": cfg, "controller": "R", "seed": 0, "out": str(tmp_path), "variant": {}})
    assert row["controller"] == "R"


def test_friction_scale_changes_only_the_robot(plant) -> None:
    nominal = AcrobatDynamics.from_plant(plant)
    qd = np.array([0.7, -2.0])
    double = AcrobatDynamics.from_plant(apply_mismatch(plant, friction_scale=2.0))
    assert np.allclose(double.friction(qd) + double.stribeck_force(qd), 2.0 * (nominal.friction(qd) + nominal.stribeck_force(qd)))
    none = AcrobatDynamics.from_plant(apply_mismatch(plant, friction_scale=0.0))
    assert np.allclose(none.friction(qd), 0.0) and np.allclose(none.stribeck_force(qd), 0.0)
    assert plant.effects.coulomb_elbow_nm > 0.0
    with pytest.raises(ValueError):
        apply_mismatch(plant, friction_scale=-1.0)


def test_unknown_payload_changes_only_the_robot(plant) -> None:
    heavy = apply_mismatch(plant, tip_g=200.0)
    assert heavy.link2.mass_scale_kg == pytest.approx(plant.link2.mass_scale_kg + 0.2)
    assert heavy.link2.com_m[0] > plant.link2.com_m[0]
    assert apply_mismatch(plant, tip_g=0.0) is plant
    with pytest.raises(ValueError):
        apply_mismatch(plant, tip_g=-1.0)


def test_mppi_overrides_and_smoothness_metrics(tmp_path) -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "sim" / "baselines.yaml").read_text())
    cfg.update(backend="planar", duration_s=0.2, plant=str(PLANT), mppi_overrides={"lam": 1e6, "n_samples": 32})
    row = run_one({"cfg": cfg, "controller": "N", "seed": 0, "out": str(tmp_path), "variant": {}})
    # A huge temperature weights every sample equally.
    assert row["ess_median"] == pytest.approx(32.0, rel=1e-3)
    assert row["du_rms_nm"] is not None and row["du_rms_nm"] >= 0.0
    e = run_one({"cfg": cfg, "controller": "E", "seed": 0, "out": str(tmp_path), "variant": {}})
    assert e["ess_median"] is None
