"""CLI tests for acrobat-incremental-position-test (no SocketCAN hardware)."""

from __future__ import annotations

import copy
from pathlib import Path

import can
import pytest

from acrobat.cli.incremental_position import (
    POST_COMMAND_SAMPLE_OFFSETS_S,
    main,
    run_incremental_position_test,
)
from acrobat.config import parse_config
from acrobat.protocol import build_incremental_angle, build_read_multi_turn, payload_hex
from fixtures.ms12025_v3_0x92 import (
    MS12025_V3_0X92_AFTER_CW,
    MS12025_V3_0X92_BEFORE_CW,
)
from test_motor import (
    FakeBus,
    ROOT,
    _STATE1_REPLY,
    _config,
    _install_bus,
)

_A8_STATUS = bytes([0xA8, 0x20, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
_A8_COMMAND = build_incremental_angle(angle_deg=0.25, speed_dps=2.0)


def _noop_countdown(*_args: object, **_kwargs: object) -> None:
    return None


def _tmp_config(
    tmp_path: Path,
    *,
    timeout_s: float | None = None,
    max_incremental_angle_deg: float | None = None,
):
    raw = copy.deepcopy(_config().raw)
    logging_key = "data_root" if "data_root" in raw["logging"] else "data_root"
    raw["logging"][logging_key] = str(tmp_path)
    if timeout_s is not None:
        raw["can"]["timeout_s"] = timeout_s
    if max_incremental_angle_deg is not None:
        raw["safety"]["max_incremental_angle_deg"] = max_incremental_angle_deg
    return parse_config(raw)


def _frame(data: bytes, arbitration_id: int = 0x141) -> can.Message:
    return can.Message(
        arbitration_id=arbitration_id,
        data=data,
        is_extended_id=False,
    )


def _sent_cmds(bus: FakeBus) -> list[int]:
    return [bytes(msg.data)[0] for msg in bus.sent]


def _queue_post_command_window(bus: FakeBus, *, post_state1: bytes = _STATE1_REPLY) -> None:
    bus.replies.extend([_frame(MS12025_V3_0X92_AFTER_CW)] * len(POST_COMMAND_SAMPLE_OFFSETS_S))
    bus.replies.append(_frame(post_state1))


def _queue_happy_path(bus: FakeBus) -> None:
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS),
        ]
    )
    _queue_post_command_window(bus)


_HAPPY_SENT = [0x9A, 0x92, 0xA8, 0x92, 0x92, 0x92, 0x92, 0x9A, 0x81]


def test_confirm_motion_required_does_not_open_can(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open without --confirm-motion")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    assert main(["--delta-deg", "0.25", "--speed-dps", "2.0"]) == 2


def test_hard_limit_rejection_does_not_open_can(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open when limits are rejected")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    assert (
        main(
            [
                "--delta-deg",
                "0.26",
                "--speed-dps",
                "2.0",
                "--confirm-motion",
                "--config",
                str(ROOT / "configs" / "example.yaml"),
            ]
        )
        == 2
    )
    assert (
        main(
            [
                "--delta-deg",
                "0.25",
                "--speed-dps",
                "3.0",
                "--confirm-motion",
                "--config",
                str(ROOT / "configs" / "example.yaml"),
            ]
        )
        == 2
    )


def test_yaml_cap_rejects_without_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open when YAML caps reject the move")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    config = _tmp_config(tmp_path, max_incremental_angle_deg=0.1)
    yaml_path = tmp_path / "tight.yaml"
    yaml_path.write_text((ROOT / "configs" / "example.yaml").read_text())
    text = yaml_path.read_text().replace(
        "max_incremental_angle_deg: 1.0", "max_incremental_angle_deg: 0.1"
    )
    yaml_path.write_text(text)
    assert (
        main(
            [
                "--delta-deg",
                "0.25",
                "--speed-dps",
                "2.0",
                "--confirm-motion",
                "--config",
                str(yaml_path),
            ]
        )
        == 2
    )
    assert config.safety.max_incremental_angle_deg == pytest.approx(0.1)


def test_dry_run_never_opens_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("dry-run must not open CAN")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    monkeypatch.chdir(tmp_path)
    rc = main(
        [
            "--delta-deg",
            "0.25",
            "--speed-dps",
            "2.0",
            "--confirm-motion",
            "--dry-run",
            "--config",
            str(ROOT / "configs" / "example.yaml"),
        ]
    )
    assert rc == 0


def test_happy_path_sends_one_a8_and_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_happy_path(bus)
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus) == _HAPPY_SENT
    assert bytes(bus.sent[2].data) == _A8_COMMAND
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert bus.kwargs["receive_own_messages"] is False
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert payload_hex(_A8_COMMAND) in csv_text
    assert payload_hex(_A8_STATUS) in csv_text
    assert csv_text.count("angle_sample") == 4
    assert "postflight_state1" in csv_text
    assert "0.25" in csv_text
    assert "2.0" in csv_text
    assert "81" in csv_text


