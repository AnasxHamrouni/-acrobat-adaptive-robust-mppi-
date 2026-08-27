"""Extended pre-mount motor benchmark (fake motor only; no live CAN)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from acrobat.analyze.models import RunPaths, RunRecord
from acrobat.analyze.premount import extended_motor_benchmark_tables
from acrobat.campaign.extended import (
    DEFAULT_STEPS_DEG,
    DEFAULT_SWEEP_SPEEDS_DPS,
    DEFAULT_TRAVELS_DEG,
    both_directions,
    build_mode_plans,
    predicted_travel_deg,
)
from acrobat.campaign.plans import TrialPlan
from acrobat.campaign.schema import (
    EVENT_HOST_ECHO,
    EVENT_INVALID_CANDIDATE,
    EVENT_SAMPLE_LOSS,
    EVENT_TELEMETRY_LOSS_ABORT,
    PHASE_ABORT_CLEANUP,
    TEST_EXTENDED_TRAVEL_SPEED_SWEEP,
)
from acrobat.campaign.session import run_campaign
from acrobat.cli.extended_motor_benchmark import main as extended_main
from acrobat.config import load_config
from acrobat.exceptions import CommunicationError, SafetyError
from acrobat.motor import MultiTurnAttempt, RejectedCandidate, can_interface_diagnostics
from acrobat.protocol import (
    CMD_INCREMENTAL_ANGLE,
    CMD_READ_MULTI_TURN,
    CMD_STOP,
    REPLY_HOST_QUERY,
    build_read_multi_turn,
    parse_multi_turn,
    parse_state1,
    payload_hex,
)
from acrobat.safety import OPERATOR_LIVE_CONFIRM
from fixtures.ms12025_v3_0x92 import MS12025_V3_0X92_BEFORE_CW

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "configs" / "example.yaml"
EXTENDED = ROOT / "configs" / "extended_example.yaml"
_STATE1_REPLY = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
_QUERY_92 = bytes([0x92, 0, 0, 0, 0, 0, 0, 0])
_FORBIDDEN_TX = {0x88, 0xA0, 0xA1, 0xA2, 0xA4}


def _limits(**kwargs):
    base = dict(
        max_travel_deg=1e6,
        max_speed_dps=20.0,
        yaml_max_speed_dps=20.0,
        yaml_min_speed_dps=2.0,
        allow_large_travel=True,
        allow_moderate_speed=True,
        allow_high_speed=True,
    )
    base.update(kwargs)
    return base


def _tiny_plan() -> TrialPlan:
    return TrialPlan(
        trial_id=1,
        cycle_id=None,
        requested_delta_deg=0.25,
        command_speed_dps=2.0,
        sample_hz=20.0,
        settle_s=0.0,
        post_stop_s=0.0,
        issue_stop_after=True,
    )


class _Clock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.sleeps.append(float(dt))
        self.t += max(float(dt), 0.0)


def _valid_attempt() -> MultiTurnAttempt:
    return MultiTurnAttempt(
        reading=parse_multi_turn(MS12025_V3_0X92_BEFORE_CW),
        timed_out=False,
        error_frame=False,
        latency_s=0.012,
        timeout_s=0.25,
        t_request_monotonic_s=0.0,
        candidates=(),
    )


def _loss_attempt(*, candidates: tuple[RejectedCandidate, ...] = ()) -> MultiTurnAttempt:
    return MultiTurnAttempt(
        reading=None,
        timed_out=True,
        error_frame=False,
        latency_s=None,
        timeout_s=0.25,
        t_request_monotonic_s=0.0,
        candidates=candidates,
    )


def _install_fake(
    monkeypatch: pytest.MonkeyPatch,
    *,
    observe_fn,
    fail_read_after_a8: bool = False,
) -> list[object]:
    motors: list[object] = []

    class FakeMotor:
        def __init__(self, config, *, armed: bool = False, dry_run: bool = False) -> None:
            self.config = config
            self.armed = armed
            self.dry_run = dry_run
            self._stop_on_exit = True
            self.stop_calls = 0
            self.a8_count = 0
            self.observe_n = 0
            self.tx: list[int] = []
            self.response_id = config.motor.response_id
            motors.append(self)

        def connect(self) -> None:
            return None

        def disconnect(self) -> None:
            return None

        def drain_receive_queue(self, **_kwargs: object) -> list:
            return []

        def interface_diagnostics(self) -> dict[str, object]:
            return can_interface_diagnostics(
                channel=self.config.can.channel,
                timeout_s=self.config.can.timeout_s,
                bus=None,
            )

        def read_state1(self):
            return parse_state1(_STATE1_REPLY)

        def send_payload(self, payload: bytes, expect_reply: bool = True):
            opcode = payload[0] if payload else -1
            self.tx.append(opcode)
            if opcode in _FORBIDDEN_TX:
                raise AssertionError(f"forbidden TX opcode 0x{opcode:02X}")
            if opcode == CMD_INCREMENTAL_ANGLE:
                self.a8_count += 1
            return bytes(payload)

        def read_multi_turn(self):
            if fail_read_after_a8 and self.a8_count >= 1:
                raise CommunicationError(
                    "Timed out waiting for reply 0x92 from 0x141 on can0"
                )
            return parse_multi_turn(MS12025_V3_0X92_BEFORE_CW)

        def observe_multi_turn(self) -> MultiTurnAttempt:
            self.tx.append(CMD_READ_MULTI_TURN)
            self.observe_n += 1
            return observe_fn(self)

        def stop(self) -> None:
            self.tx.append(CMD_STOP)
            self.stop_calls += 1

    monkeypatch.setattr("acrobat.campaign.session.MotorCAN", FakeMotor)
    return motors


def _run_live(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    motors: list[object],
    *,
    plans: list[TrialPlan] | None = None,
) -> tuple[int, dict, Path, object]:
    monkeypatch.chdir(tmp_path)
    clock = _Clock()
    code = run_campaign(
        load_config(EXTENDED),
        test_type=TEST_EXTENDED_TRAVEL_SPEED_SWEEP,
        plans=plans or [_tiny_plan()],
        dry_run=False,
        extra_metadata={
            "max_travel_deg": 10.0,
            "max_speed_dps": 20.0,
            "mode": "travel_speed_sweep",
            "write_report_md": True,
            "run_label": "unit",
        },
        countdown_fn=lambda *_a, **_k: None,
        confirm_fn=lambda: OPERATOR_LIVE_CONFIRM,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        utc_fn=lambda: "2026-08-26T16:00:00.000000Z",
        telemetry_loss_mode=True,
    )
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    return code, summary, run_dir, motors[-1]


def _rows(run_dir: Path) -> list[dict[str, str]]:
    with (run_dir / "raw.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_travel_speed_sweep_plan_both_directions() -> None:
    plans = build_mode_plans("travel_speed_sweep", **_limits())
    speeds = {p.command_speed_dps for p in plans}
    amps = {abs(p.requested_delta_deg) for p in plans}
    assert speeds == set(DEFAULT_SWEEP_SPEEDS_DPS)
    assert amps == set(DEFAULT_TRAVELS_DEG)
    assert both_directions(plans)
    assert predicted_travel_deg(plans) == pytest.approx(1440.0)
    assert all(p.sample_hz == 20.0 for p in plans)


def test_large_step_and_reversal_and_stop_and_endurance_plans() -> None:
    step = build_mode_plans("large_step_response", **_limits())
    assert {abs(p.requested_delta_deg) for p in step} == set(DEFAULT_STEPS_DEG)
    assert both_directions(step)
    rev = build_mode_plans("reversal_cycles", cycles=2, **_limits())
    assert both_directions(rev)
    assert all(p.cycle_id is not None for p in rev)
    stop = build_mode_plans("stop_response", **_limits())
    assert both_directions(stop)
    assert all(p.stop_fraction == 0.5 for p in stop)
    endu = build_mode_plans("moderate_endurance", **_limits())
    assert both_directions(endu)
    assert predicted_travel_deg(endu) == pytest.approx(1200.0)


def test_high_speed_and_yaml_limits_in_plan() -> None:
    with pytest.raises(SafetyError, match="allow-high-speed"):
        build_mode_plans("travel_speed_sweep", **_limits(allow_high_speed=False))
    with pytest.raises(SafetyError, match="ceiling"):
        build_mode_plans("travel_speed_sweep", **_limits(yaml_max_speed_dps=10.0))
    with pytest.raises(SafetyError, match="allow-large-travel"):
        build_mode_plans("travel_speed_sweep", **_limits(allow_large_travel=False))
    with pytest.raises(SafetyError, match="finite positive"):
        build_mode_plans(
            "travel_speed_sweep",
            travels_deg=[float("nan")],
            **_limits(),
        )


def test_very_high_speed_plan_requires_flag_and_caps_at_50() -> None:
    with pytest.raises(SafetyError, match="allow-very-high-speed"):
        build_mode_plans(
            "travel_speed_sweep",
            travels_deg=[30.0],
            speeds_dps=[50.0],
            **_limits(max_speed_dps=50.0, yaml_max_speed_dps=50.0),
        )
    plans = build_mode_plans(
        "travel_speed_sweep",
        travels_deg=[30.0],
        speeds_dps=[50.0],
        **_limits(
            max_speed_dps=50.0,
            yaml_max_speed_dps=50.0,
            allow_very_high_speed=True,
        ),
    )
    assert {p.command_speed_dps for p in plans} == {50.0}
    with pytest.raises(SafetyError, match="allow-extreme-speed"):
        build_mode_plans(
            "travel_speed_sweep",
            travels_deg=[30.0],
            speeds_dps=[50.1],
            **_limits(
                max_speed_dps=80.0,
                yaml_max_speed_dps=80.0,
                allow_very_high_speed=True,
            ),
        )


def test_extreme_speed_and_multi_revolution_reversal() -> None:
    with pytest.raises(SafetyError, match="allow-extreme-speed"):
        build_mode_plans(
            "multi_revolution_reversal",
            speeds_dps=[120.0],
            revolutions=1,
            **_limits(max_speed_dps=120.0, yaml_max_speed_dps=120.0, allow_very_high_speed=True),
        )
    plans = build_mode_plans(
        "multi_revolution_reversal",
        speeds_dps=[120.0],
        revolutions=1,
        **_limits(
            max_speed_dps=120.0,
            yaml_max_speed_dps=120.0,
            allow_very_high_speed=True,
            allow_extreme_speed=True,
        ),
    )
    assert len(plans) == 8
    assert {p.command_speed_dps for p in plans} == {120.0}
    assert predicted_travel_deg(plans) == pytest.approx(720.0)
    assert both_directions(plans)
    assert plans[3].issue_stop_after is True
    assert plans[3].post_stop_s == pytest.approx(10.0)
    assert plans[2].issue_stop_after is False
    with pytest.raises(SafetyError, match="ceiling"):
        build_mode_plans(
            "multi_revolution_reversal",
            speeds_dps=[120.1],
            revolutions=1,
            **_limits(
                max_speed_dps=200.0,
                yaml_max_speed_dps=200.0,
                allow_very_high_speed=True,
                allow_extreme_speed=True,
            ),
        )


def test_cli_very_high_speed_dry_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "acrobat.campaign.session.MotorCAN",
        lambda *_a, **_k: (_ for _ in ()).throw(
            AssertionError("MotorCAN must not be constructed in dry-run")
        ),
    )
    denied = extended_main(
        [
            "--config",
            str(EXTENDED),
            "--mode",
            "travel_speed_sweep",
            "--travels-deg",
            "30",
            "--speeds-dps",
            "50",
            "--allow-large-travel",
            "--allow-moderate-speed",
            "--allow-high-speed",
        ]
    )
    assert denied == 2
    allowed = extended_main(
        [
            "--config",
            str(EXTENDED),
            "--mode",
            "travel_speed_sweep",
            "--travels-deg",
            "30",
            "--speeds-dps",
            "50",
            "--allow-large-travel",
            "--allow-moderate-speed",
            "--allow-high-speed",
            "--allow-very-high-speed",
        ]
    )
    assert allowed == 0
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    extra = json.loads((run_dir / "metadata.json").read_text())["extra"]
    assert extra["allow_very_high_speed"] is True
    assert extra["max_speed_dps"] == 50.0


def test_dry_run_writes_artifacts_and_does_not_construct_motor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("MotorCAN must not be constructed in dry-run")

    monkeypatch.setattr("acrobat.campaign.session.MotorCAN", boom)
    code = extended_main(
        [
            "--config",
            str(EXTENDED),
            "--mode",
            "travel_speed_sweep",
            "--allow-large-travel",
            "--allow-moderate-speed",
            "--allow-high-speed",
            "--run-label",
            "dry",
        ]
    )
    assert code == 0
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["dry_run"] is True
    assert summary["telemetry_loss_mode"] is True
    assert (run_dir / "raw.csv").is_file()
    assert (run_dir / "plan.json").is_file()
    assert (run_dir / "config_snapshot.yaml").is_file()
    report = (run_dir / "report.md").read_text(encoding="utf-8")
    assert "INTERNAL MOTOR ANGLE ONLY" in report
    assert "0x81 is a stop command" in report
    assert "braking" in report.lower()
    plan = json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))
    assert plan["allowed_tx"] == ["0x92", "0xA8", "0x81"]
    extra = json.loads((run_dir / "metadata.json").read_text())["extra"]
    assert extra["run_label"] == "dry"
    assert extra["allowed_tx"] == ["0x92", "0xA8", "0x81"]
    assert "can0" not in (run_dir / "config_snapshot.yaml").read_text()


def test_example_yaml_still_blocks_20_dps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    code = extended_main(
        [
            "--config",
            str(EXAMPLE),
            "--mode",
            "travel_speed_sweep",
            "--allow-large-travel",
            "--allow-moderate-speed",
            "--allow-high-speed",
        ]
    )
    assert code == 2
    assert not list((tmp_path / "data").rglob("summary.json"))


def test_live_requires_dedicated_confirm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("MotorCAN must not be constructed")

    monkeypatch.setattr("acrobat.campaign.session.MotorCAN", boom)
    code = extended_main(
        [
            "--config",
            str(EXTENDED),
            "--mode",
            "moderate_endurance",
            "--allow-endurance",
            "--allow-moderate-speed",
            "--confirm-live",
            "--max-travel-deg",
            "1500",
            "--max-speed-dps",
            "10",
        ]
    )
    assert code == 2
    assert not list((tmp_path / "data").rglob("summary.json"))


def test_endurance_over_20_needs_extra_confirm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    code = extended_main(
        [
            "--config",
            str(EXTENDED),
            "--mode",
            "moderate_endurance",
            "--allow-endurance",
            "--allow-moderate-speed",
            "--cycles",
            "21",
        ]
    )
    assert code == 2


def test_stop_response_requires_mid_motion_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    code = extended_main(
        [
            "--config",
            str(EXTENDED),
            "--mode",
            "stop_response",
            "--allow-large-travel",
            "--allow-moderate-speed",
            "--allow-high-speed",
        ]
    )
    assert code == 2


def test_config_is_required() -> None:
    code = extended_main(
        [
            "--mode",
            "moderate_endurance",
            "--allow-endurance",
            "--allow-moderate-speed",
        ]
    )
    assert code == 2


def test_live_artifacts_allow_list_and_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n == 1:
            return _valid_attempt()
        return _loss_attempt()

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, motor = _run_live(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    assert code == 1
    assert summary["telemetry_reliability"]["maximum_consecutive_loss_streak"] == 5
    assert summary["motor_failure_inferred"] is False
    assert motor.a8_count == 1
    assert motor.stop_calls == 1
    assert set(motor.tx) <= {CMD_READ_MULTI_TURN, CMD_INCREMENTAL_ANGLE, CMD_STOP}
    assert not set(motor.tx) & _FORBIDDEN_TX
    assert any(r["phase"] == PHASE_ABORT_CLEANUP for r in rows)
    assert any(r["event_type"] == EVENT_TELEMETRY_LOSS_ABORT for r in rows)
    assert (run_dir / "report.md").is_file()
    assert (run_dir / "plan.json").is_file()
    assert summary["can_interface_startup"] is not None
    assert summary["can_interface"] is not None
    assert summary["can_interface_abort"] is not None
    assert "INTERNAL MOTOR ANGLE ONLY" in (run_dir / "report.md").read_text()


def test_invalid_query_shaped_frame_logged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    query = RejectedCandidate(
        can_id=0x141, payload=_QUERY_92, reason=REPLY_HOST_QUERY
    )

    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n == 2:
            return _loss_attempt(candidates=(query,))
        return _valid_attempt()

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, motor = _run_live(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    echoes = [r for r in rows if r["event_type"] == EVENT_HOST_ECHO]
    invalid = [r for r in rows if r["event_type"] == EVENT_INVALID_CANDIDATE]
    assert code == 0
    assert echoes
    assert any(r["rejection_reason"] == REPLY_HOST_QUERY for r in echoes)
    assert all(r["rejection_reason"] != REPLY_HOST_QUERY for r in invalid)
    assert payload_hex(build_read_multi_turn()) == "92 00 00 00 00 00 00 00"
    assert summary["telemetry_reliability"]["host_echo_count"] >= 1
    assert summary["telemetry_reliability"]["invalid_candidates"] == 0
    assert summary["telemetry_reliability"]["missed_valid_replies"] == 1
    assert any(r["event_type"] == EVENT_SAMPLE_LOSS for r in rows)
    assert set(motor.tx) <= {CMD_READ_MULTI_TURN, CMD_INCREMENTAL_ANGLE, CMD_STOP}


def test_both_directions_live_tiny_pair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch, observe_fn=lambda _m: _valid_attempt())
    plus = _tiny_plan()
    minus = TrialPlan(
        trial_id=2,
        cycle_id=None,
        requested_delta_deg=-0.25,
        command_speed_dps=2.0,
        sample_hz=20.0,
        settle_s=0.0,
        post_stop_s=0.0,
        issue_stop_after=True,
    )
    code, summary, _run_dir, motor = _run_live(
        tmp_path, monkeypatch, motors, plans=[plus, minus]
    )
    assert code == 0
    assert [t["requested_delta_deg"] for t in summary["trials"]] == [0.25, -0.25]
    assert motor.a8_count == 2
    hexes = summary["command_hex"]
    assert all(h.startswith("A8 ") for h in hexes)


def test_unavailable_analysis_metrics_are_not_fabricated() -> None:
    tables = extended_motor_benchmark_tables([], [])
    names = {m["name"] for m in tables["metrics"]}
    assert "internal_angle_increment_deg" in names
    assert "finite_difference_speed_magnitude_dps" in names
    assert "post_stop_drift_deg" in names
    for metric in tables["metrics"]:
        assert metric["available"] is False
        assert metric["do_not_fabricate"] is True
        assert metric["mean"] is None
    unavailable = {row["name"]: row for row in tables["unavailable"]}
    assert unavailable["torque_nm"]["available"] is False
    assert unavailable["braking_performance"]["available"] is False
    assert unavailable["output_shaft_angle_deg"]["available"] is False

    paths = RunPaths(
        path=Path("unused"),
        date="2026-08-26",
        name="extended_travel_speed_sweep_000000",
        experiment=TEST_EXTENDED_TRAVEL_SPEED_SWEEP,
        summary_path=None,
        metadata_path=None,
        csv_path=None,
        config_path=None,
    )
    run = RunRecord(
        paths=paths,
        summary={"dry_run": True, "telemetry_reliability": {}},
    )
    bundle = extended_motor_benchmark_tables([run], [])
    assert bundle["n_runs"] == 1
    assert bundle["n_trials"] == 0
    assert bundle["telemetry_reliability"]
    assert all(row["available"] is False for row in bundle["unavailable"])
