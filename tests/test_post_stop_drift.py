"""CLI tests for acrobat-post-stop-drift (no SocketCAN hardware)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import can
import pytest

from acrobat.cli.incremental_position import POST_COMMAND_SAMPLE_OFFSETS_S
from acrobat.cli.post_stop_drift import (
    OPERATOR_CONFIRM,
    OPERATOR_EXTENDED_CONFIRM,
    POST_STOP_SAMPLE_OFFSETS_S,
    main,
    run_post_stop_drift,
)
from acrobat.config import parse_config
from acrobat.protocol import build_incremental_angle, build_stop, payload_hex
from fixtures.ms12025_v3_0x92 import (
    MS12025_V3_0X92_AFTER_CW,
    MS12025_V3_0X92_AFTER_CW_DEG,
    MS12025_V3_0X92_BEFORE_CW,
    MS12025_V3_0X92_BEFORE_CW_DEG,
)
from test_motor import FakeBus, ROOT, _STATE1_REPLY, _config, _install_bus

_A8_STATUS = bytes([0xA8, 0x20, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
_ALLOWED = frozenset({0x81, 0x92, 0x9A, 0xA8})


def _noop_countdown(*_args: object, **_kwargs: object) -> None:
    return None


def _confirm() -> str:
    return OPERATOR_CONFIRM


def _confirm_extended() -> str:
    return OPERATOR_EXTENDED_CONFIRM


def _tmp_config(tmp_path: Path, *, timeout_s: float | None = None):
    raw = copy.deepcopy(_config().raw)
    raw["logging"]["data_root"] = str(tmp_path)
    if timeout_s is not None:
        raw["can"]["timeout_s"] = timeout_s
    return parse_config(raw)


def _frame(data: bytes, arbitration_id: int = 0x141) -> can.Message:
    return can.Message(
        arbitration_id=arbitration_id, data=data, is_extended_id=False
    )


def _sent_cmds(bus: FakeBus) -> list[int]:
    return [bytes(msg.data)[0] for msg in bus.sent]


def _queue_happy(bus: FakeBus) -> None:
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS),
            *[_frame(MS12025_V3_0X92_AFTER_CW)] * len(POST_COMMAND_SAMPLE_OFFSETS_S),
            _frame(_STATE1_REPLY),
            *[_frame(MS12025_V3_0X92_AFTER_CW)] * len(POST_STOP_SAMPLE_OFFSETS_S),
            _frame(_STATE1_REPLY),
        ]
    )


class _Clock:
    def __init__(self) -> None:
        self.t = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.sleeps.append(dt)
        self.t += dt


@pytest.fixture(autouse=True)
def _fast_drains(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("acrobat.cli.post_stop_drift.STARTUP_DRAIN_S", 0.0)
    monkeypatch.setattr("acrobat.cli.post_stop_drift.STOP_RESIDUE_DRAIN_S", 0.0)


def test_confirm_drift_required(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open without --confirm-drift")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    assert main(["--delta-deg", "0.25", "--live"]) == 2


def test_live_required_default_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("default must not open CAN")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    monkeypatch.chdir(tmp_path)
    rc = main(
        [
            "--confirm-drift",
            "--delta-deg",
            "0.25",
            "--config",
            str(ROOT / "configs" / "example.yaml"),
        ]
    )
    assert rc == 0
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["dry_run"] is True


def test_operator_confirm_blocks_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open unless CONFIRM")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=lambda: "nope",
    )
    assert rc == 2


def test_payload_packing_all_permitted_deltas() -> None:
    for delta in (0.10, -0.10, 0.25, -0.25):
        payload = build_incremental_angle(angle_deg=delta, speed_dps=2.0)
        assert payload[0] == 0xA8
        assert payload[2:4] == bytes([0x02, 0x00])


def test_hard_limit_rejection(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open on limit rejection")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    assert (
        main(
            [
                "--confirm-drift",
                "--live",
                "--delta-deg",
                "0.15",
                "--config",
                str(ROOT / "configs" / "example.yaml"),
            ]
        )
        == 2
    )


def test_happy_path_schedule_and_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_happy(bus)
    _install_bus(monkeypatch, bus)
    clock = _Clock()
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
    )
    assert rc == 0
    assert clock.sleeps[:4] == pytest.approx([0.25, 0.25, 0.50, 1.0])
    # post-stop waits relative to stop time: 0.25,0.25,0.5,1,3,5
    assert clock.sleeps[4:10] == pytest.approx([0.25, 0.25, 0.50, 1.0, 3.0, 5.0])
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert set(_sent_cmds(bus)) <= _ALLOWED
    assert 0x88 not in _sent_cmds(bus)
    assert 0xA0 not in _sent_cmds(bus)
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["ok"] is True
    assert summary["start_angle_deg"] == pytest.approx(MS12025_V3_0X92_BEFORE_CW_DEG)
    assert summary["pre_stop_settled_angle_deg"] == pytest.approx(
        MS12025_V3_0X92_AFTER_CW_DEG
    )
    settled_delta = MS12025_V3_0X92_AFTER_CW_DEG - MS12025_V3_0X92_BEFORE_CW_DEG
    assert summary["pre_stop_settled_delta_deg"] == pytest.approx(settled_delta)
    assert summary["move_error_deg"] == pytest.approx(settled_delta - 0.25)
    assert len(summary["pre_stop_samples"]) == 4
    assert len(summary["post_stop_samples"]) == 6
    assert summary["drift_vs_pre_stop_deg"]["0.25"] == pytest.approx(0.0)
    assert summary["drift_vs_post_stop_025_deg"]["10"] == pytest.approx(0.0)
    assert summary["stop_sent"] is True
    assert summary["config_hash_sha256"]
    assert summary["range_level"] == "baseline"
    assert summary["extended_range"] is False
    assert summary["operator_confirmed_extended"] is False
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "pre_stop_sample" in csv_text
    assert "post_stop_sample" in csv_text
    assert "drift_vs_pre_stop_deg" in csv_text
    assert payload_hex(_A8_STATUS) in csv_text


def test_stop_residue_after_stop_allows_post_samples(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()

    class Bus(FakeBus):
        def __init__(self) -> None:
            super().__init__()
            self._inject = False

        def send(self, msg: can.Message, timeout: float | None = None) -> None:
            super().send(msg, timeout)
            if bytes(msg.data) == build_stop():
                self._inject = True

        def recv(self, timeout: float | None = None) -> can.Message | None:
            if timeout is not None and timeout <= 0 and self._inject:
                self.pending.append(_frame(build_stop()))
                self._inject = False
            return super().recv(timeout)

    bus = Bus()
    _queue_happy(bus)
    _install_bus(monkeypatch, bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.10,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus).count(0x81) == 1
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["stop_residue_expected_count"] >= 1


def test_unexpected_during_transaction_aborts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(build_stop()),
            _frame(MS12025_V3_0X92_BEFORE_CW),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert 0xA8 not in _sent_cmds(bus)
    assert _sent_cmds(bus).count(0x81) == 1


def test_host_echo_timeout_sends_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    command = build_incremental_angle(angle_deg=0.25, speed_dps=2.0)
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(command),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path, timeout_s=0.05),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1


def test_wrong_id_aborts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS, arbitration_id=0x241),
            _frame(_A8_STATUS),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0x81) == 1


def test_preflight_voltage_aborts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    low = bytes([0x9A, 0x00, 0x00, 0x64, 0x00, 0x00, 0x00, 0x00])
    bus.replies.append(_frame(low))
    _install_bus(monkeypatch, bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert 0xA8 not in _sent_cmds(bus)
    assert _sent_cmds(bus).count(0x81) == 1


def test_interrupt_sends_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_happy(bus)
    _install_bus(monkeypatch, bus)

    def boom(_dt: float) -> None:
        raise KeyboardInterrupt

    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=boom,
    )
    assert rc == 130
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1


def test_session_timeout_sends_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS),
        ]
    )
    _install_bus(monkeypatch, bus)
    calls = {"n": 0}

    def monotonic() -> float:
        calls["n"] += 1
        return 0.0 if calls["n"] < 3 else 30.0

    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
        monotonic_fn=monotonic,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1


def test_reject_half_degree_without_extended_range(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open when ±0.50 rejected")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    for delta in ("0.50", "-0.50"):
        assert (
            main(
                [
                    "--confirm-drift",
                    "--live",
                    "--delta-deg",
                    delta,
                    "--config",
                    str(ROOT / "configs" / "example.yaml"),
                ]
            )
            == 2
        )


def test_accept_half_degree_dry_run_with_extended_range(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("dry-run extended must not open CAN")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    monkeypatch.chdir(tmp_path)
    for delta in (0.50, -0.50):
        rc = main(
            [
                "--confirm-drift",
                "--extended-range",
                "--delta-deg",
                str(delta),
                "--config",
                str(ROOT / "configs" / "example.yaml"),
            ]
        )
        assert rc == 0
    summaries = list(tmp_path.rglob("summary.json"))
    assert len(summaries) == 2
    for path in summaries:
        summary = json.loads(path.read_text())
        assert summary["dry_run"] is True
        assert summary["extended_range"] is True
        assert summary["range_level"] == "extended"
        assert summary["operator_confirmed_extended"] is False
        assert abs(summary["requested_delta_deg"]) == pytest.approx(0.50)
        assert summary["command_hex"].startswith("A8 00 02 00")


def test_reject_above_half_even_with_extended(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open above ±0.50")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    assert (
        main(
            [
                "--confirm-drift",
                "--live",
                "--extended-range",
                "--delta-deg",
                "0.51",
                "--config",
                str(ROOT / "configs" / "example.yaml"),
            ]
        )
        == 2
    )


def test_live_extended_requires_both_confirmations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open without EXTENDED")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.50,
        speed_dps=2.0,
        dry_run=False,
        extended_range=True,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        extended_confirm_fn=lambda: "nope",
    )
    assert rc == 2
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["abort_reason"] == "operator_did_not_confirm_extended"
    assert summary["operator_confirmed_extended"] is False


def test_live_extended_missing_confirm_blocks_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open without CONFIRM")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.50,
        speed_dps=2.0,
        dry_run=False,
        extended_range=True,
        countdown_fn=_noop_countdown,
        confirm_fn=lambda: "nope",
        extended_confirm_fn=_confirm_extended,
    )
    assert rc == 2


def test_live_extended_happy_path_one_a8_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bus = FakeBus()
    _queue_happy(bus)
    _install_bus(monkeypatch, bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.50,
        speed_dps=2.0,
        dry_run=False,
        extended_range=True,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        extended_confirm_fn=_confirm_extended,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert set(_sent_cmds(bus)) <= _ALLOWED
    a8_idx = _sent_cmds(bus).index(0xA8)
    assert bytes(bus.sent[a8_idx].data) == build_incremental_angle(
        angle_deg=0.50, speed_dps=2.0
    )
    out = capsys.readouterr().out
    assert "EXTENDED-RANGE CHARACTERIZATION" in out
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["range_level"] == "extended"
    assert summary["extended_range"] is True
    assert summary["operator_confirmed_extended"] is True
    assert summary["requested_delta_deg"] == pytest.approx(0.50)
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "extended" in csv_text


def test_baseline_tenth_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_happy(bus)
    _install_bus(monkeypatch, bus)
    rc = run_post_stop_drift(
        _tmp_config(tmp_path),
        delta_deg=0.10,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["range_level"] == "baseline"
    assert summary["extended_range"] is False
    assert summary["operator_confirmed_extended"] is False
