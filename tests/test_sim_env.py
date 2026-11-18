"""MuJoCo env vs planar dynamics."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from acrobat.dynamics import AcrobatDynamics
from acrobat.plant import load_plant
from acrobat.plant_mjcf import render_mjcf
from acrobat.sim_env import match_accelerations

ROOT = Path(__file__).resolve().parents[1]
PLANT = ROOT / "params" / "acrobat_plant.yaml"


def _frictionless(plant):
    """Energy checks need a conservative plant; the YAML now carries identified friction."""
    from dataclasses import replace as _replace

    eff = _replace(
        plant.effects,
        damping_shoulder_nms_rad=0.0,
        damping_elbow_nms_rad=0.0,
        coulomb_shoulder_nm=0.0,
        coulomb_elbow_nm=0.0,
        damping_motor_nms_rad=0.0,
        coulomb_motor_nm=0.0,
        stribeck_elbow_nm=0.0,
        stribeck_motor_nm=0.0,
    )
    return _replace(plant, effects=eff)


def test_mjcf_emits_damping_and_timestep() -> None:
    xml = render_mjcf(load_plant(PLANT))
    assert 'timestep="0.002"' in xml
    assert "damping=" in xml
    assert "frictionloss=" in xml
    assert "meshdir=" in xml


def test_qdd_2d_matches_mujoco(tmp_path: Path) -> None:
    mujoco = pytest.importorskip("mujoco")
    _ = mujoco
    plant = load_plant(PLANT)
    result = match_accelerations(plant, n=20, seed=1, xml_path=tmp_path / "acrobat.xml")
    assert result["rms"] < 1e-6
    assert result["max_abs"] < 1e-5


def test_mujoco_passive_hang_stays(tmp_path: Path) -> None:
    pytest.importorskip("mujoco")
    from acrobat.sim_env import AcrobatEnv

    plant = load_plant(PLANT)
    env = AcrobatEnv(
        plant,
        delay=False,
        encoder_noise=False,
        xml_path=tmp_path / "acrobat.xml",
        seed=0,
    )
    env.reset()
    for _ in range(200):
        step = env.step(0.0)
    assert step.q == pytest.approx(np.zeros(2), abs=5e-4)


def test_sim_verify_passive_cli(tmp_path: Path) -> None:
    from acrobat.cli.sim_verify import main

    assert (
        main(
            [
                "--mode",
                "passive",
                "--no-plot",
                "--duration-s",
                "0.4",
                "--data-root",
                str(tmp_path),
            ]
        )
        == 0
    )


def test_planar_passive_energy_and_hang() -> None:
    from acrobat.sim_env import PlanarAcrobatEnv

    plant = _frictionless(load_plant(PLANT))
    dyn = AcrobatDynamics.from_plant(plant)
    env = PlanarAcrobatEnv(plant, delay=False, encoder_noise=False, integrator="rk4")
    env.reset(q=np.array([0.3, 0.0]))
    e0 = float(dyn.energy(env.x[:2], env.x[2:]))
    for _ in range(400):
        env.step(0.0)
    e1 = float(dyn.energy(env.x[:2], env.x[2:]))
    assert abs(e1 - e0) / abs(e0) < 1e-3
    env.reset()
    for _ in range(100):
        step = env.step(0.0)
    assert step.q == pytest.approx(np.zeros(2), abs=1e-9)