def test_countdown_keyboardinterrupt_sends_stop_without_a8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend([_frame(_STATE1_REPLY), _frame(MS12025_V3_0X92_BEFORE_CW)])
    _install_bus(monkeypatch, bus)

    def boom(*_args: object, **_kwargs: object) -> None:
        raise KeyboardInterrupt

    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=boom,
        sleep_fn=lambda _s: None,
    )
    assert rc == 130
    assert 0xA8 not in _sent_cmds(bus)
    assert 0x81 in _sent_cmds(bus)
    assert 0x88 not in _sent_cmds(bus)


def test_preflight_fault_sends_stop_without_a8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    fault = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x01])
    bus.replies.append(_frame(fault))
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus) == [0x9A, 0x81]


def test_preflight_voltage_sends_stop_without_a8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    low = bytes([0x9A, 0x00, 0x00, 0x64, 0x00, 0x00, 0x00, 0x00])
    bus.replies.append(_frame(low))
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus) == [0x9A, 0x81]


def test_a8_echo_times_out_and_sends_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_COMMAND),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path, timeout_s=0.05),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert 0xA8 in _sent_cmds(bus)
    assert 0x81 in _sent_cmds(bus)
    assert _sent_cmds(bus).count(0x92) == 1


def test_wrong_id_short_dlc_wrong_command_then_valid_a8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS, arbitration_id=0x241),
            _frame(_A8_STATUS[:7]),
            _frame(bytes([0x9A]) + _A8_STATUS[1:]),
            _frame(_A8_STATUS),
        ]
    )
    _queue_post_command_window(bus)
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus) == _HAPPY_SENT
    assert _sent_cmds(bus).count(0x81) == 1


def test_operation_timeout_sends_stop(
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
        return 0.0 if calls["n"] < 2 else 9.0

    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
        monotonic_fn=monotonic,
    )
    assert rc == 1
    assert 0xA8 in _sent_cmds(bus)
    assert 0x81 in _sent_cmds(bus)
    assert _sent_cmds(bus).count(0x92) == 1


def test_stop_on_exception_during_after_angle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS),
            _frame(build_read_multi_turn()),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path, timeout_s=0.05),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert 0x81 in _sent_cmds(bus)
    assert _sent_cmds(bus).count(0x81) == 1
    assert 0x88 not in _sent_cmds(bus)


class _Clock:
    def __init__(self) -> None:
        self.t = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.sleeps.append(dt)
        self.t += dt


def test_timed_samples_then_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bus = FakeBus()
    _queue_happy_path(bus)
    _install_bus(monkeypatch, bus)
    clock = _Clock()
    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
    )
    assert rc == 0
    assert clock.sleeps == pytest.approx([0.25, 0.25, 0.50, 1.0])
    assert _sent_cmds(bus) == _HAPPY_SENT
    assert _sent_cmds(bus).count(0x81) == 1
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "0.250" in csv_text
    assert "0.500" in csv_text
    assert "1.000" in csv_text
    assert "2.000" in csv_text
    assert csv_text.count("angle_sample") == 4
    out = capsys.readouterr().out
    assert "angle time series" in out
    assert "settled delta" in out


def test_interrupt_during_sampling_sends_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_happy_path(bus)
    _install_bus(monkeypatch, bus)

    def boom(_dt: float) -> None:
        raise KeyboardInterrupt

    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=boom,
    )
    assert rc == 130
    assert 0xA8 in _sent_cmds(bus)
    assert _sent_cmds(bus).count(0x92) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert 0x88 not in _sent_cmds(bus)


def test_timeout_during_sampling_sends_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS),
            _frame(MS12025_V3_0X92_AFTER_CW),
        ]
    )
    _install_bus(monkeypatch, bus)
    clock = _Clock()

    def sleep(dt: float) -> None:
        clock.sleep(dt)
        if len(clock.sleeps) >= 2:
            clock.t = 9.0

    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=sleep,
        monotonic_fn=clock.monotonic,
    )
    assert rc == 1
    assert 0xA8 in _sent_cmds(bus)
    assert _sent_cmds(bus).count(0x92) == 2
    assert _sent_cmds(bus).count(0x81) == 1


def test_postflight_error_sends_stop(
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
    fault = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x01])
    _queue_post_command_window(bus, post_state1=fault)
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus) == _HAPPY_SENT
    assert _sent_cmds(bus).count(0x81) == 1
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert csv_text.count("angle_sample") == 4
    assert "postflight_state1" in csv_text


def test_postflight_voltage_sends_stop(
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
    low = bytes([0x9A, 0x00, 0x00, 0x64, 0x00, 0x00, 0x00, 0x00])
    _queue_post_command_window(bus, post_state1=low)
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus) == _HAPPY_SENT
    assert _sent_cmds(bus).count(0x81) == 1


def test_one_stop_on_exit_happy_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_happy_path(bus)
    _install_bus(monkeypatch, bus)
    rc = run_incremental_position_test(
        _tmp_config(tmp_path),
        delta_deg=0.25,
        speed_dps=2.0,
        dry_run=False,
        countdown_fn=_noop_countdown,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus).count(0x81) == 1
    assert _sent_cmds(bus)[-1] == 0x81
