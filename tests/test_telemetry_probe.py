"""Telemetry-only 0x92 probe (fake bus only; no live CAN)."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import pytest

from acrobat.campaign.schema import (
    CAMPAIGN_TEST_TYPES,
    EVENT_HOST_ECHO,
    EVENT_INVALID_CANDIDATE,
    EVENT_RECOVERY_AFTER_LOSS,
    EVENT_SAMPLE_ATTEMPT,
    EVENT_SAMPLE_LOSS,
    EVENT_TELEMETRY_LOSS_ABORT,
    RAW_CSV_FIELDS,
    RAW_SCHEMA_VERSION,
    TEST_TELEMETRY_PROBE,
)
from acrobat.campaign.telemetry_loss import CONSECUTIVE_LOSS_ABORT
from acrobat.campaign.telemetry_probe import (
    DEFAULT_SAMPLE_HZ,
    PROBE_WARNING,
    run_telemetry_probe,
    validate_probe_timing,
)
from acrobat.cli.telemetry_probe import main as probe_main
from acrobat.config import load_config
from acrobat.exceptions import SafetyError
from acrobat.motor import MultiTurnAttempt, RejectedCandidate, can_interface_diagnostics
from acrobat.protocol import (
    CMD_ENABLE,
    CMD_INCREMENTAL_ANGLE,
    CMD_READ_MULTI_TURN,
    CMD_READ_STATE1,
    CMD_STOP,
    REPLY_HOST_QUERY,
    REPLY_WRONG_ID,
    build_read_multi_turn,
    parse_multi_turn,
    payload_hex,
)
from fixtures.ms12025_v3_0x92 import MS12025_V3_0X92_AFTER_CW, MS12025_V3_0X92_BEFORE_CW

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "configs" / "example.yaml"
_QUERY_92 = bytes([0x92, 0, 0, 0, 0, 0, 0, 0])
_FORBIDDEN_TX = {CMD_STOP, CMD_ENABLE, CMD_INCREMENTAL_ANGLE, CMD_READ_STATE1, 0xA0, 0xA1, 0xA2, 0xA4}


class _Clock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.sleeps.append(float(dt))
        self.t += max(float(dt), 0.0)


def _valid_attempt(
    *,
    payload: bytes = MS12025_V3_0X92_BEFORE_CW,
    latency_s: float = 0.012,
    candidates: tuple[RejectedCandidate, ...] = (),
) -> MultiTurnAttempt:
    return MultiTurnAttempt(
        reading=parse_multi_turn(payload),
        timed_out=False,
        error_frame=False,
        latency_s=latency_s,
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


def _install_fake(monkeypatch: pytest.MonkeyPatch, *, observe_fn) -> list[object]:
    motors: list[object] = []

    class FakeMotor:
        def __init__(self, config, *, armed: bool = False, dry_run: bool = False) -> None:
            self.config = config
            self.armed = armed
            self.dry_run = dry_run
            self._stop_on_exit = True
            self.stop_calls = 0
            self.observe_n = 0
            self.tx: list[int] = []
            self.response_id = config.motor.response_id
            motors.append(self)

        def connect(self) -> None:
            return None

        def disconnect(self) -> None:
            return None

        def interface_diagnostics(self) -> dict[str, object]:
            return can_interface_diagnostics(
                channel=self.config.can.channel,
                timeout_s=self.config.can.timeout_s,
                bus=None,
            )

        def observe_multi_turn(self) -> MultiTurnAttempt:
            self.tx.append(CMD_READ_MULTI_TURN)
            self.observe_n += 1
            return observe_fn(self)

        def stop(self) -> None:
            self.tx.append(CMD_STOP)
            self.stop_calls += 1

        def send_payload(self, payload: bytes, expect_reply: bool = True):
            self.tx.append(payload[0] if payload else -1)
            return bytes(payload)

    monkeypatch.setattr("acrobat.campaign.telemetry_probe.MotorCAN", FakeMotor)
    return motors


def _run_live(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    motors: list[object],
    *,
    duration_s: float = 5.0,
    sample_hz: float = 10.0,
) -> tuple[int, dict, Path, object, _Clock]:
    monkeypatch.chdir(tmp_path)
    clock = _Clock()
    code = run_telemetry_probe(
        load_config(EXAMPLE),
        duration_s=duration_s,
        sample_hz=sample_hz,
        dry_run=False,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        utc_fn=lambda: "2026-08-27T09:00:00.000000Z",
    )
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    return code, summary, run_dir, motors[-1], clock


def _rows(run_dir: Path) -> list[dict[str, str]]:
    with (run_dir / "raw.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_not_a_campaign_test_type() -> None:
    assert TEST_TELEMETRY_PROBE == "telemetry_probe"
    assert TEST_TELEMETRY_PROBE not in CAMPAIGN_TEST_TYPES


def test_validate_probe_timing_bounds() -> None:
    assert validate_probe_timing(duration_s=5.0, sample_hz=10.0) == (5.0, 10.0)
    assert validate_probe_timing(duration_s=120.0, sample_hz=5.0) == (120.0, 5.0)
    assert validate_probe_timing(duration_s=30.0, sample_hz=20.0) == (30.0, 20.0)
    with pytest.raises(SafetyError, match="duration-s"):
        validate_probe_timing(duration_s=4.99, sample_hz=10.0)
    with pytest.raises(SafetyError, match="duration-s"):
        validate_probe_timing(duration_s=120.01, sample_hz=10.0)
    with pytest.raises(SafetyError, match="sample-hz"):
        validate_probe_timing(duration_s=5.0, sample_hz=4.9)
    with pytest.raises(SafetyError, match="sample-hz"):
        validate_probe_timing(duration_s=5.0, sample_hz=20.1)
    with pytest.raises(SafetyError, match="duration-s"):
        validate_probe_timing(duration_s=math.inf, sample_hz=10.0)
    with pytest.raises(SafetyError, match="sample-hz"):
        validate_probe_timing(duration_s=5.0, sample_hz=math.nan)


def test_cli_rejects_duration_and_rate_without_run_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("MotorCAN must not be constructed when timing is rejected")

    monkeypatch.setattr("acrobat.campaign.telemetry_probe.MotorCAN", boom)
    assert probe_main(["--config", str(EXAMPLE), "--duration-s", "4"]) == 2
    assert probe_main(["--config", str(EXAMPLE), "--duration-s", "121"]) == 2
    assert probe_main(["--config", str(EXAMPLE), "--duration-s", "5", "--sample-hz", "4"]) == 2
    assert probe_main(["--config", str(EXAMPLE), "--duration-s", "5", "--sample-hz", "21"]) == 2
    assert probe_main(["--duration-s", "5"]) == 2
    assert probe_main(["--config", str(EXAMPLE)]) == 2
    assert not (tmp_path / "data").exists()


def test_dry_run_does_not_construct_motorcan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("MotorCAN must not be constructed in dry-run")

    monkeypatch.setattr("acrobat.campaign.telemetry_probe.MotorCAN", boom)
    code = probe_main(["--config", str(EXAMPLE), "--duration-s", "5"])
    captured = capsys.readouterr()
    assert code == 0
    assert "0x92 queries only" in captured.out or PROBE_WARNING in captured.out
    assert "allowed TX opcodes: 0x92" in captured.out
    assert "does not command motion" in captured.out
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["dry_run"] is True
    assert summary["ok"] is True
    assert summary["allowed_tx"] == ["0x92"]
    assert summary["sample_hz"] == DEFAULT_SAMPLE_HZ
    assert summary["raw_schema_version"] == RAW_SCHEMA_VERSION
    assert summary["schema_version"] == RAW_SCHEMA_VERSION
    assert summary["config_hash_sha256"]
    assert "git_commit" in summary
    assert summary["started_at_utc"]
    assert summary["finished_at_utc"]
    assert summary["state_voltage_v"]["available"] is False
    assert "0x9A" in summary["state_voltage_v"]["reason"]
    assert summary["stop_issued_count"] == 0
    assert summary["final_cleanup_stop_attempted"] is False
    tel = summary["telemetry_reliability"]
    assert tel["total_sample_attempts"] == 0
    assert tel["missed_valid_replies"] == 0
    rows = _rows(run_dir)
    assert rows == []
    with (run_dir / "raw.csv").open(encoding="utf-8") as handle:
        header = next(csv.reader(handle))
    assert header == list(RAW_CSV_FIELDS)
    assert (run_dir / "metadata.json").is_file()
    assert run_dir.name.startswith("telemetry_probe_")


def test_confirm_live_with_dry_run_flag_stays_dry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("MotorCAN must not be constructed when --dry-run is set")

    monkeypatch.setattr("acrobat.campaign.telemetry_probe.MotorCAN", boom)
    code = probe_main(
        ["--config", str(EXAMPLE), "--duration-s", "5", "--confirm-live", "--dry-run"]
    )
    assert code == 0
    summary = json.loads(next((tmp_path / "data").rglob("summary.json")).read_text())
    assert summary["dry_run"] is True


def test_only_0x92_transmitted_and_never_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch, observe_fn=lambda _m: _valid_attempt())
    code, summary, run_dir, motor, _clock = _run_live(tmp_path, monkeypatch, motors)
    assert code == 0
    assert motor.armed is False
    assert motor._stop_on_exit is False
    assert motor.stop_calls == 0
    assert set(motor.tx) == {CMD_READ_MULTI_TURN}
    assert not (set(motor.tx) & _FORBIDDEN_TX)
    assert motor.tx.count(CMD_READ_MULTI_TURN) == motor.observe_n
    assert motor.observe_n == summary["telemetry_reliability"]["total_sample_attempts"]
    assert summary["dry_run"] is False
    assert summary["allowed_tx"] == ["0x92"]
    assert summary["stop_issued_count"] == 0
    assert summary["final_cleanup_stop_attempted"] is False
    assert summary["can_interface_startup"] is not None
    assert summary["can_interface"] is not None
    assert summary["can_interface_abort"] is None
    angle = summary["internal_motor_angle_deg"]
    assert angle["available"] is True
    assert "internal motor angle from 0x92" in angle["label"]
    assert angle["min"] == pytest.approx(-10.19)
    assert angle["max"] == pytest.approx(-10.19)
    lat = summary["telemetry_reliability"]["valid_reply_latency_s"]
    assert lat["n"] == motor.observe_n
    assert lat["min"] == pytest.approx(0.012)
    assert lat["mean"] == pytest.approx(0.012)
    assert lat["median"] == pytest.approx(0.012)
    assert lat["p95"] == pytest.approx(0.012)
    assert lat["max"] == pytest.approx(0.012)
    rows = _rows(run_dir)
    assert any(r["event_type"] == EVENT_SAMPLE_ATTEMPT for r in rows)
    assert all(r["stop_issued"] in ("False", "false", "") or r["stop_issued"] == "False" for r in rows)


def test_timeout_and_isolated_loss_accounting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n == 2:
            return _loss_attempt()
        return _valid_attempt(latency_s=0.010 + 0.001 * motor.observe_n)

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, motor, _clock = _run_live(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    tel = summary["telemetry_reliability"]
    assert code == 0
    assert tel["missed_valid_replies"] == 1
    assert tel["recovery_after_loss_events"] == 1
    assert tel["maximum_consecutive_loss_streak"] == 1
    assert tel["current_consecutive_loss_streak"] == 0
    assert tel["loss_burst_histogram"] == {"1": 1}
    assert tel["loss_rate"] == pytest.approx(1 / tel["total_sample_attempts"])
    assert any(r["event_type"] == EVENT_SAMPLE_LOSS for r in rows)
    assert any(r["event_type"] == EVENT_RECOVERY_AFTER_LOSS for r in rows)
    assert motor.stop_calls == 0
    assert summary["abort_reason"] is None
    lat = tel["valid_reply_latency_s"]
    assert lat["min"] is not None and lat["p95"] is not None and lat["max"] is not None
    assert lat["min"] <= lat["mean"] <= lat["max"]
    assert lat["min"] <= lat["median"] <= lat["max"]
    assert lat["min"] <= lat["p95"] <= lat["max"]


def test_five_consecutive_losses_abort_without_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def observe(motor) -> MultiTurnAttempt:
        if motor.observe_n == 1:
            return _valid_attempt()
        return _loss_attempt()

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, motor, _clock = _run_live(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    aborts = [r for r in rows if r["event_type"] == EVENT_TELEMETRY_LOSS_ABORT]
    tel = summary["telemetry_reliability"]
    assert code == 1
    assert CONSECUTIVE_LOSS_ABORT == 5
    assert tel["missed_valid_replies"] == 5
    assert tel["maximum_consecutive_loss_streak"] == 5
    assert tel["current_consecutive_loss_streak"] == 5
    assert len(aborts) == 1
    assert motor.stop_calls == 0
    assert CMD_STOP not in motor.tx
    assert set(motor.tx) == {CMD_READ_MULTI_TURN}
    assert summary["final_cleanup_stop_attempted"] is False
    assert summary["motor_failure_inferred"] is False
    assert summary["can_interface_abort"] is not None
    assert "missed valid 0x92" in (summary["abort_reason"] or "")


def test_query_shaped_frame_is_invalid_candidate_not_angle_zero(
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
            return _valid_attempt(
                payload=MS12025_V3_0X92_AFTER_CW,
                candidates=(query_candidate,),
            )
        return _valid_attempt(payload=MS12025_V3_0X92_AFTER_CW)

    motors = _install_fake(monkeypatch, observe_fn=observe)
    code, summary, run_dir, _motor, _clock = _run_live(tmp_path, monkeypatch, motors)
    rows = _rows(run_dir)
    invalid = [r for r in rows if r["event_type"] == EVENT_INVALID_CANDIDATE]
    echoes = [r for r in rows if r["event_type"] == EVENT_HOST_ECHO]
    valid_angles = [
        float(r["angle_deg"])
        for r in rows
        if r.get("angle_deg") not in ("", None) and r["event_type"] == "sample_valid"
    ]
    by_reason = summary["telemetry_reliability"]["invalid_candidates_by_reason"]
    assert code == 0
    assert len(echoes) >= 2
    assert REPLY_HOST_QUERY not in by_reason
    assert by_reason[REPLY_WRONG_ID] == 1
    assert any(r["rejection_reason"] == REPLY_HOST_QUERY for r in echoes)
    assert all(r["rejection_reason"] != REPLY_HOST_QUERY for r in invalid)
    assert any("92 00 00 00 00 00 00 00" in r["response_hex"] for r in echoes)
    assert payload_hex(build_read_multi_turn()) == "92 00 00 00 00 00 00 00"
    assert valid_angles
    assert 0.0 not in valid_angles
    assert summary["telemetry_reliability"]["host_echo_count"] >= 2
    assert summary["telemetry_reliability"]["invalid_candidates"] == 1
    angle = summary["internal_motor_angle_deg"]
    assert angle["min"] == pytest.approx(11.44)
    assert angle["max"] == pytest.approx(11.44)


def test_csv_and_json_output_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch, observe_fn=lambda _m: _valid_attempt())
    code, summary, run_dir, _motor, _clock = _run_live(tmp_path, monkeypatch, motors)
    assert code == 0
    rows = _rows(run_dir)
    assert rows
    assert list(rows[0].keys()) == list(RAW_CSV_FIELDS)
    assert all(r["test_type"] == TEST_TELEMETRY_PROBE for r in rows)
    assert all(r["timestamp_monotonic_s"] not in ("", None) for r in rows)
    assert all(r["timestamp_utc"] not in ("", None) for r in rows)
    assert summary["test_type"] == TEST_TELEMETRY_PROBE
    assert summary["raw_schema_version"] == RAW_SCHEMA_VERSION
    assert isinstance(summary["config_hash_sha256"], str)
    assert len(summary["config_hash_sha256"]) == 64
    assert "git_commit" in summary
    assert summary["dry_run"] is False
    assert (run_dir / "raw.csv").is_file()
    assert (run_dir / "summary.json").is_file()
    assert run_dir.parent.name.count("-") == 2  # YYYY-MM-DD
    assert run_dir.name.startswith("telemetry_probe_")
