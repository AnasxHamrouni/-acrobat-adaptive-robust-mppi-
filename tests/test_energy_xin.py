"""Baseline X: the Xin et al. (2005, 2012) energy swing-up for the remotely driven acrobot."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from acrobat.dynamics import AcrobatDynamics
from acrobat.energy_xin import (
    XinConfig,
    XinEnergySwingUp,
    absolute_from_upright,
    gain_bounds,
    lqr_continuous,
    upright_linearization,
)
from acrobat.plant import load_plant

PLANT = Path(__file__).resolve().parents[1] / "params" / "acrobat_plant.yaml"
G = 9.8
X05 = (0.1467, 0.1131, 0.0904, 0.3950 * G, 0.3160 * G)   # [X05] c1..c5, as α1..α3, β1, β2
X12 = (0.1350, 0.1078, 0.0917, 4.6492, 2.9943)            # [X12] eq. 31


def test_reproduces_published_gain_bounds() -> None:
    assert gain_bounds(X05, 0.0) == pytest.approx((1.57, 7.97), abs=0.01)
    assert gain_bounds(X12, 0.0) == pytest.approx((1.6478, 8.6064), abs=0.003)
    assert gain_bounds(X12, 0.5) == pytest.approx((1.7021, 8.9272), abs=0.003)


def test_reproduces_published_lqr_gain() -> None:
    a, n = upright_linearization(X12)
    f = lqr_continuous(a, n, np.eye(4), 1.0)
    np.testing.assert_allclose(f, [-41.6217, -0.1626, -6.6040, -2.4783], rtol=2e-3)


def test_angle_mapping() -> None:
    th = absolute_from_upright(np.array([np.pi, 0.0, 1.0, 2.0]))
    np.testing.assert_allclose(th, [0.0, 0.0, 1.0, 3.0], atol=1e-12)
    th = absolute_from_upright(np.array([0.0, 0.0, 0.0, 0.0]))  # hanging: both links at ±π
    assert abs(abs(th[0]) - np.pi) < 1e-12 and abs(abs(th[1]) - np.pi) < 1e-12


def _ideal_plant():
    """The papers' assumptions: no friction and no torque limit."""
    p = load_plant(PLANT)
    e = p.effects
    eff = replace(e, damping_shoulder_nms_rad=0.0, damping_elbow_nms_rad=0.0, coulomb_elbow_nm=0.0, stribeck_elbow_nm=0.0,
                  damping_motor_nms_rad=0.0, coulomb_motor_nm=0.0, stribeck_motor_nm=0.0)
    return replace(p, effects=eff, torque_speed_rad_s=(), torque_speed_nm=(), tau_max_nm=100.0)


def test_energy_matches_the_model_energy() -> None:
    dyn = AcrobatDynamics.from_plant(_ideal_plant())
    x_ctl = XinEnergySwingUp(dyn)
    rng = np.random.default_rng(0)
    e_up = float(dyn.potential(np.array([np.pi, 0.0])))
    for _ in range(20):
        x = rng.uniform(-3, 3, 4)
        assert x_ctl.energy(x) == pytest.approx(float(dyn.energy(x[:2], x[2:])) - e_up, abs=1e-9)


def test_lyapunov_function_never_increases_on_the_ideal_plant() -> None:
    """Under the papers' assumptions V̇ = −kV·θ̇2² ≤ 0: the implementation must keep V decreasing."""
    dyn = AcrobatDynamics.from_plant(_ideal_plant())
    ctl = XinEnergySwingUp(dyn, XinConfig(switch_gamma=-1.0))  # swing-up only
    x = np.array([0.1, 0.0, 0.0, 0.0])
    dt = 1e-4
    v_prev = ctl.lyapunov(x)
    for _ in range(20000):  # 2 s
        u = ctl.command(x)
        x = dyn.step_rk4(x, u, dt)
        v = ctl.lyapunov(x)
        assert v <= v_prev + 1e-6
        v_prev = v
    assert v_prev < ctl.lyapunov(np.array([0.1, 0.0, 0.0, 0.0]))


def test_gains_must_meet_the_conditions() -> None:
    dyn = AcrobatDynamics.from_plant(load_plant(PLANT))
    with pytest.raises(ValueError):
        XinEnergySwingUp(dyn, XinConfig(k_d=1e-4))


def test_reproduces_the_papers_swingup_simulation() -> None:
    """[X12] Fig. 4: their robot (Table I), their gains (eq. 34), their LQR and switch: the arm is
    swung up and balanced; the switch happens at ~10.9 s in the paper (11.7 s here) with torques
    within about ±10 N·m."""
    paper = AcrobatDynamics(m1=0.7223, m2=1.2963, l1=0.30, lc1=0.1184, lc2=0.2357, izz1=0.0082, izz2=0.0358,
                            g=9.80, tau_max=1e3, drive="remote", belt_ratio=1.0, rotor_inertia=0.0)
    ctl = XinEnergySwingUp(paper, XinConfig(k_d=2.0, k_p=25.0, k_v=25.0, e_r=0.0, u_max=1e3))
    x = np.zeros(4)
    dt = 0.001
    switch, peak = None, 0.0
    for k in range(int(16.0 / dt)):
        u = ctl.command(x)
        if ctl.balancing and switch is None:
            switch = k * dt
        if switch is None:
            peak = max(peak, abs(u))
        x = paper.step_rk4(x, u, dt)
    th = absolute_from_upright(x)
    assert switch is not None and 9.0 < switch < 14.0
    assert peak < 12.0
    assert abs(th[0]) < np.radians(1.0) and abs(th[1]) < np.radians(1.0)
