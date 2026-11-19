"""Planar Acrobat EOM identities and rollout."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from acrobat.dynamics import AcrobatDynamics
from acrobat.plant import load_plant, sample_plant
from acrobat.sim_env import DelayFIFO, PlanarAcrobatEnv

ROOT = Path(__file__).resolve().parents[1]
PLANT = ROOT / "params" / "acrobat_plant.yaml"


@pytest.fixture
def plant():
    return load_plant(PLANT)


@pytest.fixture
def dyn(plant):
    return AcrobatDynamics.from_plant(plant)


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


def test_effects_and_uncertainty_load(plant) -> None:
    assert plant.effects.timestep_s == pytest.approx(0.002)
    assert plant.effects.delay_s == pytest.approx(0.004)
    assert plant.effects.delay_steps == 2
    assert plant.effects.torque_gain == 1.0
    assert plant.uncertainty.delay_s.status == "identified"
    assert plant.uncertainty.damping_nms_rad.status == "engineering_bound"
    assert plant.uncertainty.mass_rel.low == pytest.approx(0.97)
    assert plant.uncertainty.per_joint["damping_elbow_nms_rad"].status == "identified"


def test_sample_plant_uses_per_joint_friction_ranges(plant) -> None:
    u = plant.uncertainty
    for seed in range(20):
        e = sample_plant(plant, seed=seed).effects
        for key in ("damping_shoulder_nms_rad", "damping_elbow_nms_rad", "coulomb_elbow_nm",
                    "damping_motor_nms_rad", "coulomb_motor_nm"):
            b = u.per_joint[key]
            assert b.low <= getattr(e, key) <= b.high, key


def test_mass_spd_and_hanging_equilibrium(dyn) -> None:
    mass = dyn.mass_matrix(np.zeros(2))
    eig = np.linalg.eigvalsh(mass)
    assert np.all(eig > 0)
    assert dyn.gravity(np.zeros(2)) == pytest.approx(np.zeros(2), abs=1e-12)
    qdd = dyn.accelerations(np.zeros(2), np.zeros(2), 0.0)
    assert qdd == pytest.approx(np.zeros(2), abs=1e-10)


def test_positive_q1_is_restoring(dyn) -> None:
    qdd = dyn.accelerations(np.array([0.2, 0.0]), np.zeros(2), 0.0)
    assert qdd[0] < 0.0


def test_energy_conserved_rk4(plant) -> None:
    dyn = AcrobatDynamics.from_plant(_frictionless(plant))
    dt = plant.effects.timestep_s
    x = np.array([0.4, -0.25, 0.0, 0.0])
    e0 = float(dyn.energy_from_state(x))
    for _ in range(1500):
        x = dyn.step_rk4(x, 0.0, dt)
    e1 = float(dyn.energy_from_state(x))
    assert abs(e1 - e0) / abs(e0) < 5e-5
    assert np.all(np.isfinite(x))


def test_saturation_and_gain(dyn, plant) -> None:
    assert float(dyn.apply_input(10.0)) == pytest.approx(plant.tau_max_nm)
    assert float(dyn.apply_input(-10.0)) == pytest.approx(-plant.tau_max_nm)
    from dataclasses import replace

    scaled = AcrobatDynamics.from_plant(
        replace(plant, effects=replace(plant.effects, torque_gain=0.5))
    )
    assert float(scaled.apply_input(2.0)) == pytest.approx(1.0)


def test_rollout_batch_shapes(dyn, plant) -> None:
    dt = plant.effects.timestep_s
    x0 = np.zeros((4, 4))
    u = np.ones((4, 10))
    traj = dyn.rollout(x0, u, dt)
    assert traj.shape == (4, 11, 4)
    traj1 = dyn.rollout(np.zeros(4), np.zeros(12), dt)
    assert traj1.shape == (13, 4)


def test_sample_plant_changes_inertial(plant) -> None:
    drawn = sample_plant(plant, seed=7)
    assert drawn.m1 != plant.m1 or drawn.m2 != plant.m2 or drawn.izz1 != plant.izz1
    assert plant.uncertainty.mass_rel.low * plant.m1 <= drawn.m1 <= plant.uncertainty.mass_rel.high * plant.m1


def test_delay_fifo() -> None:
    fifo = DelayFIFO(2)
    assert fifo.push(1.0) == 0.0
    assert fifo.push(2.0) == 0.0
    assert fifo.push(3.0) == 1.0
    assert fifo.push(4.0) == 2.0
    z = DelayFIFO(0)
    assert z.push(1.5) == 1.5


def test_planar_env_delay_and_clip(plant) -> None:
    from dataclasses import replace as _replace

    plant = _replace(plant, torque_speed_rad_s=(), torque_speed_nm=())  # clip only; the table has its own tests
    env = PlanarAcrobatEnv(plant, delay=True, encoder_noise=False, seed=0)
    env.reset()
    first = env.step(10.0)
    assert first.u_applied == pytest.approx(0.0)
    assert first.u_cmd == pytest.approx(10.0)
    for _ in range(plant.effects.delay_steps - 1):
        env.step(10.0)
    after = env.step(10.0)
    assert after.u_applied == pytest.approx(plant.tau_max_nm)
    assert abs(after.u_applied) <= plant.tau_max_nm + 1e-12


def test_torque_speed_table_limits_torque_along_the_motion(dyn) -> None:
    """Along the motor-shaft motion the torque follows the measured table; braking gets tau_max."""
    assert len(dyn.ts_speed) >= 2 and dyn.ts_torque[0] == pytest.approx(dyn.tau_max)
    w = 20.0
    qd = np.array([0.0, w])  # link 1 still: motor-shaft speed = w (1:1 remote drive)
    lim = float(np.interp(w, dyn.ts_speed, dyn.ts_torque))
    assert float(dyn.apply_input(10.0, qd)) == pytest.approx(lim)
    assert float(dyn.apply_input(-10.0, qd)) == pytest.approx(-dyn.tau_max)
    assert float(dyn.apply_input(-10.0, -qd)) == pytest.approx(-lim)
    assert float(dyn.apply_input(10.0)) == pytest.approx(dyn.tau_max)   # no speed: plain clip
    assert float(dyn.apply_input(10.0, np.array([0.0, 40.0]))) == pytest.approx(0.0)  # past the table


def test_clamped_top_speed_matches_rig(plant) -> None:
    """Link 1 clamped, full command: link 2 settles near the measured top speed."""
    from dataclasses import replace as _replace

    dyn = AcrobatDynamics.from_plant(plant)
    big = _replace(dyn, m1=1e6, izz1=1e6)  # clamp link 1 by making it immovable
    x = np.array([0.0, 0.0, 0.0, 0.0])
    speeds = []
    for _ in range(3000):  # 6 s
        u = big.apply_input(1.0, x[2:])
        x = big.step(x, u, plant.effects.timestep_s)
        speeds.append(x[3])
    # link 2's weight makes the speed oscillate on the steep part of the limit: use the mean
    # over the last second (measured: median 28.6 rad/s, peaks 29.8-30.0, 19 Nov)
    assert 27.5 < float(np.mean(speeds[-500:])) < 30.5


def test_stribeck_scaled_with_sampled_coulomb(plant) -> None:
    from acrobat.plant import sample_plant

    e = plant.effects
    for seed in range(20):
        s = sample_plant(plant, seed=seed).effects
        assert s.stribeck_elbow_nm == pytest.approx(e.stribeck_elbow_nm * s.coulomb_elbow_nm / e.coulomb_elbow_nm)
        assert s.coulomb_elbow_nm + s.stribeck_elbow_nm > 0.0
        assert s.coulomb_motor_nm + s.stribeck_motor_nm > 0.0


def test_friction_is_passive_at_low_speed(dyn) -> None:
    """Friction never pushes along the motion (the velocity-strengthening term must not flip it)."""
    v = np.concatenate((-np.logspace(-4, 1.5, 200), np.logspace(-4, 1.5, 200)))
    for qd in (np.column_stack((np.zeros_like(v), v)), np.column_stack((v, np.zeros_like(v)))):
        power = np.sum(dyn.friction(qd) * qd, axis=1)
        assert np.all(power >= 0.0)
