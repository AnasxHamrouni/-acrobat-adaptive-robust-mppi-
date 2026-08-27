"""Synthetic abort-cleanup for campaign sessions (no live CAN)."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from acrobat.campaign.plans import TrialPlan
from acrobat.campaign.schema import (
    EVENT_STOP,
    EVENT_TELEMETRY_LOSS_ABORT,
    PHASE_ABORT_CLEANUP,
    PHASE_POST_STOP,
    TEST_TRAVEL_ENVELOPE,
)
from acrobat.campaign.session import run_campaign
from acrobat.config import load_config
from acrobat.exceptions import CommunicationError
from acrobat.motor import MultiTurnAttempt, can_interface_diagnostics
from acrobat.protocol import (
    CMD_INCREMENTAL_ANGLE,
    build_stop,
    parse_multi_turn,
    parse_state1,
    payload_hex,
)
from acrobat.safety import OPERATOR_LIVE_CONFIRM
from fixtures.ms12025_v3_0x92 import MS12025_V3_0X92_BEFORE_CW

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "configs" / "example.yaml"

_STATE1_REPLY = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
_TIMEOUT_0X92 = "Timed out waiting for reply 0x92 from 0x141 on can0"


class _Clock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.t += max(float(dt), 0.0)


def _tiny_plans(n: int) -> list[TrialPlan]:
    return [
        TrialPlan(
            trial_id=i,
            cycle_id=None,
            requested_delta_deg=0.25,
            command_speed_dps=2.0,
            sample_hz=50.0,
            settle_s=0.0,
            post_stop_s=0.0,
            issue_stop_after=True,
        )
        for i in range(1, n + 1)
    ]


def _install_fake(
    monkeypatch: pytest.MonkeyPatch,
    *,
    fail_0x92_after_a8: int | None = None,
    fail_0x92_immediately: bool = False,
    fail_0x92_after_stop: bool = False,
    raise_after_a8: Exception | None = None,
    stop_error: Exception | None = None,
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
            if payload:
                self.tx.append(payload[0])
            if payload and payload[0] == CMD_INCREMENTAL_ANGLE:
                self.a8_count += 1
            return bytes(payload)

        def _angle_or_raise(self):
            if fail_0x92_immediately:
                raise CommunicationError(_TIMEOUT_0X92)
            if fail_0x92_after_stop and self.stop_calls >= 1:
                raise CommunicationError(_TIMEOUT_0X92)
            if fail_0x92_after_a8 is not None and self.a8_count >= fail_0x92_after_a8:
                raise CommunicationError(_TIMEOUT_0X92)
            if raise_after_a8 is not None and self.a8_count >= 1:
                raise raise_after_a8
            return parse_multi_turn(MS12025_V3_0X92_BEFORE_CW)

        def read_multi_turn(self):
            return self._angle_or_raise()

        def observe_multi_turn(self) -> MultiTurnAttempt:
            try:
                reading = self._angle_or_raise()
            except CommunicationError:
                return MultiTurnAttempt(
                    reading=None,
                    timed_out=True,
                    error_frame=False,
                    latency_s=None,
                    timeout_s=0.25,
                    t_request_monotonic_s=0.0,
                    candidates=(),
                )
            return MultiTurnAttempt(
                reading=reading,
                timed_out=False,
                error_frame=False,
                latency_s=0.01,
                timeout_s=0.25,
                t_request_monotonic_s=0.0,
                candidates=(),
            )

        def stop(self) -> None:
            self.tx.append(0x81)
            self.stop_calls += 1
            if stop_error is not None:
                raise stop_error

    monkeypatch.setattr("acrobat.campaign.session.MotorCAN", FakeMotor)
    return motors


def _run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    plans: list[TrialPlan],
    motors: list[object],
    *,
    telemetry_loss_mode: bool = False,
    sleep_fn=None,
) -> tuple[int, dict, Path, object]:
    monkeypatch.chdir(tmp_path)
    clock = _Clock()
    code = run_campaign(
        load_config(EXAMPLE),
        test_type=TEST_TRAVEL_ENVELOPE,
        plans=plans,
        dry_run=False,
        extra_metadata={"max_travel_deg": 10.0},
        countdown_fn=lambda *_a, **_k: None,
        confirm_fn=lambda: OPERATOR_LIVE_CONFIRM,
        sleep_fn=sleep_fn or clock.sleep,
        monotonic_fn=clock.monotonic,
        utc_fn=lambda: "2026-08-25T14:08:03.000000Z",
        telemetry_loss_mode=telemetry_loss_mode,
    )
    summary_path = next((tmp_path / "data").rglob("summary.json"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    run_dir = summary_path.parent
    assert motors, "FakeMotor was not constructed"
    return code, summary, run_dir, motors[-1]


def _csv_rows(run_dir: Path) -> list[dict[str, str]]:
    with (run_dir / "raw.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() in {"true", "1"}


def _parse_utc(value: str) -> datetime:
    parsed = datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%S.%fZ")
    return parsed.replace(tzinfo=timezone.utc)


def test_motion_timeout_issues_one_cleanup_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Timeout during motion after a completed trial still sends one cleanup 0x81."""

    motors = _install_fake(monkeypatch, fail_0x92_after_a8=2)
    code, summary, run_dir, motor = _run(tmp_path, monkeypatch, _tiny_plans(2), motors)
    rows = _csv_rows(run_dir)
    stops = [r for r in rows if r["event_type"] == EVENT_STOP]
    cleanup = [r for r in stops if r["phase"] == PHASE_ABORT_CLEANUP]
    normal = [r for r in stops if r["phase"] == PHASE_POST_STOP]

    assert code == 1
    assert len(normal) == 1
    assert int(normal[0]["trial_id"]) == 1
    assert len(cleanup) == 1
    row = cleanup[0]
    assert int(row["trial_id"]) == 2
    assert _as_bool(row["stop_issued"]) is True
    assert row["stop_attempt_status"] == "sent"
    assert row["command_hex"] == payload_hex(build_stop())
    assert float(row["timestamp_monotonic_s"]) > 0
    assert float(row["t_stop_monotonic_s"]) > 0
    assert _parse_utc(row["timestamp_utc"]).tzinfo is timezone.utc
    assert row["t_command_monotonic_s"] != ""

    assert motor.stop_calls == 2
    assert summary["raw_schema_version"] == 2
    assert summary["motion_started"] is True
    assert summary["active_trial_id"] == 2
    assert summary["stop_issued_count"] == 2
    assert summary["normal_trial_stop_issued_count"] == 1
    assert summary["stop_cleanup_attempted"] is True
    assert summary["stop_cleanup_succeeded"] is True
    assert summary["final_cleanup_stop_attempted"] is True
    assert summary["final_cleanup_stop_succeeded"] is True
    assert summary["final_cleanup_stop_failure"] is None
    assert summary["abort_phase"] == "motion"
    assert summary["abort_event"] == "sample"
    assert summary["motor_failure_inferred"] is False
    assert "not evidence of motor failure" in summary["timeout_interpretation"]
    assert summary["timeout_duration_s"] == pytest.approx(0.25)
    assert summary["last_valid_angle_deg"] is not None
    assert summary["last_valid_0x92_monotonic_s"] is not None
    assert summary["time_since_last_valid_0x92_s"] is not None
    assert summary["can_interface"]["channel"]
    assert "motor failure" in str(summary["can_interface"]["note"]).lower()
    assert summary["completed_trials"] == 1


