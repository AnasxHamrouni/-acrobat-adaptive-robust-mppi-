"""Inter-trial RX drain for campaign sessions (no live CAN)."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from acrobat.campaign.plans import TrialPlan
from acrobat.campaign.schema import (
    EVENT_NOTE,
    EVENT_STOP,
    PHASE_ABORT_CLEANUP,
    PHASE_INTER_TRIAL_DRAIN,
    TEST_TRAVEL_ENVELOPE,
)
from acrobat.campaign.session import run_campaign
from acrobat.cli.actuator_characterize import STOP_RESIDUE_DRAIN_S
from acrobat.config import load_config
from acrobat.motor import can_interface_diagnostics
from acrobat.protocol import (
    CMD_INCREMENTAL_ANGLE,
    CMD_STOP,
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
_UNEXPECTED_0X92 = MS12025_V3_0X92_BEFORE_CW


class _Clock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.t += max(float(dt), 0.0)


def _plan(trial_id: int, *, issue_stop_after: bool = True) -> TrialPlan:
    return TrialPlan(
        trial_id=trial_id,
        cycle_id=None,
        requested_delta_deg=0.25,
        command_speed_dps=2.0,
        sample_hz=50.0,
        settle_s=0.0,
        post_stop_s=0.0,
        issue_stop_after=issue_stop_after,
    )


def _install_fake(
    monkeypatch: pytest.MonkeyPatch,
    *,
    residue_on_stop: bytes | None = None,
    residue_on_a8: bytes | None = None,
    residue_can_id: int | None = None,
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
            self.response_id = config.motor.response_id
            self.pending_rx: list[tuple[int, bytes]] = []
            self.tx: list[int] = []
            self.drain_calls: list[dict[str, float | int]] = []
            motors.append(self)

        def connect(self) -> None:
            return None

        def disconnect(self) -> None:
            return None

        def drain_receive_queue(
            self,
            *,
            window_s: float,
            poll_s: float = 0.01,
            monotonic_fn=None,
            sleep_fn=None,
        ) -> list[tuple[int, bytes]]:
            sent_before = len(self.tx)
            frames = list(self.pending_rx)
            self.pending_rx.clear()
            self.drain_calls.append(
                {
                    "window_s": float(window_s),
                    "tx_during": len(self.tx) - sent_before,
                    "n_frames": len(frames),
                }
            )
            return frames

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
                if residue_on_a8 is not None:
                    self.pending_rx.append(
                        (
                            residue_can_id if residue_can_id is not None else self.response_id,
                            residue_on_a8,
                        )
                    )
            return bytes(payload)

        def read_multi_turn(self):
            return parse_multi_turn(MS12025_V3_0X92_BEFORE_CW)

        def stop(self) -> None:
            self.tx.append(CMD_STOP)
            self.stop_calls += 1
            if residue_on_stop is not None:
                self.pending_rx.append(
                    (
                        residue_can_id if residue_can_id is not None else self.response_id,
                        residue_on_stop,
                    )
                )

    monkeypatch.setattr("acrobat.campaign.session.MotorCAN", FakeMotor)
    return motors


def _run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    plans: list[TrialPlan],
    motors: list[object],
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
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        utc_fn=lambda: "2026-08-25T14:08:03.000000Z",
    )
    summary_path = next((tmp_path / "data").rglob("summary.json"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert motors, "FakeMotor was not constructed"
    return code, summary, summary_path.parent, motors[-1]


def _csv_rows(run_dir: Path) -> list[dict[str, str]]:
    with (run_dir / "raw.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() in {"true", "1"}


def _parse_utc(value: str) -> datetime:
    parsed = datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%S.%fZ")
    return parsed.replace(tzinfo=timezone.utc)


def _inter_trial_notes(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [
        r
        for r in rows
        if r["phase"] == PHASE_INTER_TRIAL_DRAIN and r["event_type"] == EVENT_NOTE
    ]


def test_first_trial_has_no_inter_trial_drain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch, residue_on_stop=build_stop())
    code, summary, run_dir, motor = _run(tmp_path, monkeypatch, [_plan(1)], motors)
    rows = _csv_rows(run_dir)

    assert code == 0
    assert summary["ok"] is True
    assert len(motor.drain_calls) == 1
    assert motor.drain_calls[0]["window_s"] == pytest.approx(STOP_RESIDUE_DRAIN_S)
    assert _inter_trial_notes(rows) == []


def test_second_and_later_trials_drain_expected_stop_residue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch, residue_on_stop=build_stop())
    plans = [_plan(1), _plan(2), _plan(3)]
    code, summary, run_dir, motor = _run(tmp_path, monkeypatch, plans, motors)
    rows = _csv_rows(run_dir)
    notes = _inter_trial_notes(rows)

    assert code == 0
    assert summary["ok"] is True
    assert [c["window_s"] for c in motor.drain_calls] == pytest.approx(
        [STOP_RESIDUE_DRAIN_S, STOP_RESIDUE_DRAIN_S, STOP_RESIDUE_DRAIN_S]
    )
    assert len(notes) == 2
    assert [int(r["trial_id"]) for r in notes] == [2, 3]
    for note in notes:
        assert note["quality_flag"] == "expected_stop_residue"
        assert note["command_hex"] == payload_hex(build_stop())
        assert note["response_hex"] == payload_hex(build_stop())
        assert note["response_id"] == "0x141"
        assert float(note["timestamp_monotonic_s"]) > 0
        assert _parse_utc(note["timestamp_utc"]).tzinfo is timezone.utc
        assert _as_bool(note["command_issued"]) is False


def test_drain_sends_no_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    motors = _install_fake(monkeypatch, residue_on_stop=build_stop())
    code, _summary, _run_dir, motor = _run(
        tmp_path, monkeypatch, [_plan(1), _plan(2)], motors
    )
    assert code == 0
    assert motor.drain_calls
    assert all(call["tx_during"] == 0 for call in motor.drain_calls)


def test_unexpected_residue_aborts_and_cleanup_after_a8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Leftover 0x92 after an A8 with no trial stop issues one cleanup 0x81."""

    motors = _install_fake(monkeypatch, residue_on_a8=_UNEXPECTED_0X92)
    plans = [_plan(1, issue_stop_after=False), _plan(2)]
    code, summary, run_dir, motor = _run(tmp_path, monkeypatch, plans, motors)
    rows = _csv_rows(run_dir)
    notes = _inter_trial_notes(rows)
    cleanup = [
        r for r in rows if r["phase"] == PHASE_ABORT_CLEANUP and r["event_type"] == EVENT_STOP
    ]

    assert code == 1
    assert len(notes) == 1
    assert "unexpected_residue" in notes[0]["quality_flag"]
    assert int(notes[0]["trial_id"]) == 2
    assert notes[0]["response_hex"] == payload_hex(_UNEXPECTED_0X92)
    assert notes[0]["command_hex"] == payload_hex(_UNEXPECTED_0X92)
    assert "0x141" in str(summary["abort_reason"])
    assert payload_hex(_UNEXPECTED_0X92) in str(summary["abort_reason"])
    assert summary["motion_started"] is True
    assert summary["stop_cleanup_attempted"] is True
    assert summary["stop_cleanup_succeeded"] is True
    assert len(cleanup) == 1
    assert motor.stop_calls == 1
    assert motor.a8_count == 1


def test_unexpected_residue_after_completed_stop_still_issues_final_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Trial 0x81 does not satisfy the session-level abort cleanup stop."""

    motors = _install_fake(monkeypatch, residue_on_stop=_UNEXPECTED_0X92)
    code, summary, run_dir, motor = _run(
        tmp_path, monkeypatch, [_plan(1), _plan(2)], motors
    )
    rows = _csv_rows(run_dir)
    cleanup = [r for r in rows if r["phase"] == PHASE_ABORT_CLEANUP]

    assert code == 1
    assert "unexpected_residue" in _inter_trial_notes(rows)[0]["quality_flag"]
    assert motor.stop_calls == 2
    assert len(cleanup) == 1
    assert summary["stop_cleanup_attempted"] is True
    assert summary["final_cleanup_stop_attempted"] is True
    assert summary["final_cleanup_stop_succeeded"] is True
    assert summary["normal_trial_stop_issued_count"] == 1
    assert summary["motion_started"] is True
