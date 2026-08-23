"""CLI tests for acrobat-actuator-characterize (no SocketCAN hardware)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import can
import pytest

from acrobat.cli.actuator_characterize import (
    CHARACTERIZE_MODES,
    DEFAULT_MODE,
    OPERATOR_CONFIRM,
    is_expected_stop_residue,
    main,
    planned_characterization_sequence,
    run_actuator_characterize,
)
from acrobat.cli.incremental_position import POST_COMMAND_SAMPLE_OFFSETS_S
from acrobat.config import parse_config
from acrobat.exceptions import SafetyError
from acrobat.protocol import (
    build_incremental_angle,
    build_read_state1,
    build_stop,
    parse_multi_turn,
    payload_hex,
)
from fixtures.ms12025_v3_0x92 import (
    MS12025_V3_0X92_AFTER_CW,
    MS12025_V3_0X92_AFTER_CW_DEG,
    MS12025_V3_0X92_BEFORE_CW,
    MS12025_V3_0X92_BEFORE_CW_DEG,
)
from test_motor import FakeBus, ROOT, _STATE1_REPLY, _config, _install_bus

_A8_STATUS = bytes([0xA8, 0x20, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
_ALLOWED_CMDS = frozenset({0x81, 0x92, 0x9A, 0xA8})


def _noop_countdown(*_args: object, **_kwargs: object) -> None:
    return None


def _confirm() -> str:
    return OPERATOR_CONFIRM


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


def _queue_step(bus: FakeBus, *, post_state1: bytes = _STATE1_REPLY) -> None:
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS),
            *[_frame(MS12025_V3_0X92_AFTER_CW)] * len(POST_COMMAND_SAMPLE_OFFSETS_S),
            _frame(post_state1),
            _frame(MS12025_V3_0X92_AFTER_CW),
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
def _fast_startup_drain(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("acrobat.cli.actuator_characterize.STARTUP_DRAIN_S", 0.0)
    monkeypatch.setattr("acrobat.cli.actuator_characterize.STOP_RESIDUE_DRAIN_S", 0.0)


def test_sequence_generation_and_max_six() -> None:
    assert planned_characterization_sequence(DEFAULT_MODE) == (
        0.25,
        -0.25,
        0.25,
        -0.25,
        0.25,
        -0.25,
    )
    assert planned_characterization_sequence("positive-repeatability") == (
        0.25,
        0.25,
        0.25,
    )
    assert planned_characterization_sequence("negative-repeatability") == (
        -0.25,
        -0.25,
        -0.25,
    )
    assert planned_characterization_sequence("step-linearity") == (
        0.10,
        -0.10,
        0.25,
        -0.25,
    )
    for mode, sequence in CHARACTERIZE_MODES.items():
        assert 1 <= len(sequence) <= 6
        planned_characterization_sequence(mode)
    with pytest.raises(SafetyError, match="Unknown"):
        planned_characterization_sequence("torque")


def test_confirm_gate_does_not_open_can(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open without --confirm-characterization")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    assert main(["--mode", "positive-repeatability"]) == 2


def test_default_is_dry_run_without_live(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("default must not open CAN")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    monkeypatch.chdir(tmp_path)
    rc = main(
        [
            "--confirm-characterization",
            "--mode",
            "positive-repeatability",
            "--config",
            str(ROOT / "configs" / "example.yaml"),
        ]
    )
    assert rc == 0
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["dry_run"] is True
    assert summary["planned_steps"] == 3


def test_live_plus_dry_run_stays_dry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("--dry-run must win over --live")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    monkeypatch.chdir(tmp_path)
    assert (
        main(
            [
                "--confirm-characterization",
                "--live",
                "--dry-run",
                "--mode",
                "negative-repeatability",
                "--config",
                str(ROOT / "configs" / "example.yaml"),
            ]
        )
        == 0
    )


def test_operator_confirm_required_before_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open unless operator types CONFIRM")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=lambda: "nope",
    )
    assert rc == 2


def test_yaml_cap_rejects_without_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("CAN must not open when YAML rejects the sequence")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    yaml_path = tmp_path / "tight.yaml"
    text = (ROOT / "configs" / "example.yaml").read_text().replace(
        "max_incremental_angle_deg: 1.0", "max_incremental_angle_deg: 0.05"
    )
    yaml_path.write_text(text)
    assert (
        main(
            [
                "--confirm-characterization",
                "--live",
                "--mode",
                "step-linearity",
                "--config",
                str(yaml_path),
            ]
        )
        == 2
    )


def test_happy_path_positive_repeatability(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    for _ in range(3):
        _queue_step(bus)
    _install_bus(monkeypatch, bus)
    clock = _Clock()
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
    )
    assert rc == 0
    assert clock.sleeps[:4] == pytest.approx([0.25, 0.25, 0.50, 1.0])
    assert _sent_cmds(bus).count(0xA8) == 3
    assert _sent_cmds(bus).count(0x81) == 3
    assert set(_sent_cmds(bus)) <= _ALLOWED_CMDS
    assert 0x88 not in _sent_cmds(bus)
    assert 0xA0 not in _sent_cmds(bus)
    assert 0xA1 not in _sent_cmds(bus)
    assert 0xA2 not in _sent_cmds(bus)
    assert 0xA4 not in _sent_cmds(bus)
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["completed_steps"] == 3
    assert summary["aborted_steps"] == 0
    assert summary["abort_reason"] is None
    assert summary["measurement"].startswith("internal motor-angle")
    first = summary["steps"][0]
    assert first["start_angle_deg"] == pytest.approx(MS12025_V3_0X92_BEFORE_CW_DEG)
    assert first["settled_angle_deg"] == pytest.approx(MS12025_V3_0X92_AFTER_CW_DEG)
    assert first["settled_delta_deg"] == pytest.approx(
        MS12025_V3_0X92_AFTER_CW_DEG - MS12025_V3_0X92_BEFORE_CW_DEG
    )
    assert first["command_error_deg"] == pytest.approx(first["settled_delta_deg"] - 0.25)
    assert first["direction_matched"] is True
    assert first["stop_sent"] is True
    assert first["post_stop_angle_deg"] == pytest.approx(MS12025_V3_0X92_AFTER_CW_DEG)
    assert len(first["samples"]) == 4
    assert [sample["offset_s"] for sample in first["samples"]] == list(
        POST_COMMAND_SAMPLE_OFFSETS_S
    )
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "angle_sample" in csv_text
    assert "postflight_state1" in csv_text
    assert payload_hex(_A8_STATUS) in csv_text
    assert parse_multi_turn(MS12025_V3_0X92_BEFORE_CW).layout == "data1_i56le"


def test_preflight_fault_aborts_remaining(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_step(bus)
    fault = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x01])
    bus.replies.append(_frame(fault))
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 2
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["completed_steps"] == 1
    assert summary["aborted_steps"] == 2
    assert summary["abort_reason"]


def test_postflight_voltage_aborts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    low = bytes([0x9A, 0x00, 0x00, 0x64, 0x00, 0x00, 0x00, 0x00])
    _queue_step(bus, post_state1=low)
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert 0x88 not in _sent_cmds(bus)


def test_unexpected_echo_aborts_and_stops_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    command = build_incremental_angle(angle_deg=0.25, speed_dps=2.0)
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(command),
            _frame(_A8_STATUS),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25,),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1


def test_wrong_id_is_rejected(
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
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25,),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0x81) == 1


def test_interrupt_during_sampling_sends_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_step(bus)
    _install_bus(monkeypatch, bus)

    def boom(_dt: float) -> None:
        raise KeyboardInterrupt

    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=boom,
    )
    assert rc == 130
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert _sent_cmds(bus).count(0x92) == 1


def test_timeout_during_sampling_sends_one_stop(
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

    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=sleep,
        monotonic_fn=clock.monotonic,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert _sent_cmds(bus).count(0x92) == 2
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["completed_steps"] == 0
    assert summary["aborted_steps"] == 2


def test_host_query_echo_aborts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    host_query = bytes([0xA8, 0, 0, 0, 0, 0, 0, 0])
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(host_query),
            _frame(_A8_STATUS),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25,),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1


def test_wrong_dlc_and_command_are_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS[:7]),
            _frame(bytes([0x9A]) + _A8_STATUS[1:]),
            _frame(_A8_STATUS),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1


def test_echo_only_times_out_and_stops_once(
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
    rc = run_actuator_characterize(
        _tmp_config(tmp_path, timeout_s=0.05),
        mode="positive-repeatability",
        sequence=(0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert _sent_cmds(bus).count(0x92) == 1


def test_exception_sends_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_step(bus)
    _install_bus(monkeypatch, bus)

    def boom(_dt: float) -> None:
        raise RuntimeError("sample clock failed")

    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=boom,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert 0x88 not in _sent_cmds(bus)
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["completed_steps"] == 0
    assert summary["aborted_steps"] == 3
    assert "sample clock failed" in str(summary["abort_reason"])


def test_step_linearity_dry_run_packing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_bus(**_kwargs: object) -> None:
        raise AssertionError("dry-run must not open CAN")

    monkeypatch.setattr("acrobat.motor.can.Bus", fail_bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="step-linearity",
        sequence=planned_characterization_sequence("step-linearity"),
        dry_run=True,
    )
    assert rc == 0
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["command_hex"] == [
        payload_hex(build_incremental_angle(angle_deg=0.10, speed_dps=2.0)),
        payload_hex(build_incremental_angle(angle_deg=-0.10, speed_dps=2.0)),
        payload_hex(build_incremental_angle(angle_deg=0.25, speed_dps=2.0)),
        payload_hex(build_incremental_angle(angle_deg=-0.25, speed_dps=2.0)),
    ]
    assert summary["command_hex"][0] == "A8 00 02 00 0A 00 00 00"
    assert summary["command_hex"][1] == "A8 00 02 00 F6 FF FF FF"
    assert summary["dry_run"] is True


def test_run_directory_not_overwritten(tmp_path: Path) -> None:
    config = _tmp_config(tmp_path)
    assert (
        run_actuator_characterize(
            config,
            mode="negative-repeatability",
            sequence=(-0.25, -0.25, -0.25),
            dry_run=True,
        )
        == 0
    )
    assert (
        run_actuator_characterize(
            config,
            mode="negative-repeatability",
            sequence=(-0.25, -0.25, -0.25),
            dry_run=True,
        )
        == 0
    )
    summaries = list(tmp_path.rglob("summary.json"))
    assert len(summaries) == 2
    assert summaries[0].parent != summaries[1].parent


def test_json_and_csv_schema_on_happy_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    for _ in range(3):
        _queue_step(bus)
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    for key in (
        "test_name",
        "measurement",
        "mode",
        "sequence_deg",
        "command_hex",
        "dry_run",
        "planned_steps",
        "completed_steps",
        "aborted_steps",
        "abort_reason",
        "startup_drain_count",
        "startup_drain",
        "stop_residue_drain_count",
        "stop_residue_expected_count",
        "stop_residue_drain",
        "settled_delta_by_command",
        "command_error_deg",
        "asymmetry_plus_minus_0_25",
        "net_final_angle_drift_deg",
        "settling_change_deg",
        "steps",
        "run_dir",
        "csv",
    ):
        assert key in summary
    group = summary["settled_delta_by_command"]["+0.25"]
    assert group["n"] == 3
    assert group["mean"] is not None
    assert group["stdev"] is not None
    assert summary["command_error_deg"]["mean_abs"] is not None
    assert summary["command_error_deg"]["max_abs"] is not None
    assert summary["net_final_angle_drift_deg"] == pytest.approx(
        MS12025_V3_0X92_AFTER_CW_DEG - MS12025_V3_0X92_BEFORE_CW_DEG
    )
    csv_header = next(tmp_path.rglob("raw.csv")).read_text().splitlines()[0]
    for column in (
        "event",
        "step",
        "requested_delta_deg",
        "payload_hex",
        "voltage_v",
        "error_byte",
        "angle_deg",
        "sample_offset_s",
        "settled_delta_deg",
        "command_error_deg",
        "direction_matched",
    ):
        assert column in csv_header
    assert bus.kwargs["receive_own_messages"] is False


def test_bidirectional_summary_asymmetry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    _queue_step(bus)
    _queue_step(bus)
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="bidirectional-repeatability",
        sequence=(0.25, -0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    settled = MS12025_V3_0X92_AFTER_CW_DEG - MS12025_V3_0X92_BEFORE_CW_DEG
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["completed_steps"] == 2
    assert summary["asymmetry_plus_minus_0_25"] == pytest.approx(settled + settled)
    assert summary["steps"][0]["direction_matched"] is True
    assert summary["steps"][1]["direction_matched"] is False
    assert summary["steps"][1]["settling_change_deg"] == pytest.approx(0.0)
    assert _sent_cmds(bus).count(0xA8) == 2
    assert _sent_cmds(bus).count(0x81) == 2


@pytest.mark.parametrize(
    "stale",
    [
        pytest.param(build_stop(), id="stale-0x81"),
        pytest.param(build_read_state1(), id="stale-0x9A"),
        pytest.param(MS12025_V3_0X92_BEFORE_CW, id="stale-0x92"),
    ],
)
def test_startup_stale_frame_is_drained_then_preflight_proceeds(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stale: bytes,
) -> None:
    bus = FakeBus()

    def send(msg: can.Message, timeout: float | None = None) -> None:
        assert not bus.pending, "drain must finish before any transmit"
        FakeBus.send(bus, msg, timeout)

    bus.send = send  # type: ignore[method-assign]
    bus.pending.append(_frame(stale))
    _queue_step(bus)
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25,),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus)[0] == 0x9A
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    assert set(_sent_cmds(bus)) <= _ALLOWED_CMDS
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "startup_drain" in csv_text
    assert payload_hex(stale) in csv_text
    assert "startup residue" in csv_text
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["startup_drain_count"] == 1
    assert summary["startup_drain"][0]["payload_hex"] == payload_hex(stale)
    assert summary["completed_steps"] == 1


def test_unexpected_frame_after_drain_aborts_before_a8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.pending.append(_frame(build_stop()))
    bus.replies.extend(
        [
            _frame(_STATE1_REPLY),
            _frame(_A8_STATUS),
            _frame(MS12025_V3_0X92_BEFORE_CW),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus)[0] == 0x9A
    assert _sent_cmds(bus).count(0x92) == 1
    assert 0xA8 not in _sent_cmds(bus)
    assert _sent_cmds(bus).count(0x81) == 1
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "startup_drain" in csv_text
    assert csv_text.count(payload_hex(build_stop())) >= 1
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["startup_drain_count"] == 1
    assert summary["completed_steps"] == 0
    assert summary["aborted_steps"] == 2
    assert summary["abort_reason"]


def test_drain_window_collects_late_residue_without_transmit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    clock = _Clock()
    injected = {"done": False}

    def drain_sleep(dt: float) -> None:
        clock.sleep(dt)
        if clock.t >= 0.04 and not injected["done"]:
            bus.pending.append(_frame(build_stop()))
            injected["done"] = True

    _queue_step(bus)
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25,),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
        drain_window_s=0.08,
        drain_sleep_fn=drain_sleep,
        drain_monotonic_fn=clock.monotonic,
    )
    assert rc == 0
    assert clock.t >= 0.08
    assert _sent_cmds(bus)[0] == 0x9A
    assert _sent_cmds(bus).count(0xA8) == 1
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["startup_drain_count"] == 1
    assert summary["startup_drain"][0]["payload_hex"] == payload_hex(build_stop())


class _PostStopResidueBus(FakeBus):
    """Inject one leftover frame on the first non-blocking recv after post-stop 0x92."""

    def __init__(self, residue: can.Message) -> None:
        super().__init__()
        self.residue = residue
        self._after_stop = False
        self._inject_next_nonblocking = False

    def send(self, msg: can.Message, timeout: float | None = None) -> None:
        super().send(msg, timeout)
        data = bytes(msg.data)
        if data == build_stop():
            self._after_stop = True
        elif self._after_stop and data[0] == 0x92:
            self._after_stop = False
            self._inject_next_nonblocking = True

    def recv(self, timeout: float | None = None) -> can.Message | None:
        if (
            timeout is not None
            and timeout <= 0
            and self._inject_next_nonblocking
            and self.residue is not None
        ):
            self.pending.append(self.residue)
            self.residue = None
            self._inject_next_nonblocking = False
        return super().recv(timeout)


def test_stop_residue_during_step1_preflight_proceeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = FakeBus()
    bus.replies.extend(
        [
            _frame(build_stop()),
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_BEFORE_CW),
            _frame(_A8_STATUS),
            *[_frame(MS12025_V3_0X92_AFTER_CW)] * len(POST_COMMAND_SAMPLE_OFFSETS_S),
            _frame(_STATE1_REPLY),
            _frame(MS12025_V3_0X92_AFTER_CW),
        ]
    )
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25,),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "expected 0x81 cleanup residue during transaction" in csv_text
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["completed_steps"] == 1
    assert summary["stop_residue_expected_count"] >= 1


def test_preflight_stop_residue_drain_before_step1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("acrobat.cli.actuator_characterize.STOP_RESIDUE_DRAIN_S", 0.08)
    bus = FakeBus()
    clock = _Clock()
    injected = {"done": False}

    def drain_sleep(dt: float) -> None:
        clock.sleep(dt)
        if not injected["done"] and clock.t >= 0.04:
            bus.pending.append(_frame(build_stop()))
            injected["done"] = True

    _queue_step(bus)
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25,),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
        drain_sleep_fn=drain_sleep,
        drain_monotonic_fn=clock.monotonic,
    )
    assert rc == 0
    assert clock.t >= 0.08
    assert _sent_cmds(bus).count(0xA8) == 1
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["stop_residue_expected_count"] >= 1
    assert any(
        item.get("phase") == "preflight" for item in summary["stop_residue_drain"]
    )


def test_expected_stop_residue_matcher() -> None:
    stop = build_stop()
    assert is_expected_stop_residue(can_id=0x141, payload=stop, response_id=0x141)
    assert not is_expected_stop_residue(can_id=0x241, payload=stop, response_id=0x141)
    assert not is_expected_stop_residue(
        can_id=0x141, payload=stop[:7], response_id=0x141
    )
    assert not is_expected_stop_residue(
        can_id=0x141,
        payload=bytes([0x81, 0x01, 0, 0, 0, 0, 0, 0]),
        response_id=0x141,
    )


def test_exact_0x81_residue_after_step1_allows_step2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus = _PostStopResidueBus(_frame(build_stop()))
    _queue_step(bus)
    _queue_step(bus)
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 0
    assert _sent_cmds(bus).count(0xA8) == 2
    assert _sent_cmds(bus).count(0x81) == 2
    assert set(_sent_cmds(bus)) <= _ALLOWED_CMDS
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "stop_residue" in csv_text
    assert "expected 0x81 cleanup residue (post_stop)" in csv_text
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["completed_steps"] == 2
    assert summary["stop_residue_expected_count"] == 1
    assert summary["steps"][0]["completed"] is True
    assert summary["steps"][1]["completed"] is True
    assert summary["steps"][0]["stop_sent"] is True
    assert "settled_delta_deg" in summary["steps"][0]
    assert "command_error_deg" in summary["steps"][0]


@pytest.mark.parametrize(
    "residue",
    [
        pytest.param(_frame(build_stop(), arbitration_id=0x241), id="wrong-id"),
        pytest.param(_frame(build_stop()[:7]), id="wrong-dlc"),
        pytest.param(_frame(bytes([0x81, 0x01, 0, 0, 0, 0, 0, 0])), id="nonzero-0x81"),
        pytest.param(_frame(build_read_state1()), id="0x9A"),
        pytest.param(_frame(MS12025_V3_0X92_BEFORE_CW), id="0x92"),
        pytest.param(_frame(_A8_STATUS), id="0xA8"),
    ],
)
def test_unexpected_residue_after_stop_aborts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    residue: can.Message,
) -> None:
    bus = _PostStopResidueBus(residue)
    _queue_step(bus)
    _queue_step(bus)
    _install_bus(monkeypatch, bus)
    rc = run_actuator_characterize(
        _tmp_config(tmp_path),
        mode="positive-repeatability",
        sequence=(0.25, 0.25),
        dry_run=False,
        countdown_fn=_noop_countdown,
        confirm_fn=_confirm,
        sleep_fn=lambda _s: None,
    )
    assert rc == 1
    assert _sent_cmds(bus).count(0xA8) == 1
    assert _sent_cmds(bus).count(0x81) == 1
    csv_text = next(tmp_path.rglob("raw.csv")).read_text()
    assert "stop_residue" in csv_text
    assert "unexpected leftover (post_stop)" in csv_text
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert summary["completed_steps"] == 1
    assert summary["aborted_steps"] == 1
    assert summary["abort_reason"]
    assert summary["steps"][0]["completed"] is True
    assert summary["steps"][0]["settled_delta_deg"] is not None
    assert summary["steps"][0]["command_error_deg"] is not None
    assert summary["steps"][0]["post_stop_angle_deg"] is not None
    assert summary["stop_residue_expected_count"] == 0
    assert summary["stop_residue_drain_count"] == 1
