"""Energy swing-up (E) and the shared LQR upright catch."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from acrobat.balance import CatchConfig, UprightCatch, linearize_upright, lqr_gain, upright_error
from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_control import EnergyConfig, EnergySwingUp
from acrobat.plant import load_plant
from acrobat.sim_env import PlanarAcrobatEnv

PLANT = Path(__file__).resolve().parents[1] / "params" / "acrobat_plant.yaml"


@pytest.fixture(scope="module")
def plant():
    return load_plant(PLANT)


@pytest.fixture(scope="module")
def dyn(plant):
    return AcrobatDynamics.from_plant(plant)


def _frictionless(plant):
    e = plant.effects
    return replace(plant, effects=replace(
        e, damping_shoulder_nms_rad=0.0, damping_elbow_nms_rad=0.0, coulomb_elbow_nm=0.0, stribeck_elbow_nm=0.0,
        damping_motor_nms_rad=0.0, coulomb_motor_nm=0.0, stribeck_motor_nm=0.0))


def test_energy_reference_follows_shoulder_speed_and_deficit(dyn) -> None:
    ctl = EnergySwingUp(dyn)
    hang_moving = np.array([0.0, 0.0, 1.0, 0.0])
    assert ctl.energy_deficit(hang_moving) > 0.0
    assert ctl.reference(hang_moving) > 0.0
    assert ctl.reference(np.array([0.0, 0.0, -1.0, 0.0])) < 0.0
    assert ctl.reference(np.array([0.0, 0.0, 0.0, 0.0])) == 0.0
    # far above the target energy the swing is damped instead (reference reverses)
    fast = np.array([np.pi / 2, 0.0, 10.0, 0.0])
    assert ctl.energy_deficit(fast) < 0.0 and ctl.reference(fast) < 0.0
    # at the top the link-2 swing is faded out so link 2 arrives straight
    assert ctl.reference(np.array([np.pi, 0.0, 1.0, 0.0])) == 0.0
    assert abs(ctl.command(np.array([0.0, 3.0, 0.0, 0.0]))) <= ctl.config.u_max


def test_energy_from_mapping_ignores_unknown_keys() -> None:
    cfg = EnergyConfig.from_mapping({"amplitude": 1.5, "phase": -1, "note": "x"})
    assert cfg.amplitude == 1.5 and cfg.phase == -1.0


def test_energy_swingup_reaches_the_top(plant, dyn) -> None:
    """Identified plant with delay and voltage limit: the shoulder passes within 10° of upright."""
    ctl = EnergySwingUp(dyn)
    env = PlanarAcrobatEnv(plant, delay=True, encoder_noise=False, seed=0)
    r = env.reset(np.array([0.05, 0.0]), np.zeros(2))
    best = np.inf
    u = 0.0
    for k in range(int(15.0 / plant.effects.timestep_s)):
        if k % 2 == 0:
            u = ctl.command(np.concatenate((r.q, r.qd)))
        r = env.step(u)
        best = min(best, abs(float(upright_error(np.concatenate((r.q, r.qd)))[0])))
    assert np.degrees(best) < 10.0


def test_lqr_gain_stabilizes_the_linearization(dyn) -> None:
    cfg = CatchConfig()
    a, b = linearize_upright(dyn)
    assert np.max(np.linalg.eigvals(a).real) > 1.0  # upright is unstable
    k = lqr_gain(dyn, cfg)
    closed = np.eye(4) + cfg.dt * (a - np.outer(b, k))
    assert np.max(np.abs(np.linalg.eigvals(closed))) < 1.0


def test_catch_hysteresis(dyn) -> None:
    catch = UprightCatch(dyn)
    assert not catch.update(np.array([np.pi + np.radians(10), 0.0, 0.0, 0.0]))
    assert catch.update(np.array([np.pi + np.radians(2), 0.0, 0.0, 0.0]))
    assert catch.update(np.array([np.pi + np.radians(10), np.radians(90), 0.0, 0.0]))  # wide exit band
    assert not catch.update(np.array([np.pi + np.radians(20), 0.0, 0.0, 0.0]))


def test_catch_holds_frictionless_plant(plant) -> None:
    """Without friction the catch recovers a 0.5° shoulder error (with delay and voltage limit)."""
    clean = _frictionless(plant)
    d = AcrobatDynamics.from_plant(clean)
    catch = UprightCatch(d)
    env = PlanarAcrobatEnv(clean, delay=True, encoder_noise=False, seed=0)
    r = env.reset(np.array([np.pi + np.radians(0.5), 0.0]), np.zeros(2))
    u = 0.0
    for k in range(int(4.0 / clean.effects.timestep_s)):
        x = np.concatenate((r.q, r.qd))
        if k % 2 == 0:
            assert catch.update(x)
            u = catch.command(x)
        r = env.step(u)
    e = upright_error(np.concatenate((r.q, r.qd)))
    assert abs(e[0]) < np.radians(1.0)


def test_mujoco_has_no_wall_at_the_upright(plant, tmp_path) -> None:
    """The shoulder has no mechanical stop: MuJoCo must follow the planar model across q1 = ±π."""
    from acrobat.plant_mjcf import render_mjcf

    assert 'limited="false"' in render_mjcf(plant).split('name="shoulder"')[1].split("/>")[0]
    pytest.importorskip("mujoco")
    from acrobat.sim_env import AcrobatEnv

    clean = _frictionless(plant)
    envs = [PlanarAcrobatEnv(clean, delay=False, encoder_noise=False, seed=0),
            AcrobatEnv(clean, delay=False, encoder_noise=False, seed=0, xml_path=tmp_path / "m.xml")]
    ends = []
    for env in envs:
        r = env.reset(np.array([np.pi - 0.02, 0.0]), np.array([1.0, 0.0]))  # crosses q1 = π
        for _ in range(100):
            r = env.step(0.0)
        ends.append(np.concatenate((r.q, r.qd)))
    assert ends[1][0] > np.pi
    np.testing.assert_allclose(ends[0], ends[1], atol=2e-3)
