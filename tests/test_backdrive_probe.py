"""Powered backdrive probe (fake bus only; no live CAN)."""

from __future__ import annotations

import json
import struct
from pathlib import Path

import can
import pytest

from acrobat.campaign.backdrive_probe import (
    DEFAULT_DURATION_S,
    classify_backdrivability,
    run_backdrive_probe,
    validate_backdrive_probe_args,
)
from acrobat.campaign.schema import CAMPAIGN_TEST_TYPES, TEST_BACKDRIVE_PROBE
from acrobat.cli.backdrive_probe import main as backdrive_main
from acrobat.config import load_config
from acrobat.exceptions import SafetyError
from acrobat.motor import MotorCAN
from acrobat.protocol import (
    CMD_INCREMENTAL_ANGLE,
    CMD_READ_MULTI_TURN,
    CMD_READ_STATE2,
    CMD_TORQUE_CLOSED_LOOP,
    build_torque_closed_loop,
)
from acrobat.safety import OPERATOR_LIVE_CONFIRM
from fixtures.ms12025_v3_0x92 import MS12025_V3_0X92_BEFORE_CW

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "configs" / "example.yaml"
_STATE1_OK = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
_FORBIDDEN_TX = {0xA0, 0xA2, 0xA4, CMD_INCREMENTAL_ANGLE, 0x280}


class _Clock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.sleeps.append(float(dt))
        self.t += max(float(dt), 0.0)


class BackdriveBus:
    """Fake bus: angle ramps when 'backdrive' enabled after torque enter."""

    def __init__(self, *, backdrive: bool = True) -> None:
        self.kwargs: dict[str, object] = {}
        self.sent: list[can.Message] = []
        self.pending: list[can.Message] = []
        self.replies: list[can.Message] = []
        self.shutdown_calls = 0
        self.backdrive = backdrive
        self._angle_deg = -10.19
        self._sample_n = 0
        self._torque_active = False

    def send(self, msg: can.Message, timeout: float | None = None) -> None:
        del timeout
        self.sent.append(msg)
        data = bytes(msg.data)
        cmd = data[0]
        reply: bytes | None = None
        if cmd == 0x9A:
            reply = _STATE1_OK
        elif cmd == CMD_READ_STATE2:
            current = 0
            speed = 0
            if self._torque_active and self.backdrive and self._sample_n > 2:
                current = 5 if self._angle_deg > -9.0 else -4
                speed = 2 if self._angle_deg > -9.0 else -2
            reply = struct.pack("<BbhhH", CMD_READ_STATE2, 25, current, speed, 1000)
        elif cmd == CMD_READ_MULTI_TURN:
            if self._torque_active and self.backdrive:
                self._sample_n += 1
                if self._sample_n > 2:
                    self._angle_deg += 0.15
            lsb = int(round(self._angle_deg * 100))
            payload = bytearray(8)
            payload[0] = 0x92
            payload[1:8] = lsb.to_bytes(7, "little", signed=True)
            reply = bytes(payload)
        elif cmd == CMD_TORQUE_CLOSED_LOOP:
            self._torque_active = True
            reply = struct.pack("<BbhhH", CMD_TORQUE_CLOSED_LOOP, 25, 0, 0, 1000)
        if reply is not None:
            self.replies.append(
                can.Message(arbitration_id=0x141, data=reply, is_extended_id=False)
            )

    def recv(self, timeout: float | None = None) -> can.Message | None:
        if timeout is not None and timeout <= 0:
            if self.pending:
                return self.pending.pop(0)
            return None
        if self.pending:
            return self.pending.pop(0)
        if not self.replies:
            return None
        return self.replies.pop(0)

    def shutdown(self) -> None:
        self.shutdown_calls += 1


def _install_bus(monkeypatch: pytest.MonkeyPatch, bus: BackdriveBus) -> None:
    def factory(**kwargs: object) -> BackdriveBus:
        bus.kwargs = kwargs
        return bus

    monkeypatch.setattr("acrobat.motor.can.Bus", factory)


def _opcodes(bus: BackdriveBus) -> list[int]:
    return [bytes(msg.data)[0] for msg in bus.sent]


def test_not_a_campaign_test_type() -> None:
    assert TEST_BACKDRIVE_PROBE == "backdrive_probe"
    assert TEST_BACKDRIVE_PROBE not in CAMPAIGN_TEST_TYPES


