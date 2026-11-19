"""Remote-drive model (gate G1): motor on the chassis, belt to link 2."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from acrobat.dynamics import AcrobatDynamics
from acrobat.identify.friction import fit_friction, simulate_driven, write_synthetic_csv
from acrobat.plant import PlantError, load_plant
from acrobat.plant_mjcf import render_mjcf
from acrobat.sim_env import match_accelerations

ROOT = Path(__file__).resolve().parents[1]
PLANT = ROOT / "params" / "acrobat_plant.yaml"
ROTOR = 5.5e-4


@pytest.fixture
def plant():
    return load_plant(PLANT)


@pytest.fixture
def remote(plant):
    return replace(plant, drive="remote", rotor_inertia_kgm2=ROTOR)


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


def _states(n: int = 16, seed: int = 3):
    rng = np.random.default_rng(seed)
    return rng.uniform(-1.0, 1.0, size=(n, 2)), rng.uniform(-2.0, 2.0, size=(n, 2)), rng.uniform(-3.0, 3.0, size=n)


def test_yaml_is_remote_drive(plant) -> None:
    assert plant.drive == "remote"
    assert plant.rotor_inertia_kgm2 == pytest.approx(ROTOR)
    assert plant.effects.damping_motor_nms_rad == pytest.approx(0.00126)
    dyn = AcrobatDynamics.from_plant(plant)
    assert dyn.input_vector == pytest.approx([1.0, 1.0])
    assert '<motor name="drive_motor" tendon="drive"' in render_mjcf(plant)


def test_direct_drive_matches_original_equation(plant) -> None:
    dyn = AcrobatDynamics.from_plant(replace(plant, drive="direct", rotor_inertia_kgm2=0.0))
    q, qd, u = _states()
    rhs = -dyn.coriolis(q, qd) - dyn.gravity(q) - dyn.friction(qd)
    rhs[:, 1] += u
    expected = np.linalg.solve(dyn.mass_matrix(q), rhs[..., None])[..., 0]
    assert dyn.accelerations(q, qd, u) == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("ratio", [1.0, 2.0])
def test_remote_input_power_is_motor_torque_times_motor_speed(plant, ratio: float) -> None:
    dyn = replace(AcrobatDynamics.from_plant(plant), drive="remote", belt_ratio=ratio)
    assert dyn.input_vector == pytest.approx([1.0 / ratio, 1.0])
    _, qd, u = _states()
    power = (u[:, None] * dyn.input_vector * qd).sum(axis=1)
    motor_torque = u / ratio
    motor_speed = qd[:, 0] + ratio * qd[:, 1]
    assert power == pytest.approx(motor_torque * motor_speed)


@pytest.mark.parametrize("drive", ["direct", "remote"])
def test_rotor_inertia_adds_along_rotor_speed(plant, drive: str) -> None:
    base = replace(
        AcrobatDynamics.from_plant(plant), drive=drive, belt_ratio=2.0, rotor_inertia=0.0
    )
    with_rotor = replace(base, rotor_inertia=ROTOR)
    q, _, _ = _states()
    delta = with_rotor.mass_matrix(q) - base.mass_matrix(q)
    expected = ROTOR * np.array([[1.0, 2.0], [2.0, 4.0]])
    assert delta == pytest.approx(np.broadcast_to(expected, delta.shape))


@pytest.mark.parametrize("drive,shaft", [("direct", [0.0, 1.0]), ("remote", [1.0, 1.0])])
def test_motor_drag_acts_on_shaft_speed(plant, drive: str, shaft: list[float]) -> None:
    base = replace(AcrobatDynamics.from_plant(plant), drive=drive, motor_damping=0.0)
    dragged = replace(base, motor_damping=0.01)
    _, qd, _ = _states()
    c = np.array(shaft)
    delta = dragged.friction(qd) - base.friction(qd)
    assert delta == pytest.approx(0.01 * (qd @ c)[:, None] * c)


def test_remote_energy_conserved_without_input(remote) -> None:
    dyn = AcrobatDynamics.from_plant(_frictionless(remote))
    x = np.array([0.6, -0.4, 0.0, 0.0])
    e0 = float(dyn.energy_from_state(x))
    for _ in range(1500):
        x = dyn.step_rk4(x, 0.0, 0.002)
    assert abs(float(dyn.energy_from_state(x)) - e0) / abs(e0) < 5e-5


def test_remote_energy_change_equals_input_work(remote) -> None:
    dyn = AcrobatDynamics.from_plant(_frictionless(remote))
    dt = 0.0005
    x = np.array([0.1, 0.2, 0.0, 0.0])
    u = 0.4
    e0 = float(dyn.energy_from_state(x))
    work = 0.0
    p_prev = u * (x[2] + x[3])
    for _ in range(2000):
        x = dyn.step_rk4(x, u, dt)
        p = u * (x[2] + x[3])
        work += 0.5 * (p_prev + p) * dt
        p_prev = p
    gained = float(dyn.energy_from_state(x)) - e0
    assert abs(work) > 1e-3
    assert gained == pytest.approx(work, rel=1e-3)


def test_remote_and_direct_differ_on_link1(plant, remote) -> None:
    direct = AcrobatDynamics.from_plant(replace(plant, drive="direct", rotor_inertia_kgm2=0.0))
    rem = AcrobatDynamics.from_plant(replace(remote, rotor_inertia_kgm2=0.0))
    zero = np.zeros(2)
    # At rest, a direct drive pushes link 1 back; a remote drive's reaction goes into the chassis.
    assert direct.accelerations(zero, zero, 1.0)[0] < 0.0
    assert rem.accelerations(zero, zero, 1.0)[0] > direct.accelerations(zero, zero, 1.0)[0]


def test_invalid_drive_rejected(plant, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        replace(AcrobatDynamics.from_plant(plant), drive="sideways")
    text = PLANT.read_text(encoding="utf-8").replace("drive: remote", "drive: sideways", 1)
    bad = tmp_path / "plant.yaml"
    bad.write_text(text, encoding="utf-8")
    with pytest.raises(PlantError):
        load_plant(bad)


def test_yaml_switch_to_remote(tmp_path: Path) -> None:
    text = (
        PLANT.read_text(encoding="utf-8")
        .replace("damping_motor_nms_rad: 0.00126", "damping_motor_nms_rad: 0.002")
    )
    path = tmp_path / "plant.yaml"
    path.write_text(text, encoding="utf-8")
    loaded = load_plant(path)
    dyn = AcrobatDynamics.from_plant(loaded)
    assert dyn.drive == "remote"
    assert dyn.rotor_inertia == pytest.approx(ROTOR)
    assert dyn.motor_damping == pytest.approx(0.002)
    xml = render_mjcf(loaded)
    assert '<motor name="drive_motor" tendon="drive"' in xml
    assert 'armature="0.00055"' in xml
    assert 'damping="0.002"' in xml


def test_remote_mjcf_matches_2d_accelerations(remote, tmp_path: Path) -> None:
    pytest.importorskip("mujoco")
    result = match_accelerations(remote, n=20, seed=2, xml_path=tmp_path / "remote.xml")
    assert result["rms"] < 1e-6
    assert result["max_abs"] < 1e-5


def test_direct_rotor_tendon_matches_2d_accelerations(plant, tmp_path: Path) -> None:
    pytest.importorskip("mujoco")
    direct_rotor = replace(plant, drive="direct", rotor_inertia_kgm2=ROTOR)
    assert 'name="rotor"' in render_mjcf(direct_rotor)
    result = match_accelerations(direct_rotor, n=20, seed=4, xml_path=tmp_path / "direct.xml")
    assert result["rms"] < 1e-6


def test_friction_fit_recovers_k_tau_with_remote_drive(remote, tmp_path: Path) -> None:
    b1, b2, fc1, fc2, k_tau = 0.02, 0.015, 0.04, 0.03, 0.04
    t = np.arange(0.0, 6.0, 0.01)
    iq = 6.0 * np.sin(2.0 * np.pi * 0.25 * t)
    q = simulate_driven(remote, x0=np.array([0.2, -0.15, 0.0, 0.0]), t=t, iq=iq, k_tau=k_tau,
                        b1=b1, b2=b2, fc1=fc1, fc2=fc2)
    csv_path = tmp_path / "driven.csv"
    write_synthetic_csv(csv_path, t, q, iq=iq)
    result = fit_friction(csv_path, remote, speed_floor_rad_s=0.02)
    assert result.k_tau == pytest.approx(k_tau, abs=0.015)
    assert result.b2 == pytest.approx(b2, abs=0.01)
