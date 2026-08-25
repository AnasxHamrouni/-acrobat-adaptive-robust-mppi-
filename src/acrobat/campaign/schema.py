"""Shared raw CSV schema and phase/event labels for pre-mount campaign runs."""

from __future__ import annotations

from typing import Final

UNRESOLVED: Final[str] = "unresolved"

RAW_CSV_FIELDS: Final[tuple[str, ...]] = (
    "timestamp_monotonic_s",
    "timestamp_utc",
    "run_id",
    "test_type",
    "trial_id",
    "cycle_id",
    "phase",
    "event_type",
    "requested_delta_deg",
    "command_speed_dps",
    "angle_deg",
    "response_id",
    "response_hex",
    "state_voltage_v",
    "state_error_byte",
    "command_hex",
    "command_issued",
    "stop_issued",
    "quality_flag",
)

PHASE_PREFLIGHT = "preflight"
PHASE_MOTION = "motion"
PHASE_SETTLE = "settle"
PHASE_POST_STOP = "post_stop"
PHASE_REVERSAL_SETTLE = "reversal_settle"
PHASE_PAUSE = "pause"
PHASE_ABORT = "abort"
PHASE_HEALTH = "health"

EVENT_SAMPLE = "sample"
EVENT_STATE = "state"
EVENT_COMMAND = "command_0xA8"
EVENT_STOP = "stop_0x81"
EVENT_NOTE = "note"
EVENT_ABORT = "abort"

TEST_TRAVEL_ENVELOPE = "travel_envelope"
TEST_STEP_RESPONSE = "step_response"
TEST_SPEED_AGILITY = "speed_agility"
TEST_REVERSAL_CYCLE = "reversal_cycle"
TEST_STOP_RESPONSE = "stop_response"
TEST_ENDURANCE_CYCLE = "endurance_cycle"

CAMPAIGN_TEST_TYPES: Final[tuple[str, ...]] = (
    TEST_TRAVEL_ENVELOPE,
    TEST_STEP_RESPONSE,
    TEST_SPEED_AGILITY,
    TEST_REVERSAL_CYCLE,
    TEST_STOP_RESPONSE,
    TEST_ENDURANCE_CYCLE,
)
