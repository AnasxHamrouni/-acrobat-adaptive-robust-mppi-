"""Campaign CSV timestamp stamping (no CAN)."""

from __future__ import annotations

from datetime import datetime, timezone

from acrobat.campaign.schema import (
    CAMPAIGN_EVENT_TYPES,
    EVENT_ABORT,
    EVENT_COMMAND,
    EVENT_NOTE,
    EVENT_SAMPLE,
    EVENT_STATE,
    EVENT_STOP,
    PHASE_ABORT,
    PHASE_HEALTH,
    PHASE_MOTION,
    PHASE_POST_STOP,
    PHASE_PREFLIGHT,
    stamp_raw_event,
)
from acrobat.runlog import utc_now_iso


def _parse_utc(value: str) -> datetime:
    parsed = datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%S.%fZ")
    return parsed.replace(tzinfo=timezone.utc)


def test_stamp_raw_event_fills_blank_placeholders() -> None:
    """Regression: pre-filled empty strings must not suppress clocks (schema v1 bug)."""

    row = stamp_raw_event(
        {
            "timestamp_monotonic_s": "",
            "timestamp_utc": "",
            "phase": PHASE_MOTION,
            "event_type": EVENT_SAMPLE,
        },
        run_id="travel_envelope_131653",
        test_type="travel_envelope",
        monotonic_s=12.5,
        timestamp_utc="2026-08-25T10:16:53.000000Z",
    )
    assert float(row["timestamp_monotonic_s"]) == 12.5
    assert _parse_utc(row["timestamp_utc"]).tzinfo is not None
    assert row["timestamp_utc"].endswith("Z")


def test_all_event_types_have_parseable_timestamps() -> None:
    phases = {
        EVENT_SAMPLE: PHASE_MOTION,
        EVENT_STATE: PHASE_HEALTH,
        EVENT_COMMAND: PHASE_MOTION,
        EVENT_STOP: PHASE_POST_STOP,
        EVENT_NOTE: PHASE_PREFLIGHT,
        EVENT_ABORT: PHASE_ABORT,
    }
    utc = utc_now_iso()
    _parse_utc(utc)
    for i, event in enumerate(CAMPAIGN_EVENT_TYPES):
        row = stamp_raw_event(
            {
                "phase": phases[event],
                "event_type": event,
                "trial_id": 1,
                "angle_deg": 0.1 if event == EVENT_SAMPLE else "",
                "command_issued": event == EVENT_COMMAND,
                "stop_issued": event == EVENT_STOP,
            },
            run_id="run",
            test_type="travel_envelope",
            monotonic_s=100.0 + i,
            timestamp_utc=utc,
        )
        assert float(row["timestamp_monotonic_s"]) == 100.0 + i
        parsed = _parse_utc(row["timestamp_utc"])
        assert parsed.tzinfo == timezone.utc
        assert row["event_type"] == event


def test_command_send_boundary_timestamp_is_preserved() -> None:
    row = stamp_raw_event(
        {
            "phase": PHASE_MOTION,
            "event_type": EVENT_COMMAND,
            "command_issued": True,
            "timestamp_monotonic_s": 7.25,
            "timestamp_utc": "2026-08-25T10:16:53.123456Z",
            "t_command_monotonic_s": 7.25,
        },
        run_id="run",
        test_type="step_response",
        monotonic_s=99.0,
        timestamp_utc="2026-08-25T10:16:59.000000Z",
    )
    assert float(row["timestamp_monotonic_s"]) == 7.25
    assert float(row["t_command_monotonic_s"]) == 7.25
    assert row["timestamp_utc"] == "2026-08-25T10:16:53.123456Z"
    assert row["command_issued"] is True


def test_stop_issued_timestamp_is_separate() -> None:
    row = stamp_raw_event(
        {
            "phase": PHASE_POST_STOP,
            "event_type": EVENT_STOP,
            "stop_issued": True,
            "timestamp_monotonic_s": 11.0,
            "t_command_monotonic_s": 7.25,
            "t_stop_monotonic_s": 11.0,
        },
        run_id="run",
        test_type="stop_response",
        monotonic_s=50.0,
        timestamp_utc="2026-08-25T10:17:01.000000Z",
    )
    assert float(row["timestamp_monotonic_s"]) == 11.0
    assert float(row["t_stop_monotonic_s"]) == 11.0
    assert float(row["t_command_monotonic_s"]) == 7.25
    assert row["stop_issued"] is True