def test_timeout_before_0xa8_does_not_issue_cleanup_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch, fail_0x92_immediately=True)
    code, summary, run_dir, motor = _run(tmp_path, monkeypatch, _tiny_plans(1), motors)
    rows = _csv_rows(run_dir)
    stops = [r for r in rows if r["event_type"] == EVENT_STOP]

    assert code == 1
    assert stops == []
    assert motor.stop_calls == 0
    assert motor.a8_count == 0
    assert summary["motion_started"] is False
    assert summary["stop_cleanup_attempted"] is False
    assert summary["final_cleanup_stop_attempted"] is False
    assert summary["stop_cleanup_succeeded"] is None
    assert summary["stop_issued_count"] == 0
    assert summary["normal_trial_stop_issued_count"] == 0
    assert summary["motor_failure_inferred"] is False


def test_successful_trials_have_no_extra_cleanup_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch)
    code, summary, run_dir, motor = _run(tmp_path, monkeypatch, _tiny_plans(2), motors)
    rows = _csv_rows(run_dir)
    stops = [r for r in rows if r["event_type"] == EVENT_STOP]
    cleanup = [r for r in stops if r["phase"] == PHASE_ABORT_CLEANUP]

    assert code == 0
    assert len(stops) == 2
    assert cleanup == []
    assert motor.stop_calls == 2
    assert summary["stop_cleanup_attempted"] is False
    assert summary["final_cleanup_stop_attempted"] is False
    assert summary["stop_issued_count"] == 2
    assert summary["normal_trial_stop_issued_count"] == 2
    assert summary["ok"] is True
    assert {int(r["trial_id"]) for r in stops} == {1, 2}


