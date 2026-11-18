"""Base-parameter regressor: exactness, motor-free rows, and recovery from a simulated log."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from acrobat.dynamics import AcrobatDynamics
from acrobat.identify.excitation_design import (
    check_profile,
    make_torque_profile,
    simulate_profile,
)
from acrobat.identify.regressor import (
    ALL_PARAMS,
    RegressorError,
    base_params_from_dynamics,
    fit_base_params,
    motor_free_rows,
    physical_from_base,
    predicted_torque_residual,
    prepare_log,
    regressor_rows,
)
from acrobat.plant import load_plant, sample_plant

PLANT = Path(__file__).resolve().parents[1] / "params" / "acrobat_plant.yaml"


@pytest.fixture(scope="module")
def nominal() -> AcrobatDynamics:
    return AcrobatDynamics.from_plant(load_plant(PLANT))


@pytest.fixture(scope="module")
def hidden() -> AcrobatDynamics:
    """A plant the fit does not know: sampled masses, inertias, friction, gain; motor drag on."""
    dyn = AcrobatDynamics.from_plant(sample_plant(load_plant(PLANT), np.random.default_rng(7)))
    return replace(dyn, backlash_rad=0.0, b1=0.02, motor_damping=0.0, motor_coulomb=0.0, fs2=0.0, fsm=0.0)


def _random_states(dyn: AcrobatDynamics, n: int = 300):
    rng = np.random.default_rng(0)
    q = rng.uniform(-3.0, 3.0, (n, 2))
    qd = rng.uniform(-6.0, 6.0, (n, 2))
    u = rng.uniform(-3.0, 3.0, n)
    qdd = dyn.accelerations(q, qd, dyn.apply_input(u))
    return q, qd, qdd, u


def test_regressor_reproduces_dynamics_exactly(nominal) -> None:
    dyn = replace(nominal, motor_damping=0.003, motor_coulomb=0.01, fs2=0.0, fsm=0.0, transmission_gain=0.9)
    q, qd, qdd, u = _random_states(dyn)
    resid = predicted_torque_residual(base_params_from_dynamics(dyn), q, qd, qdd, u, eps=dyn.coulomb_eps)
    assert np.max(np.abs(resid)) < 1e-10


def test_motor_free_rows_drop_actuator_terms(nominal) -> None:
    dyn = replace(nominal, motor_damping=0.003, motor_coulomb=0.01, fs2=0.0, fsm=0.0, transmission_gain=0.9)
    q, qd, qdd, u = _random_states(dyn)
    rows = motor_free_rows(regressor_rows(q, qd, qdd, u, eps=dyn.coulomb_eps))
    for name in ("k", "bm", "fcm", "p2", "p5"):
        assert np.max(np.abs(rows[:, ALL_PARAMS.index(name)])) == 0.0


def test_exact_states_recover_all_parameters(hidden) -> None:
    prof = make_torque_profile(0.5, freqs_hz=(0.3, 0.5, 0.8, 1.2, 1.8), duration_s=20.0)
    xs, qdds, u = simulate_profile(hidden, prof)
    truth = base_params_from_dynamics(hidden)
    fit = fit_base_params(
        xs[::5, :2], xs[::5, 2:], qdds[::5], u[::5], eps=hidden.coulomb_eps, fixed={"p5": truth["p5"]}
    )
    for name in ("p1", "p2", "p3", "p4", "b1", "fc1", "b2", "fc2", "k"):
        assert fit.values[name] == pytest.approx(truth[name], rel=1e-6, abs=1e-9), name
    assert not fit.warnings


def test_noisy_encoder_log_recovers_inertial_parameters(hidden) -> None:
    """Quantized, noisy 200 Hz encoders; zero-phase filtered derivatives. Inertial/gravity within 10 %.

    Rig-like setup: shoulder-mode multi-sine, p4 fixed, 6 Hz filter. With the identified
    (low) friction a broadband profile makes link 2 spin and biases the fit; even this
    setup leaves k, p2 and p5 about 7 % low (filter attenuation).
    """
    prof = make_torque_profile(0.3, freqs_hz=(0.7, 0.85, 0.95, 1.1), duration_s=40.0)
    xs, _, u = simulate_profile(hidden, prof)
    step = int(round(1.0 / (200.0 * (prof.t_s[1] - prof.t_s[0]))))
    t, q, uu = prof.t_s[::step], xs[::step, :2], u[::step]
    res = 2.0 * np.pi / 16384
    q = np.round((q + np.random.default_rng(1).normal(0.0, 1.5 * res, q.shape)) / res) * res
    qs, qd, qdd, uf = prepare_log(t, q, uu, cutoff_hz=6.0)
    truth = base_params_from_dynamics(hidden)
    fit = fit_base_params(qs, qd, qdd, uf, eps=hidden.coulomb_eps, fixed={"p4": truth["p4"]})
    for name in ("p1", "p2", "p3", "p5", "k"):
        assert fit.values[name] == pytest.approx(truth[name], rel=0.10), name
    assert fit.condition_number < 50.0


def test_motor_free_fit_rejects_actuator_parameters(nominal) -> None:
    q, qd, qdd, u = _random_states(nominal)
    with pytest.raises(RegressorError):
        fit_base_params(q, qd, qdd, u, eps=nominal.coulomb_eps, fixed={"p4": 3.0}, rows="motor_free")


def test_fit_requires_a_fixed_scale(nominal) -> None:
    q, qd, qdd, u = _random_states(nominal)
    with pytest.raises(RegressorError):
        fit_base_params(q, qd, qdd, u, eps=nominal.coulomb_eps, fixed={})


def test_physical_from_base_round_trip(nominal) -> None:
    base = base_params_from_dynamics(nominal)
    phys = physical_from_base(
        base, m1=nominal.m1, m2=nominal.m2, l1=nominal.l1, g=nominal.g, rotor_inertia=nominal.rotor_inertia
    )
    assert phys["lc1"] == pytest.approx(nominal.lc1)
    assert phys["lc2"] == pytest.approx(nominal.lc2)
    assert phys["lc2_from_p5"] == pytest.approx(nominal.lc2)
    assert phys["izz1"] == pytest.approx(nominal.izz1)
    assert phys["izz2"] == pytest.approx(nominal.izz2)


def test_excitation_check_reports_limits(nominal) -> None:
    prof = make_torque_profile(0.3, duration_s=8.0)
    chk = check_profile([nominal], prof)
    assert chk.max_abs_tau_nm == pytest.approx(0.3)
    assert 0.0 < chk.max_abs_q1_rad < np.pi
    assert np.isfinite(chk.condition_number)
    assert prof.tau_nm[0] == pytest.approx(0.0) and prof.tau_nm[-1] == pytest.approx(0.0, abs=1e-12)
