"""Opt-in motion telemetry-loss benchmark (no live CAN)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from acrobat.campaign.plans import TrialPlan, plan_travel_envelope
from acrobat.campaign.schema import (
    EVENT_HOST_ECHO,
    EVENT_INVALID_CANDIDATE,
    EVENT_RECOVERY_AFTER_LOSS,
    EVENT_SAMPLE_ATTEMPT,
    EVENT_SAMPLE_LOSS,
    EVENT_TELEMETRY_LOSS_ABORT,
    PHASE_ABORT_CLEANUP,
    TEST_MOTION_TELEMETRY_LOSS,
)
from acrobat.campaign.session import run_campaign
from acrobat.campaign.telemetry_loss import (
    CONSECUTIVE_LOSS_ABORT,
    PERFORMANCE_EXCLUSION_STATEMENT,
    TELEMETRY_LOSS_AMPLITUDE_DEG,
    TELEMETRY_LOSS_POST_STOP_S,
    TELEMETRY_LOSS_REPETITIONS,
    TELEMETRY_LOSS_SAMPLE_HZ,
    TELEMETRY_LOSS_SETTLE_S,
    TELEMETRY_LOSS_SPEED_DPS,
    TELEMETRY_LOSS_WARNING,
)
from acrobat.cli.motion_telemetry_loss import main as telemetry_main
from acrobat.config import load_config
from acrobat.exceptions import CommunicationError
from acrobat.motor import MultiTurnAttempt, RejectedCandidate, can_interface_diagnostics
from acrobat.protocol import (
    CMD_INCREMENTAL_ANGLE,
    CMD_READ_MULTI_TURN,
    CMD_STOP,
    REPLY_HOST_QUERY,
    REPLY_WRONG_ID,
    build_read_multi_turn,
    parse_multi_turn,
    parse_state1,
    payload_hex,
)
from acrobat.safety import OPERATOR_LIVE_CONFIRM
from fixtures.ms12025_v3_0x92 import MS12025_V3_0X92_AFTER_CW, MS12025_V3_0X92_BEFORE_CW

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "configs" / "example.yaml"
_STATE1_REPLY = bytes([0x9A, 0xC9, 0x00, 0xF0, 0x00, 0x00, 0x00, 0x00])
_QUERY_92 = bytes([0x92, 0, 0, 0, 0, 0, 0, 0])


class _Clock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.sleeps.append(float(dt))
        self.t += max(float(dt), 0.0)


def _plan(trial_id: int = 1) -> TrialPlan:
    return TrialPlan(
        trial_id=trial_id,
        cycle_id=None,
        requested_delta_deg=0.25,
        command_speed_dps=2.0,
        sample_hz=20.0,
        settle_s=0.0,
        post_stop_s=0.0,
        issue_stop_after=True,
    )


def _valid_attempt(*, candidates: tuple[RejectedCandidate, ...] = ()) -> MultiTurnAttempt:
    return MultiTurnAttempt(
        reading=parse_multi_turn(MS12025_V3_0X92_BEFORE_CW),
        timed_out=False,
        error_frame=False,
        latency_s=0.012,
        timeout_s=0.25,
        t_request_monotonic_s=0.0,
        candidates=candidates,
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
            self.tx.append(payload[0] if payload else -1)
            if payload and payload[0] == CMD_INCREMENTAL_ANGLE:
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


def _run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    motors: list[object],
    *,
    plans: list[TrialPlan] | None = None,
    telemetry_loss_mode: bool = True,
) -> tuple[int, dict, Path, object, _Clock]:
    monkeypatch.chdir(tmp_path)
    clock = _Clock()
    code = run_campaign(
        load_config(EXAMPLE),
        test_type=TEST_MOTION_TELEMETRY_LOSS,
        plans=plans or [_plan(1)],
        dry_run=False,
        extra_metadata={"max_travel_deg": 10.0},
        countdown_fn=lambda *_a, **_k: None,
        confirm_fn=lambda: OPERATOR_LIVE_CONFIRM,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        utc_fn=lambda: "2026-08-25T18:00:00.000000Z",
        telemetry_loss_mode=telemetry_loss_mode,
    )
    summary_path = next((tmp_path / "data").rglob("summary.json"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    return code, summary, summary_path.parent, motors[-1], clock


def _rows(run_dir: Path) -> list[dict[str, str]]:
    with (run_dir / "raw.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_dry_run_does_not_open_can(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("MotorCAN must not be constructed in dry-run")

    monkeypatch.setattr("acrobat.campaign.session.MotorCAN", boom)
    code = telemetry_main(["--config", str(EXAMPLE)])
    assert code == 0
    summary = json.loads(next((tmp_path / "data").rglob("summary.json")).read_text())
    assert summary["dry_run"] is True
    assert summary["telemetry_loss_mode"] is True
    assert PERFORMANCE_EXCLUSION_STATEMENT in summary["performance_exclusion"]
    assert TELEMETRY_LOSS_WARNING in next(
        (tmp_path / "data").rglob("metadata.json")
    ).read_text()


def test_live_requires_both_confirms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    code = telemetry_main(
        [
            "--config",
            str(EXAMPLE),
            "--confirm-live",
            "--max-travel-deg",
            "60",
            "--max-speed-dps",
            "2",
        ]
    )
    assert code == 2
    assert not list((tmp_path / "data").rglob("summary.json"))


def test_profile_is_fixed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        telemetry_main(["--config", str(EXAMPLE), "--amplitudes", "30"])
    with pytest.raises(SystemExit):
        telemetry_main(["--config", str(EXAMPLE), "--sample-hz", "50"])
    code = telemetry_main(["--config", str(EXAMPLE)])
    assert code == 0
    meta = json.loads(next((tmp_path / "data").rglob("metadata.json")).read_text())
    blob = json.dumps(meta)
    assert TELEMETRY_LOSS_AMPLITUDE_DEG == 10.0
    assert '"speed_dps": 2.0' in blob
    assert '"repetitions": 3' in blob
    assert '"sample_hz": 20.0' in blob
    assert '"settle_s": 2.0' in blob
    assert '"post_stop_s": 10.0' in blob
    plans = plan_travel_envelope(
        amplitudes=[TELEMETRY_LOSS_AMPLITUDE_DEG],
        speed_dps=TELEMETRY_LOSS_SPEED_DPS,
        repetitions=TELEMETRY_LOSS_REPETITIONS,
        settle_s=TELEMETRY_LOSS_SETTLE_S,
        post_stop_s=TELEMETRY_LOSS_POST_STOP_S,
        sample_hz=TELEMETRY_LOSS_SAMPLE_HZ,
        max_travel_deg=100.0,
        max_speed_dps=2.0,
        yaml_max_speed_dps=10.0,
        yaml_min_speed_dps=2.0,
        allow_large_travel=False,
        allow_moderate_speed=False,
    )
    assert [p.requested_delta_deg for p in plans] == [10.0, -10.0, -10.0, 10.0, 10.0, -10.0]
    assert all(p.sample_hz == 20.0 for p in plans)
    assert all(p.settle_s == 2.0 for p in plans)
    assert plans[-1].post_stop_s == 10.0


def test_travel_envelope_still_aborts_on_first_missing_0x92(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(
        monkeypatch, observe_fn=lambda _m: _valid_attempt(), fail_read_after_a8=True
    )
    code, summary, run_dir, motor, _clock = _run(
        tmp_path,
        monkeypatch,
        motors,
        telemetry_loss_mode=False,
    )
    rows = _rows(run_dir)
    assert code == 1
    assert [r for r in rows if r["event_type"] == EVENT_SAMPLE_LOSS] == []
    assert summary["stop_cleanup_attempted"] is True
    assert motor.stop_calls == 1
    assert motor.a8_count == 1


def test_one_loss_then_valid_recovers_and_marks_degraded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n == 2:
            return _loss_attempt()
        return _valid_attempt()

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, motor, clock = _run(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    losses = [r for r in rows if r["event_type"] == EVENT_SAMPLE_LOSS]
    recoveries = [r for r in rows if r["event_type"] == EVENT_RECOVERY_AFTER_LOSS]
    attempts = [r for r in rows if r["event_type"] == EVENT_SAMPLE_ATTEMPT]

    assert code == 0
    assert len(losses) == 1
    assert len(recoveries) == 1
    assert len(attempts) == motor.observe_n
    assert summary["trials"][0]["degraded_telemetry"] is True
    assert summary["trials"][0].get("active_error_deg") is None
    assert summary["derived"]["n_trials_excluded_degraded_telemetry"] == 1
    assert PERFORMANCE_EXCLUSION_STATEMENT in summary["performance_exclusion"]
    tel = summary["telemetry_reliability"]
    assert tel["missed_valid_replies"] == 1
    assert tel["recovery_after_loss_events"] == 1
    assert tel["n_trials_with_degraded_telemetry"] == 1
    assert clock.sleeps


def test_multiple_isolated_losses_have_no_total_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n > 1 and motor.observe_n % 2 == 0 and motor.observe_n <= 12:
            return _loss_attempt()
        return _valid_attempt()

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, _run_dir, motor, _clock = _run(tmp_path, monkeypatch, motors)
    tel = summary["telemetry_reliability"]
    assert code == 0
    assert tel["missed_valid_replies"] == 6
    assert tel["maximum_consecutive_loss_streak"] == 1
    assert summary["abort_reason"] is None
    assert motor.stop_calls == 1


def test_five_consecutive_losses_abort_with_one_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n == 1:
            return _valid_attempt()
        return _loss_attempt()

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, motor, _clock = _run(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    aborts = [r for r in rows if r["event_type"] == EVENT_TELEMETRY_LOSS_ABORT]
    cleanup = [r for r in rows if r["phase"] == PHASE_ABORT_CLEANUP]

    assert code == 1
    assert len(aborts) == 1
    assert CONSECUTIVE_LOSS_ABORT == 5
    assert summary["telemetry_reliability"]["missed_valid_replies"] == 5
    assert summary["telemetry_reliability"]["maximum_consecutive_loss_streak"] == 5
    assert motor.a8_count == 1
    assert motor.stop_calls == 1
    assert len(cleanup) == 1
    assert summary["stop_cleanup_attempted"] is True
    assert summary["stop_cleanup_succeeded"] is True
    assert set(motor.tx).issubset({CMD_READ_MULTI_TURN, CMD_INCREMENTAL_ANGLE, CMD_STOP})


def test_query_shaped_host_echo_is_not_a_motor_candidate_or_angle_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    query_candidate = RejectedCandidate(
        can_id=0x141,
        payload=_QUERY_92,
        reason=REPLY_HOST_QUERY,
    )
    wrong_id = RejectedCandidate(
        can_id=0x241,
        payload=MS12025_V3_0X92_AFTER_CW,
        reason=REPLY_WRONG_ID,
    )

    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n == 2:
            return _loss_attempt(candidates=(query_candidate, wrong_id))
        if motor.observe_n == 3:
            return _valid_attempt(candidates=(query_candidate,))
        return _valid_attempt()

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, _motor, _clock = _run(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    invalid = [r for r in rows if r["event_type"] == EVENT_INVALID_CANDIDATE]
    echoes = [r for r in rows if r["event_type"] == EVENT_HOST_ECHO]
    valid_angles = [
        float(r["angle_deg"])
        for r in rows
        if r.get("angle_deg") not in ("", None) and r["event_type"] == "sample_valid"
    ]

    assert code == 0
    assert len(echoes) >= 2
    assert any(r["rejection_reason"] == REPLY_HOST_QUERY for r in echoes)
    assert any("92 00 00 00 00 00 00 00" in r["response_hex"] for r in echoes)
    assert all(r["rejection_reason"] != REPLY_HOST_QUERY for r in invalid)
    assert any(r["rejection_reason"] == REPLY_WRONG_ID for r in invalid)
    assert payload_hex(build_read_multi_turn()) == "92 00 00 00 00 00 00 00"
    assert valid_angles
    assert 0.0 not in valid_angles
    tel = summary["telemetry_reliability"]
    assert tel["invalid_candidates"] == 1
    assert tel["host_echo_count"] >= 2
    assert tel["missed_valid_replies"] == 1


def test_host_echo_then_valid_reply_is_not_a_loss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    echo = RejectedCandidate(
        can_id=0x141,
        payload=_QUERY_92,
        reason=REPLY_HOST_QUERY,
    )

    def observe(_motor) -> MultiTurnAttempt:
        return _valid_attempt(candidates=(echo,))

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, motor, _clock = _run(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    tel = summary["telemetry_reliability"]
    assert code == 0
    assert tel["missed_valid_replies"] == 0
    assert tel["host_echo_count"] == motor.observe_n
    assert tel["invalid_candidates"] == 0
    assert any(r["event_type"] == EVENT_HOST_ECHO for r in rows)
    assert not any(r["event_type"] == EVENT_SAMPLE_LOSS for r in rows)


def test_only_verified_tx_and_no_immediate_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n == 2:
            return _loss_attempt()
        return _valid_attempt()

    motors = _install_fake(monkeypatch, observe_fn=observe)
    _code, _summary, _run_dir, motor, clock = _run(tmp_path, monkeypatch, motors)
    assert set(motor.tx) <= {CMD_READ_MULTI_TURN, CMD_INCREMENTAL_ANGLE, CMD_STOP}
    assert motor.tx.count(CMD_READ_MULTI_TURN) == motor.observe_n
    assert clock.sleeps
    interval = 1.0 / 20.0
    assert any(abs(s - interval) < 1e-9 for s in clock.sleeps)