def test_failed_cleanup_stop_is_logged_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(
        monkeypatch,
        fail_0x92_after_a8=1,
        stop_error=OSError("socket error"),
    )
    code, summary, run_dir, motor = _run(tmp_path, monkeypatch, _tiny_plans(1), motors)
    rows = _csv_rows(run_dir)
    cleanup = [r for r in rows if r["phase"] == PHASE_ABORT_CLEANUP]

    assert code == 1
    assert len(cleanup) == 1
    assert cleanup[0]["stop_attempt_status"] == "failed"
    assert _as_bool(cleanup[0]["stop_issued"]) is True
    assert "OSError" in cleanup[0]["quality_flag"]
    assert motor.stop_calls == 1
    assert summary["stop_cleanup_attempted"] is True
    assert summary["final_cleanup_stop_attempted"] is True
    assert summary["stop_cleanup_succeeded"] is False
    assert summary["final_cleanup_stop_succeeded"] is False
    assert "OSError" in str(summary["stop_cleanup_failure"])
    assert "OSError" in str(summary["final_cleanup_stop_failure"])


def test_abort_during_post_stop_still_issues_final_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Normal trial 0x81 does not suppress the session-level abort cleanup stop."""

    plan = TrialPlan(
        trial_id=1,
        cycle_id=None,
        requested_delta_deg=0.25,
        command_speed_dps=2.0,
        sample_hz=20.0,
        settle_s=0.0,
        post_stop_s=1.0,
        issue_stop_after=True,
    )
    motors = _install_fake(monkeypatch, fail_0x92_after_stop=True)
    code, summary, run_dir, motor = _run(
        tmp_path,
        monkeypatch,
        [plan],
        motors,
        telemetry_loss_mode=True,
    )
    rows = _csv_rows(run_dir)
    cleanup = [r for r in rows if r["phase"] == PHASE_ABORT_CLEANUP]
    trial_stops = [
        r for r in rows if r["event_type"] == EVENT_STOP and r["phase"] == PHASE_POST_STOP
    ]
    aborts = [r for r in rows if r["event_type"] == EVENT_TELEMETRY_LOSS_ABORT]

    assert code == 1
    assert summary["abort_phase"] == PHASE_POST_STOP
    assert summary["abort_event"] == EVENT_TELEMETRY_LOSS_ABORT
    assert summary["motion_started"] is True
    assert len(trial_stops) == 1
    assert len(cleanup) == 1
    assert len(aborts) == 1
    assert motor.stop_calls == 2
    assert motor.a8_count == 1
    assert summary["normal_trial_stop_issued_count"] == 1
    assert summary["final_cleanup_stop_attempted"] is True
    assert summary["final_cleanup_stop_succeeded"] is True
    assert summary["stop_cleanup_attempted"] is True
    assert summary["stop_issued_count"] == 2
    assert set(motor.tx) <= {CMD_INCREMENTAL_ANGLE, 0x81}


def test_exception_after_0xa8_issues_one_final_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(
        monkeypatch, raise_after_a8=RuntimeError("unexpected bus error")
    )
    code, summary, run_dir, motor = _run(tmp_path, monkeypatch, _tiny_plans(1), motors)
    cleanup = [r for r in _csv_rows(run_dir) if r["phase"] == PHASE_ABORT_CLEANUP]

    assert code == 1
    assert "unexpected" in str(summary["abort_reason"])
    assert motor.a8_count == 1
    assert motor.stop_calls == 1
    assert len(cleanup) == 1
    assert summary["final_cleanup_stop_attempted"] is True
    assert summary["final_cleanup_stop_succeeded"] is True
    assert summary["normal_trial_stop_issued_count"] == 0
    assert summary["stop_cleanup_attempted"] is True


def test_keyboard_interrupt_after_0xa8_issues_one_final_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch)

    def sleep_after_a8(_dt: float) -> None:
        if motors and motors[-1].a8_count >= 1:
            raise KeyboardInterrupt()

    code, summary, run_dir, motor = _run(
        tmp_path,
        monkeypatch,
        _tiny_plans(1),
        motors,
        sleep_fn=sleep_after_a8,
    )
    cleanup = [r for r in _csv_rows(run_dir) if r["phase"] == PHASE_ABORT_CLEANUP]

    assert code == 1
    assert summary["abort_reason"] == "interrupted"
    assert motor.a8_count == 1
    assert motor.stop_calls == 1
    assert len(cleanup) == 1
    assert summary["final_cleanup_stop_attempted"] is True
    assert summary["stop_cleanup_attempted"] is True
    assert summary["final_cleanup_stop_succeeded"] is True


def test_can_interface_diagnostics_do_not_claim_motor_failure() -> None:
    out = can_interface_diagnostics(channel="can0", timeout_s=0.25, bus=None)
    assert out["channel"] == "can0"
    assert out["can_timeout_s"] == pytest.approx(0.25)
    assert "motor failure" in str(out["note"]).lower()
    assert "motor_failed" not in out
