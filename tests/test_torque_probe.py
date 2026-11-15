"""Torque closed-loop 0xA1 probe (fake bus only; no live CAN)."""

from __future__ import annotations

import csv
import json
import struct
from pathlib import Path

import can
import pytest

from acrobat.campaign.schema import CAMPAIGN_TEST_TYPES, TEST_TORQUE_PROBE
from acrobat.campaign.torque_probe import (
    DEFAULT_IQ_CONTROL,
    classify_torque_support,
    run_torque_probe,
    validate_torque_probe_args,
)
from acrobat.cli.torque_probe import main as torque_main
from acrobat.config import load_config
from acrobat.exceptions import SafetyError
from acrobat.protocol import (
    CMD_ENABLE,
    CMD_INCREMENTAL_ANGLE,
    CMD_READ_MULTI_TURN,
    CMD_READ_STATE1,
    CMD_READ_STATE2,
    CMD_STOP,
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


class AutoReplyBus:
    """Minimal python-can stand-in that replies from the last TX opcode."""

    def __init__(self, *, a1_reply: bool = True, hold_current: int = 0) -> None:
        self.kwargs: dict[str, object] = {}
        self.sent: list[can.Message] = []
        self.pending: list[can.Message] = []
        self.replies: list[can.Message] = []
        self.shutdown_calls = 0
        self.a1_reply = a1_reply
        self.hold_current = hold_current
        self._iq = 0

    def send(self, msg: can.Message, timeout: float | None = None) -> None:
        del timeout
        self.sent.append(msg)
        data = bytes(msg.data)
        cmd = data[0]
        reply: bytes | None = None
        if cmd == CMD_READ_STATE1:
            reply = _STATE1_OK
        elif cmd == CMD_READ_STATE2:
            reply = struct.pack("<BbhhH", CMD_READ_STATE2, 25, self._iq, 0, 1000)
        elif cmd == CMD_READ_MULTI_TURN:
            reply = MS12025_V3_0X92_BEFORE_CW
        elif cmd == CMD_TORQUE_CLOSED_LOOP:
            self._iq = int.from_bytes(data[4:6], "little", signed=True)
            if self.a1_reply:
                current = self.hold_current if self.hold_current else self._iq
                self._iq = current
                reply = struct.pack(
                    "<BbhhH", CMD_TORQUE_CLOSED_LOOP, 25, current, 0, 1000
                )
            else:
                self._iq = 0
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


def _install_bus(monkeypatch: pytest.MonkeyPatch, bus: AutoReplyBus) -> None:
    def factory(**kwargs: object) -> AutoReplyBus:
        bus.kwargs = kwargs
        return bus

    monkeypatch.setattr("acrobat.motor.can.Bus", factory)


def _opcodes(bus: AutoReplyBus) -> list[int]:
    return [bytes(msg.data)[0] for msg in bus.sent]


def test_not_a_campaign_test_type() -> None:
    assert TEST_TORQUE_PROBE == "torque_probe"
    assert TEST_TORQUE_PROBE not in CAMPAIGN_TEST_TYPES


def test_campaign_session_never_enables_torque_flag() -> None:
    text = (ROOT / "src" / "acrobat" / "campaign" / "session.py").read_text(
        encoding="utf-8"
    )
    assert "allow_torque_closed_loop" not in text


def test_validate_iq_bounds() -> None:
    assert validate_torque_probe_args(
        iq_control=8, hold_s=1.0, sample_hz=10.0
    ) == (8, 1.0, 10.0)
    with pytest.raises(SafetyError):
        validate_torque_probe_args(iq_control=0, hold_s=1.0, sample_hz=10.0)
    with pytest.raises(SafetyError):
        validate_torque_probe_args(iq_control=1025, hold_s=1.0, sample_hz=10.0)
    with pytest.raises(SafetyError):
        validate_torque_probe_args(iq_control=8, hold_s=0.1, sample_hz=10.0)


def test_classify_unsupported() -> None:
    result = classify_torque_support(
        a1_reply_accepted=False,
        a1_timed_out=True,
        commanded_iq=8,
        baseline_current_raw=0,
        hold_current_raw=[0, 0],
        a1_reply_current_raw=None,
        abs_angle_delta_deg=0.0,
        peak_abs_speed_raw=0,
    )
    assert result["verdict"] == "unsupported_or_unresponsive"
    assert result["claims_newton_metres"] is False


def test_classify_iq_feedback() -> None:
    result = classify_torque_support(
        a1_reply_accepted=True,
        a1_timed_out=False,
        commanded_iq=8,
        baseline_current_raw=0,
        hold_current_raw=[8, 7],
        a1_reply_current_raw=8,
        abs_angle_delta_deg=0.0,
        peak_abs_speed_raw=0,
    )
    assert result["verdict"] == "iq_feedback_present"
    assert result["sign_consistent_with_command"] is True


def test_classify_reply_without_effort() -> None:
    result = classify_torque_support(
        a1_reply_accepted=True,
        a1_timed_out=False,
        commanded_iq=8,
        baseline_current_raw=0,
        hold_current_raw=[0, 0],
        a1_reply_current_raw=0,
        abs_angle_delta_deg=0.0,
        peak_abs_speed_raw=0,
    )
    assert result["verdict"] == "a1_reply_without_effort"


def test_dry_run_writes_not_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(**kwargs: object) -> None:
        raise AssertionError(f"can.Bus must not open in dry-run: {kwargs}")

    monkeypatch.setattr("acrobat.motor.can.Bus", boom)
    code = run_torque_probe(
        load_config(EXAMPLE),
        iq_control=DEFAULT_IQ_CONTROL,
        hold_s=1.0,
        sample_hz=10.0,
        dry_run=True,
    )
    assert code == 0
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert run_dir.name.startswith("torque_probe_")
    assert summary["ok"] is True
    assert summary["support"]["verdict"] == "not_run"
    assert summary["dry_run"] is True


def test_cli_dry_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(**kwargs: object) -> None:
        raise AssertionError("can.Bus must not open")

    monkeypatch.setattr("acrobat.motor.can.Bus", boom)
    code = torque_main(["--config", str(EXAMPLE)])
    assert code == 0
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    assert run_dir.name.startswith("torque_probe_")


def test_cli_live_requires_second_gate() -> None:
    code = torque_main(
        ["--config", str(EXAMPLE), "--confirm-live"]
    )
    assert code == 2


def test_cli_rejects_wrong_confirm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(**kwargs: object) -> None:
        raise AssertionError("can.Bus must not open without CONFIRM")

    monkeypatch.setattr("acrobat.motor.can.Bus", boom)
    code = torque_main(
        [
            "--config",
            str(EXAMPLE),
            "--confirm-live",
            "--confirm-torque-probe",
        ],
        confirm_fn=lambda: "nope",
    )
    assert code == 2


def test_live_iq_feedback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bus = AutoReplyBus(a1_reply=True)
    _install_bus(monkeypatch, bus)
    monkeypatch.chdir(tmp_path)
    clock = _Clock()
    code = run_torque_probe(
        load_config(EXAMPLE),
        iq_control=8,
        hold_s=0.5,
        sample_hz=10.0,
        dry_run=False,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        countdown_fn=lambda *a, **k: None,
        utc_fn=lambda: "2026-08-28T12:00:00.000000Z",
    )
    assert code == 0
    opcodes = _opcodes(bus)
    assert CMD_TORQUE_CLOSED_LOOP in opcodes
    assert CMD_ENABLE in opcodes
    assert CMD_STOP in opcodes
    assert not _FORBIDDEN_TX.intersection(opcodes)
    assert bytes(next(m.data for m in bus.sent if bytes(m.data)[0] == 0xA1)) == (
        build_torque_closed_loop(8)
    )
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["support"]["verdict"] == "iq_feedback_present"
    assert summary["claims_newton_metres"] is False
    with (run_dir / "raw.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert any(r["event"] == "a1_reply" for r in rows)


def test_live_timeout_is_unsupported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = AutoReplyBus(a1_reply=False)
    _install_bus(monkeypatch, bus)
    monkeypatch.chdir(tmp_path)
    clock = _Clock()
    code = run_torque_probe(
        load_config(EXAMPLE),
        iq_control=8,
        hold_s=0.5,
        sample_hz=10.0,
        dry_run=False,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        countdown_fn=lambda *a, **k: None,
        utc_fn=lambda: "2026-08-28T12:00:00.000000Z",
    )
    assert code == 0
    opcodes = _opcodes(bus)
    assert CMD_TORQUE_CLOSED_LOOP in opcodes
    assert CMD_STOP in opcodes
    assert not _FORBIDDEN_TX.intersection(opcodes)
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["support"]["verdict"] == "unsupported_or_unresponsive"


def test_cli_live_with_confirm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = AutoReplyBus(a1_reply=True)
    _install_bus(monkeypatch, bus)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "acrobat.campaign.torque_probe.warn_and_countdown",
        lambda *a, **k: None,
    )
    code = torque_main(
        [
            "--config",
            str(EXAMPLE),
            "--confirm-live",
            "--confirm-torque-probe",
            "--hold-s",
            "0.5",
        ],
        confirm_fn=lambda: OPERATOR_LIVE_CONFIRM,
    )
    assert code == 0
    assert CMD_TORQUE_CLOSED_LOOP in _opcodes(bus)
    assert not _FORBIDDEN_TX.intersection(_opcodes(bus))
