"""Shared raw CSV schema and phase/event labels for pre-mount campaign runs."""

from __future__ import annotations

from typing import Any, Final, Mapping

UNRESOLVED: Final[str] = "unresolved"

# v1: live CSVs that left timestamp columns blank (angle-only offline metrics).
# v2: every event/sample row has monotonic + timezone-aware UTC timestamps.
RAW_SCHEMA_VERSION: Final[int] = 2
RAW_SCHEMA_VERSION_LEGACY: Final[int] = 1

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
    "t_command_monotonic_s",
    "t_stop_monotonic_s",
    "stop_attempt_status",
    "consecutive_loss_count",
    "max_consecutive_loss",
    "total_loss_count",
    "candidate_count",
    "host_echo_count",
    "rejection_reason",
    "reply_latency_s",
    "timeout_duration_s",
)

PHASE_PREFLIGHT = "preflight"
PHASE_MOTION = "motion"
PHASE_SETTLE = "settle"
PHASE_POST_STOP = "post_stop"
PHASE_REVERSAL_SETTLE = "reversal_settle"
PHASE_PAUSE = "pause"
PHASE_ABORT = "abort"
PHASE_ABORT_CLEANUP = "abort_cleanup"
PHASE_HEALTH = "health"
PHASE_INTER_TRIAL_DRAIN = "inter_trial_drain"

EVENT_SAMPLE = "sample"
EVENT_STATE = "state"
EVENT_COMMAND = "command_0xA8"
EVENT_STOP = "stop_0x81"
EVENT_NOTE = "note"
EVENT_ABORT = "abort"
EVENT_SAMPLE_ATTEMPT = "sample_attempt"
EVENT_SAMPLE_VALID = "sample_valid"
EVENT_SAMPLE_LOSS = "sample_loss"
EVENT_INVALID_CANDIDATE = "invalid_candidate"
EVENT_HOST_ECHO = "host_query_echo"
EVENT_RECOVERY_AFTER_LOSS = "recovery_after_loss"
EVENT_TELEMETRY_LOSS_ABORT = "telemetry_loss_abort"

TEST_TRAVEL_ENVELOPE = "travel_envelope"
TEST_STEP_RESPONSE = "step_response"
TEST_SPEED_AGILITY = "speed_agility"
TEST_REVERSAL_CYCLE = "reversal_cycle"
TEST_STOP_RESPONSE = "stop_response"
TEST_ENDURANCE_CYCLE = "endurance_cycle"
TEST_MOTION_TELEMETRY_LOSS = "motion_telemetry_loss"
TEST_EXTENDED_TRAVEL_SPEED_SWEEP = "extended_travel_speed_sweep"
TEST_EXTENDED_LARGE_STEP = "extended_large_step_response"
TEST_EXTENDED_REVERSAL = "extended_reversal_cycles"
TEST_EXTENDED_STOP_RESPONSE = "extended_stop_response"
TEST_EXTENDED_ENDURANCE = "extended_moderate_endurance"
TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL = "extended_multi_revolution_reversal"
# Diagnostic-only; not a motion campaign. Do not add to CAMPAIGN_TEST_TYPES.
TEST_TELEMETRY_PROBE = "telemetry_probe"
TEST_TORQUE_PROBE = "torque_probe"
TEST_BACKDRIVE_PROBE = "backdrive_probe"
TEST_CAN_RTT = "can_rtt"

CAMPAIGN_TEST_TYPES: Final[tuple[str, ...]] = (
    TEST_TRAVEL_ENVELOPE,
    TEST_STEP_RESPONSE,
    TEST_SPEED_AGILITY,
    TEST_REVERSAL_CYCLE,
    TEST_STOP_RESPONSE,
    TEST_ENDURANCE_CYCLE,
    TEST_MOTION_TELEMETRY_LOSS,
    TEST_EXTENDED_TRAVEL_SPEED_SWEEP,
    TEST_EXTENDED_LARGE_STEP,
    TEST_EXTENDED_REVERSAL,
    TEST_EXTENDED_STOP_RESPONSE,
    TEST_EXTENDED_ENDURANCE,
    TEST_EXTENDED_MULTI_REVOLUTION_REVERSAL,
)

CAMPAIGN_EVENT_TYPES: Final[tuple[str, ...]] = (
    EVENT_SAMPLE,
    EVENT_STATE,
    EVENT_COMMAND,
    EVENT_STOP,
    EVENT_NOTE,
    EVENT_ABORT,
)

TELEMETRY_LOSS_EVENT_TYPES: Final[tuple[str, ...]] = (
    EVENT_SAMPLE_ATTEMPT,
    EVENT_SAMPLE_VALID,
    EVENT_SAMPLE_LOSS,
    EVENT_INVALID_CANDIDATE,
    EVENT_HOST_ECHO,
    EVENT_RECOVERY_AFTER_LOSS,
    EVENT_TELEMETRY_LOSS_ABORT,
)


def _is_blank(value: Any) -> bool:
    return value is None or value == ""


def stamp_raw_event(
    fields: Mapping[str, Any] | None = None,
    *,
    run_id: str,
    test_type: str,
    monotonic_s: float,
    timestamp_utc: str,
    stop_issued: bool = False,
) -> dict[str, Any]:
    """Fill one campaign CSV row, always including monotonic and UTC timestamps.

    Empty-string placeholders must not suppress timestamps (``setdefault`` on a
    pre-initialized ``""`` is how live schema-v1 CSVs lost all clocks).
    """

    payload: dict[str, Any] = {key: "" for key in RAW_CSV_FIELDS}
    if fields:
        for key, value in fields.items():
            if key in payload and value is not None:
                payload[key] = value
    if _is_blank(payload.get("run_id")):
        payload["run_id"] = run_id
    if _is_blank(payload.get("test_type")):
        payload["test_type"] = test_type
    if _is_blank(payload.get("timestamp_monotonic_s")):
        payload["timestamp_monotonic_s"] = monotonic_s
    if _is_blank(payload.get("timestamp_utc")):
        payload["timestamp_utc"] = timestamp_utc
    if _is_blank(payload.get("command_issued")):
        payload["command_issued"] = False
    if _is_blank(payload.get("stop_issued")):
        payload["stop_issued"] = stop_issued
    return payload
