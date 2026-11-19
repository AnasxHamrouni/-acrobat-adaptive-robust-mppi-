"""Static torque calibration (test D1) on a simulated rig: string as a stiff spring, drive with a current limit."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from acrobat.cli.ident_run import _read_scale
from acrobat.cli.ident_run import main as ident_main
from acrobat.dynamics import AcrobatDynamics
from acrobat.identify.rig import Limits, RAD_PER_COUNT
from acrobat.identify.torque_cal import analyze_sessions, run_session
from acrobat.plant import load_plant
from test_ident_rig import SimRig

PLANT = Path(__file__).resolve().parents[1] / "params" / "acrobat_plant.yaml"
G = 9.81


class StringRig(SimRig):
    """Link 1 clamped (huge inertia); link 2 tied by a string modelled as a torsional spring."""

    def __init__(self, dyn, *, k: float, i_max: float, spring: float, radius: float) -> None:
        super().__init__(dyn, k=k, delay_s=0.0)
        self.i_max, self.spring, self.radius = i_max, spring, radius
        self.forces: list[tuple[int, float]] = []

    def _measured(self) -> float:
        return float(np.clip(self.applied, -self.i_max, self.i_max))

    def sleep(self, dt: float) -> None:
        end = self.t + max(float(dt), 0.0)
        while self.t + 1e-12 < end:
            h = min(self.dt, end - self.t)
            while self.pending and self.pending[0][0] <= self.t:
                self.applied = self.pending.popleft()[1]
            th2 = self.x[0] + self.x[1]
            tau_string = -self.spring * th2
            self.x = self.dyn.step_rk4(self.x, self.k * self._measured() + tau_string, h)
            self.forces.append((self.applied, abs(tau_string) / (self.radius * np.cos(th2))))
            self.t += h
            self._emit()

    def send_torque_closed_loop(self, iq_control: int):
        self.pending.append((self.t, int(iq_control)))
        return type("Reply", (), {"current_raw": self._measured(), "speed_raw": 0, "encoder": 0})()

    def scale_reading(self, iq: int) -> float:
        held = [f for a, f in self.forces if a == iq]
        return float(np.mean(held[-1000:])) / G  # last second of the hold (1 kHz)


@pytest.fixture(scope="module")
def dyn() -> AcrobatDynamics:
    base = AcrobatDynamics.from_plant(load_plant(PLANT))
    return replace(base, izz1=1e3, b2=0.05, motor_damping=0.02, backlash_rad=0.0)


def _run(rig: StringRig, tmp_path: Path, direction: int, levels, limits=None):
    return run_session(
        rig, rig, out_dir=tmp_path / f"session{direction:+d}", levels=levels, direction=direction, radius_m=rig.radius,
        read_fn=lambda iq, exp: rig.scale_reading(iq), limits=limits or Limits(tilt_deg=float("inf"), speed_rad_s=3.0, link2_motion_deg=15.0),
        hold_s=3.0, rest_s=1.0, announce=lambda msg: None,
        rate_hz=200.0, sleep_fn=rig.sleep, monotonic_fn=rig.monotonic, now_ns_fn=rig.now_ns,
    )


def test_recovers_torque_constant_and_standstill_current_limit(dyn, tmp_path: Path) -> None:
    k_true, i_max = 0.0021, 500
    levels = [50, 100, 200, 300, 400, 600, 800]
    dirs = []
    for direction in (1, -1):
        rig = StringRig(dyn, k=k_true, i_max=i_max, spring=40.0, radius=0.2)
        sess = _run(rig, tmp_path, direction, levels)
        assert "stopped" not in sess and len(sess["entries"]) == len(levels)
        dirs.append(tmp_path / f"session{direction:+d}")
    p5 = dyn.g * dyn.m2 * dyn.lc2
    out = analyze_sessions(dirs, p5=p5, k_ref=0.00223)
    assert out["fit_all_through_origin"]["k_nm_per_count"] == pytest.approx(k_true, rel=0.01)
    assert out["fit_all_through_origin"]["r2"] > 0.999
    for name in ("fit_positive", "fit_negative"):
        assert out[name]["k_nm_per_count"] == pytest.approx(k_true, rel=0.02)
    sc = out["standstill_current"]
    assert sc["first_saturated_command"] == 600
    assert sc["max_measured_counts"] == pytest.approx(i_max, abs=1.0)
    tracking = dict(out["tracking_by_command"])
    assert tracking[400] == pytest.approx(1.0, abs=0.01) and tracking[-800] < 0.7


def test_broken_string_aborts_on_link2_motion(dyn, tmp_path: Path) -> None:
    rig = StringRig(dyn, k=0.0021, i_max=1000, spring=0.0, radius=0.2)  # no string
    sess = _run(rig, tmp_path, 1, [100, 200])
    assert sess["stopped"] and ("link 2 moved" in sess["stopped"] or "speed" in sess["stopped"])
    assert len(sess["entries"]) == 1 and rig.stopped >= 1


def test_session_rejects_bad_inputs(dyn, tmp_path: Path) -> None:
    rig = StringRig(dyn, k=0.0021, i_max=1000, spring=40.0, radius=0.2)
    from acrobat.exceptions import SafetyError

    with pytest.raises(SafetyError):
        run_session(rig, rig, out_dir=tmp_path / "a", levels=[100], direction=2, radius_m=0.2, read_fn=lambda *a: 0.0, limits=Limits())
    with pytest.raises(SafetyError):
        run_session(rig, rig, out_dir=tmp_path / "b", levels=[-100], direction=1, radius_m=0.2, read_fn=lambda *a: 0.0, limits=Limits())
    with pytest.raises(SafetyError):
        run_session(rig, rig, out_dir=tmp_path / "c", levels=[100], direction=1, radius_m=0.0, read_fn=lambda *a: 0.0, limits=Limits())


def test_scale_input_parsing() -> None:
    answers = iter(["abc", "-1", "0,85"])
    assert _read_scale(300, 0.3, input_fn=lambda prompt: next(answers)) == pytest.approx(0.85)
    assert _read_scale(300, 0.3, input_fn=lambda prompt: "") is None
    with pytest.raises(KeyboardInterrupt):
        _read_scale(300, 0.3, input_fn=lambda prompt: "q")


def test_cli_dry_run_sends_nothing(capsys) -> None:
    assert ident_main(["torque-cal", "--config", "configs/example.yaml", "--direction", "1", "--radius-m", "0.2"]) == 0
    assert "dry-run" in capsys.readouterr().out


def test_hangup_signal_stops_like_ctrl_c() -> None:
    import signal

    from acrobat.cli.ident_run import _interrupt_on_hangup, install_stop_signals

    old = {s: signal.getsignal(s) for s in (signal.SIGHUP, signal.SIGTERM)}
    try:
        install_stop_signals()
        assert signal.getsignal(signal.SIGHUP) is _interrupt_on_hangup
        with pytest.raises(KeyboardInterrupt):
            _interrupt_on_hangup(signal.SIGHUP, None)
    finally:
        for s, h in old.items():
            signal.signal(s, h)


def test_closed_terminal_stops_the_session() -> None:
    def closed(prompt: str) -> str:
        raise EOFError

    with pytest.raises(KeyboardInterrupt):
        _read_scale(300, 0.3, input_fn=closed)


def test_run_schedule_stops_motor_on_interrupt(dyn, tmp_path: Path) -> None:
    """A KeyboardInterrupt during a hold (what a hangup now raises) ends with the stop command."""
    rig = StringRig(dyn, k=0.0021, i_max=1000, spring=40.0, radius=0.2)
    sleep = rig.sleep
    calls = {"n": 0}

    def interrupting_sleep(dt: float) -> None:
        calls["n"] += 1
        if calls["n"] == 300:
            raise KeyboardInterrupt
        sleep(dt)

    rig.sleep = interrupting_sleep
    sess = run_session(rig, rig, out_dir=tmp_path / "s", levels=[300], direction=1, radius_m=0.2, read_fn=lambda *a: 0.1,
                       limits=Limits(tilt_deg=float("inf"), speed_rad_s=3.0, link2_motion_deg=15.0), hold_s=3.0, rest_s=1.0,
                       announce=lambda m: None, rate_hz=200.0, sleep_fn=rig.sleep, monotonic_fn=rig.monotonic, now_ns_fn=rig.now_ns)
    assert sess["stopped"] == "operator interrupt" and rig.stopped >= 1