def test_validate_backdrive_args() -> None:
    assert validate_backdrive_probe_args(
        iq_control=0, duration_s=20.0, sample_hz=10.0, torque_refresh_hz=10.0
    ) == (0, 20.0, 10.0, 10.0)
    with pytest.raises(SafetyError):
        validate_backdrive_probe_args(
            iq_control=8, duration_s=20.0, sample_hz=10.0, torque_refresh_hz=10.0
        )
    with pytest.raises(SafetyError):
        validate_backdrive_probe_args(
            iq_control=0, duration_s=5.0, sample_hz=10.0, torque_refresh_hz=10.0
        )
    with pytest.raises(SafetyError):
        validate_backdrive_probe_args(
            iq_control=0, duration_s=20.0, sample_hz=20.0, torque_refresh_hz=10.0
        )


def test_classify_backdrive_observed() -> None:
    result = classify_backdrivability(
        angles_deg=[0.0, 0.5, 1.2, 1.8],
        currents_raw=[0, 2, 5, 3],
        speeds_raw=[0, 1, 2, 1],
        iq_control=0,
        a1_initial_reply=True,
    )
    assert result["verdict"] == "backdrive_observed"
    assert result["backdrive_likely"] is True


def test_classify_no_motion() -> None:
    result = classify_backdrivability(
        angles_deg=[10.0, 10.01, 10.02],
        currents_raw=[0, 0, 0],
        speeds_raw=[0, 0, 0],
        iq_control=0,
        a1_initial_reply=True,
    )
    assert result["verdict"] == "no_manual_motion"


def test_dry_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(**kwargs: object) -> None:
        raise AssertionError("can.Bus must not open in dry-run")

    monkeypatch.setattr("acrobat.motor.can.Bus", boom)
    code = run_backdrive_probe(
        load_config(EXAMPLE),
        iq_control=0,
        duration_s=DEFAULT_DURATION_S,
        sample_hz=10.0,
        torque_refresh_hz=10.0,
        dry_run=True,
    )
    assert code == 0
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["backdrive"]["verdict"] == "not_run"


def test_iq_zero_allowed_with_backdrive_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    from acrobat.protocol import build_torque_closed_loop

    bus = BackdriveBus(backdrive=False)
    _install_bus(monkeypatch, bus)
    reply = struct.pack("<BbhhH", CMD_TORQUE_CLOSED_LOOP, 25, 0, 0, 1000)
    bus.replies.extend(
        [
            can.Message(arbitration_id=0x141, data=reply, is_extended_id=False),
            can.Message(arbitration_id=0x141, data=reply, is_extended_id=False),
        ]
    )
    with MotorCAN(
        load_config(EXAMPLE),
        armed=True,
        dry_run=False,
        allow_torque_closed_loop=True,
        allow_torque_zero_iq=True,
    ) as motor:
        motor._stop_on_exit = False
        motor.connect()
        got = motor.send_torque_closed_loop(0)
        motor.refresh_torque_closed_loop(0, expect_reply=True)
    assert got.current_raw == 0
    assert bytes(bus.sent[0].data) == build_torque_closed_loop(0)


def test_live_backdrive_simulated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bus = BackdriveBus(backdrive=True)
    _install_bus(monkeypatch, bus)
    monkeypatch.chdir(tmp_path)
    clock = _Clock()
    code = run_backdrive_probe(
        load_config(EXAMPLE),
        iq_control=0,
        duration_s=10.0,
        sample_hz=10.0,
        torque_refresh_hz=10.0,
        dry_run=False,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        utc_fn=lambda: "2026-08-28T13:00:00.000000Z",
        countdown_fn=lambda *a, **k: None,
    )
    assert code == 0
    opcodes = _opcodes(bus)
    assert CMD_TORQUE_CLOSED_LOOP in opcodes
    assert not _FORBIDDEN_TX.intersection(opcodes)
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["backdrive"]["verdict"] == "backdrive_observed"


def test_cli_live_gate() -> None:
    assert backdrive_main(["--config", str(EXAMPLE), "--confirm-live"]) == 2


def test_cli_live_with_confirm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bus = BackdriveBus(backdrive=True)
    _install_bus(monkeypatch, bus)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "acrobat.campaign.backdrive_probe.warn_and_countdown",
        lambda *a, **k: None,
    )
    code = backdrive_main(
        [
            "--config",
            str(EXAMPLE),
            "--confirm-live",
            "--confirm-backdrive-probe",
            "--duration-s",
            "10",
        ],
        confirm_fn=lambda: OPERATOR_LIVE_CONFIRM,
    )
    assert code == 0
    assert CMD_TORQUE_CLOSED_LOOP in _opcodes(bus)
