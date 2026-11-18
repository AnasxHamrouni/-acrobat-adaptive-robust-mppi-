"""Identification runs on a simulated rig: the analysis must recover a known torque scale and delay."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from acrobat.cli.ident_run import main as ident_main
from acrobat.dynamics import AcrobatDynamics
from acrobat.exceptions import CommunicationError, SafetyError
from acrobat.identify.rig import (
    RAD_PER_COUNT,
    EncoderSample,
    Limits,
    analyze_hold,
    analyze_steps,
    hold_schedule,
    run_schedule,
    step_schedule,
)
from acrobat.identify.regressor import base_params_from_dynamics
from acrobat.plant import load_plant

PLANT = Path(__file__).resolve().parents[1] / "params" / "acrobat_plant.yaml"


class SimRig:
    """Fake motor + encoder stream on one fake clock. Torque = k·iq after ``delay_s``."""

    def __init__(self, dyn: AcrobatDynamics, *, k: float, delay_s: float, enc_hz: float = 1000.0) -> None:
        self.dyn, self.k, self.delay_s = dyn, k, delay_s
        self.t = 0.0
        self.x = np.zeros(4)
        self.dt = 1.0 / enc_hz
        self.iq = 0
        self.pending: deque[tuple[float, int]] = deque()
        self.applied = 0
        self.log: list[EncoderSample] = []
        self.seq = 0
        self.rest = (5_000_000, 7_000_000)
        self.stopped = 0
        self._emit()

    # clock
    def monotonic(self) -> float:
        return self.t

    def now_ns(self) -> int:
        return int(round(self.t * 1e9))

    def sleep(self, dt: float) -> None:
        end = self.t + max(float(dt), 0.0)
        while self.t + 1e-12 < end:
            h = min(self.dt, end - self.t)
            while self.pending and self.pending[0][0] <= self.t:
                self.applied = self.pending.popleft()[1]
            tau = self.k * self.applied
            self.x = self.dyn.step_rk4(self.x, tau, h)
            self.t += h
            self._emit()

    def _emit(self) -> None:
        sh = self.rest[0] + int(round(self.x[0] / RAD_PER_COUNT))
        el = self.rest[1] + int(round(self.x[1] / RAD_PER_COUNT))
        self.seq += 1
        self.log.append(EncoderSample(self.now_ns(), self.now_ns(), self.seq, sh, el, True))

    # motor
    def enable(self, *, countdown: bool = True) -> None:
        pass

    def send_torque_closed_loop(self, iq_control: int):
        self.pending.append((self.t + self.delay_s, int(iq_control)))
        return type("Reply", (), {"current_raw": self.applied, "speed_raw": 0, "encoder": 0})()

    def stop(self) -> None:
        self.stopped += 1
        self.pending.append((self.t, 0))

    vbus = 24.3

    def read_state1(self):
        return type("State1", (), {"voltage_v": self.vbus, "error_byte": 0})()

    # source
    def latest(self) -> EncoderSample | None:
        return self.log[-1]

    def samples(self) -> list[EncoderSample]:
        return list(self.log)

    def close(self) -> None:
        pass


@pytest.fixture(scope="module")
def dyn() -> AcrobatDynamics:
    # The rig tests check the tool's logic, so they use a lightly damped plant (the identified
    # drive friction would hold the arm still at the small test currents).
    return replace(
        AcrobatDynamics.from_plant(load_plant(PLANT)),
        backlash_rad=0.0, motor_damping=0.0, motor_coulomb=0.0, fs2=0.0, fsm=0.0, fc2=0.0042, b2=0.05,
    )


def _run(rig: SimRig, segments, tmp_path: Path, mode: str, **kw):
    return run_schedule(
        rig, rig, segments, tmp_path / mode, mode=mode, rate_hz=200.0,
        sleep_fn=rig.sleep, monotonic_fn=rig.monotonic, now_ns_fn=rig.now_ns, **kw,
    )


def test_hold_recovers_torque_scale(dyn, tmp_path: Path) -> None:
    k_true = 0.009
    rig = SimRig(dyn, k=k_true, delay_s=0.03)
    res = _run(rig, hold_schedule([4, -4, 8, -8], hold_s=5.0, rest_s=3.0), tmp_path, "hold")
    assert res.aborted is None and rig.stopped == 1
    p5 = base_params_from_dynamics(dyn)["p5"]
    out = analyze_hold(res.run_dir, p5=p5)
    assert out["k_nm_per_count"] == pytest.approx(k_true, rel=0.05)
    assert abs(out["both"]["friction_nm"]) < 0.01
    tilt8 = out["levels"]["8"]["tilt_deg"]
    assert tilt8 == pytest.approx(math.degrees(math.asin(k_true * 8 / p5)), abs=1.5)


def test_steps_recover_delay(dyn, tmp_path: Path) -> None:
    rig = SimRig(replace(dyn, b1=0.3), k=0.009, delay_s=0.040)  # shoulder damped so it settles between steps
    res = _run(rig, step_schedule(10, count=6, on_s=0.5, off_s=3.0), tmp_path, "step")
    assert res.aborted is None
    out = analyze_steps(res.run_dir)
    assert out["steps_skipped_not_at_rest"] <= 2
    assert out["motion_delay_ms_median"] == pytest.approx(40.0, abs=8.0)
    assert out["current_delay_ms_median"] == pytest.approx(40.0, abs=8.0)


def test_tilt_limit_aborts_and_stops(dyn, tmp_path: Path) -> None:
    rig = SimRig(dyn, k=0.03, delay_s=0.0)  # 8 counts ≈ 0.24 N·m ≈ 54° tilt
    res = _run(rig, hold_schedule([8], hold_s=5.0), tmp_path, "hold", limits=Limits(tilt_deg=30.0))
    assert res.aborted is not None and "tilt" in res.aborted
    assert rig.stopped == 1


def test_stale_stream_aborts(dyn, tmp_path: Path) -> None:
    rig = SimRig(dyn, k=0.009, delay_s=0.0)
    rig._emit = lambda: None  # stream dies after the rest window
    rig.log = [EncoderSample(0, 0, i, *rig.rest, True) for i in range(20)]
    res = _run(rig, hold_schedule([4]), tmp_path, "hold")
    assert res.aborted is not None and "stale" in res.aborted
    assert rig.stopped == 1


def test_no_stream_refuses_before_enable(dyn, tmp_path: Path) -> None:
    rig = SimRig(dyn, k=0.009, delay_s=0.0)
    rig._emit = lambda: None
    rig.log = []
    with pytest.raises(SafetyError):
        _run(rig, hold_schedule([4]), tmp_path, "hold")
    assert rig.stopped == 0


def test_schedules_respect_probe_cap() -> None:
    with pytest.raises(SafetyError):
        hold_schedule([1025])
    with pytest.raises(SafetyError):
        step_schedule(1025)


def test_cli_dry_run_sends_nothing(capsys) -> None:
    assert ident_main(["hold", "--config", "configs/example.yaml", "--levels", "2", "4"]) == 0
    assert "dry-run" in capsys.readouterr().out


def test_cli_live_needs_second_gate_and_confirm() -> None:
    assert ident_main(["step", "--config", "configs/example.yaml", "--confirm-live"]) == 1
    assert ident_main(["step", "--config", "configs/example.yaml", "--confirm-live", "--confirm-ident"], confirm_fn=lambda: "no") == 1


def test_profile_run_and_fit_recover_torque_scale(dyn, tmp_path: Path) -> None:
    """Multi-sine current profile on the simulated rig; the log fit recovers k and inertia."""
    from acrobat.identify.excitation_design import make_torque_profile
    from acrobat.identify.rig import fit_runs, profile_schedule

    k_true = 0.002
    rig = SimRig(dyn, k=k_true, delay_s=0.0)
    shape = make_torque_profile(250.0, freqs_hz=(0.3, 0.5, 0.8, 1.2, 1.8), duration_s=25.0, dt_s=0.005)
    segs = profile_schedule([int(round(v)) for v in shape.tau_nm], dt_s=0.005)
    res = _run(rig, segs, tmp_path, "profile", limits=Limits(tilt_deg=float("inf"), shoulder_deg=170.0, speed_rad_s=40.0))
    assert res.aborted is None, res.aborted
    truth = base_params_from_dynamics(dyn)
    out = fit_runs([res.run_dir], p5=truth["p5"], torque_signal="command", motor_friction=False)
    vals = out["fit"]["values"]
    assert vals["k"] == pytest.approx(k_true, rel=0.10)
    assert vals["p1"] == pytest.approx(truth["p1"], rel=0.10)
    assert len(out["cogging_check"]["mean_residual_nm"]) == 36


def test_saved_zero_overrides_start_pose(dyn, tmp_path: Path) -> None:
    from acrobat.identify.rig import load_zero, save_zero

    rig = SimRig(dyn, k=0.002, delay_s=0.0)
    zero = (rig.rest[0] - 100, rig.rest[1])  # true hanging pose 100 counts away from the start pose
    path = save_zero(tmp_path / "zero.json", zero)
    assert load_zero(path) == zero
    res = _run(rig, hold_schedule([4], hold_s=1.0, rest_s=0.5), tmp_path, "hold", zero=zero)
    assert res.summary["zero_source"] == "saved hanging zero"
    assert res.summary["start_pose_deg"]["q1"] == pytest.approx(100 * 360 / 16384, abs=1e-6)


def test_free_swing_mask_skips_hand_contact() -> None:
    from acrobat.identify.rig import free_swing_mask

    t = np.arange(0.0, 20.0, 0.002)
    q = np.zeros_like(t)
    lift = (t >= 2.0) & (t < 4.0)
    q[lift] = np.radians(60.0) * (t[lift] - 2.0) / 2.0           # hand lifts slowly to 60 deg
    hold = (t >= 4.0) & (t < 5.0)
    q[hold] = np.radians(60.0)                                     # hand holds
    free = t >= 5.0
    q[free] = np.radians(60.0) * np.exp(-0.3 * (t[free] - 5.0)) * np.cos(5.9 * (t[free] - 5.0))
    mask = free_swing_mask(t, q)
    assert not np.any(mask[(t > 1.5) & (t < 5.0)])                 # no lift or hold samples
    assert np.count_nonzero(mask & (t > 5.0)) / 500.0 > 5.0        # several seconds of free swing kept


def test_free_swing_mask_drops_window_cut_off_by_log_end() -> None:
    from acrobat.identify.rig import free_swing_mask

    t = np.arange(0.0, 12.0, 0.002)
    q = np.zeros_like(t)
    lift = (t >= 1.0) & (t < 3.0)
    q[lift] = np.radians(60.0) * (t[lift] - 1.0) / 2.0
    q[(t >= 3.0) & (t < 4.0)] = np.radians(60.0)
    free = t >= 4.0
    # light damping: still swinging when the log ends, so the catch may be inside
    q[free] = np.radians(60.0) * np.exp(-0.05 * (t[free] - 4.0)) * np.cos(5.9 * (t[free] - 4.0))
    assert not np.any(free_swing_mask(t, q))


def test_bus_overvoltage_aborts_and_stops(dyn, tmp_path: Path) -> None:
    rig = SimRig(dyn, k=0.002, delay_s=0.0)
    rig.vbus = 28.5
    res = _run(rig, hold_schedule([4], hold_s=2.0), tmp_path, "hold")
    assert res.aborted is not None and "bus voltage" in res.aborted
    assert rig.stopped == 1
    assert res.summary["vbus_max_seen_v"] == pytest.approx(28.5)


def test_drive_loss_mid_run_keeps_logs(dyn, tmp_path: Path) -> None:
    """An e-stop cuts the drive: commands and the final stop time out, but the run is saved."""
    rig = SimRig(dyn, k=0.002, delay_s=0.0)
    send = rig.send_torque_closed_loop

    def send_until_estop(iq: int):
        if rig.t > 2.0:
            raise CommunicationError("Timed out waiting for reply 0xA1 from 0x141 on can0")
        return send(iq)

    def dead_stop() -> None:
        raise CommunicationError("Timed out waiting for reply 0x80 from 0x141 on can0")

    rig.send_torque_closed_loop = send_until_estop
    rig.stop = dead_stop
    res = _run(rig, hold_schedule([4], hold_s=5.0), tmp_path, "hold")
    assert res.aborted is not None and res.aborted.startswith("drive stopped answering")
    assert res.summary["stop_error"] is not None
    assert (res.run_dir / "commands.csv").exists() and res.command_rows > 100
    enc_t = [s.rx_ns for s in rig.log]
    assert (enc_t[-1] - enc_t[0]) / 1e9 > 4.5  # encoders logged ~3 s past the drive loss
