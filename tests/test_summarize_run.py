"""Read-only acrobat-summarize-run (no CAN, no writes)."""

from __future__ import annotations

import json
from pathlib import Path

from acrobat.campaign.schema import RAW_CSV_FIELDS
from acrobat.cli.summarize_run import main as summarize_main


def _write_summary(run_dir: Path, payload: dict) -> Path:
    run_dir.mkdir(parents=True)
    (run_dir / "summary.json").write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )
    return run_dir


def _write_csv(run_dir: Path, rows: list[dict[str, str]]) -> None:
    header = list(RAW_CSV_FIELDS)
    lines = [",".join(header)]
    for row in rows:
        lines.append(",".join(row.get(name, "") for name in header))
    (run_dir / "raw.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_summary_only_run(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(
        tmp_path / "extended_travel_speed_sweep_120000",
        {
            "test_name": "extended_travel_speed_sweep",
            "ok": True,
            "abort_reason": None,
            "planned_trials": 24,
            "completed_trials": 24,
            "run_id": "extended_travel_speed_sweep_120000",
            "run_dir": "/tmp/example",
            "raw_schema_version": 2,
            "git_commit": "abc",
            "config_hash_sha256": "def",
            "predicted_travel_deg": 1440.0,
            "failures": [],
            "derived": {"n_trials": 24},
            "trials": [
                {
                    "trial_id": 1,
                    "requested_delta_deg": 30.0,
                    "command_speed_dps": 2.0,
                }
            ],
            "started_at_utc": "2026-08-27T08:00:00.000000Z",
            "finished_at_utc": "2026-08-27T08:10:00.000000Z",
            "can_interface_startup": {"channel": "can0"},
            "mode": "travel_speed_sweep",
            "telemetry_reliability": {
                "total_sample_attempts": 10,
                "valid_first_attempt_samples": 9,
                "missed_valid_replies": 1,
                "loss_rate": 0.1,
                "recovery_after_loss_events": 1,
                "current_consecutive_loss_streak": 0,
                "maximum_consecutive_loss_streak": 1,
                "loss_burst_histogram": {"1": 1},
                "loss_count_by_trial": {"1": 1},
                "loss_count_by_phase": {"motion": 1},
                "invalid_candidates": 0,
                "n_trials_with_degraded_telemetry": 1,
            },
        },
    )
    before = (run_dir / "summary.json").read_text(encoding="utf-8")
    code = summarize_main([str(run_dir)])
    after = (run_dir / "summary.json").read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert code == 0
    assert before == after
    assert "test_type: extended_travel_speed_sweep" in out
    assert "mode: travel_speed_sweep" in out
    assert "ok: true" in out
    assert "abort_reason: not present" in out
    assert "planned_trials: 24" in out
    assert "completed_trials: 24" in out
    assert "started_at_utc: 2026-08-27T08:00:00.000000Z" in out
    assert "can_interface_startup:" in out
    assert '"channel": "can0"' in out
    assert "raw.csv: not present" in out
    assert "summary.json: present" in out
    assert "total_sample_attempts: 10" in out
    assert "missed_valid_replies: 1" in out
    assert "n_trials_with_degraded_telemetry: 1" in out
    assert "predicted_travel_deg: 1440" in out
    assert "INTERNAL MOTOR ANGLE ONLY" in out
    assert not (run_dir / "report.md").exists()


def test_summary_and_raw_csv(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(
        tmp_path / "step_response_010000",
        {
            "test_type": "step_response",
            "ok": False,
            "abort_reason": "5 consecutive missed valid 0x92 replies",
            "planned_trials": 2,
            "completed_trials": 1,
            "run_id": "step_response_010000",
            "failures": ["5 consecutive missed valid 0x92 replies"],
            "trials": [],
        },
    )
    _write_csv(
        run_dir,
        [
            {
                "timestamp_monotonic_s": "1.0",
                "timestamp_utc": "2026-08-27T08:00:00.000000Z",
                "run_id": "step_response_010000",
                "test_type": "step_response",
                "trial_id": "1",
                "cycle_id": "",
                "phase": "preflight",
                "event_type": "sample_valid",
                "requested_delta_deg": "30",
                "command_speed_dps": "5",
                "angle_deg": "10.0",
                "quality_flag": "ok",
                "reply_latency_s": "0.01",
                "timeout_duration_s": "",
                "stop_issued": "",
                "stop_attempt_status": "",
                "state_voltage_v": "24.1",
            },
            {
                "timestamp_monotonic_s": "1.05",
                "timestamp_utc": "2026-08-27T08:00:00.050000Z",
                "run_id": "step_response_010000",
                "test_type": "step_response",
                "trial_id": "1",
                "phase": "motion",
                "event_type": "sample_loss",
                "requested_delta_deg": "30",
                "command_speed_dps": "5",
                "angle_deg": "",
                "quality_flag": "timeout",
                "reply_latency_s": "",
                "timeout_duration_s": "0.25",
                "stop_issued": "",
                "state_voltage_v": "",
            },
            {
                "timestamp_monotonic_s": "1.10",
                "timestamp_utc": "2026-08-27T08:00:00.100000Z",
                "run_id": "step_response_010000",
                "test_type": "step_response",
                "trial_id": "1",
                "phase": "motion",
                "event_type": "invalid_candidate",
                "requested_delta_deg": "30",
                "command_speed_dps": "5",
                "angle_deg": "",
                "quality_flag": "host_query",
                "rejection_reason": "host_query",
                "timeout_duration_s": "",
            },
            {
                "timestamp_monotonic_s": "1.11",
                "timestamp_utc": "2026-08-27T08:00:00.110000Z",
                "run_id": "step_response_010000",
                "test_type": "step_response",
                "trial_id": "1",
                "phase": "motion",
                "event_type": "host_query_echo",
                "requested_delta_deg": "30",
                "command_speed_dps": "5",
                "quality_flag": "query_shaped_host_query",
                "rejection_reason": "query_shaped_host_query",
                "response_hex": "92 00 00 00 00 00 00 00",
                "host_echo_count": "1",
            },
            {
                "timestamp_monotonic_s": "1.20",
                "timestamp_utc": "2026-08-27T08:00:00.200000Z",
                "run_id": "step_response_010000",
                "test_type": "step_response",
                "trial_id": "1",
                "phase": "abort_cleanup",
                "event_type": "stop_0x81",
                "requested_delta_deg": "30",
                "command_speed_dps": "5",
                "angle_deg": "12.5",
                "quality_flag": "cleanup_sent",
                "stop_issued": "true",
                "stop_attempt_status": "sent",
                "t_stop_monotonic_s": "1.20",
                "command_hex": "81 00 00 00 00 00 00 00",
            },
        ],
    )
    code = summarize_main([str(run_dir)])
    out = capsys.readouterr().out
    assert code == 0
    assert "test_type: step_response" in out
    assert "csv.row_count: 5" in out
    assert "csv.sample_rows: 1" in out
    assert "csv.valid_telemetry_rows: 1" in out
    assert "csv.timeout_loss_rows: 1" in out
    assert "csv.invalid_candidate_rows: 1" in out
    assert "csv.host_query_echo_rows: 1" in out
    assert "csv.counts_by_phase:" in out
    assert "motion=3" in out
    assert "csv.counts_by_event_type:" in out
    assert "csv.loss_counts_by_trial: 1=1" in out
    assert "csv.loss_counts_by_phase: motion=1" in out
    assert "requested_delta_deg=30" in out
    assert "command_speed_dps=5" in out
    assert "csv.internal_motor_angle_min_deg: 10" in out
    assert "csv.internal_motor_angle_max_deg: 12.5" in out
    assert "internal motor angle" in out.lower()
    assert "csv.state_voltage_v:" in out
    assert "csv.reply_latency_s:" in out
    assert "p95=" in out
    assert "csv.timeout_duration_s_count: 1" in out
    assert "csv.stop_issued_count: 1" in out
    assert "sent=1" in out
    assert "Not output-shaft" in out or "not output-shaft" in out


def test_missing_summary_json_fails(tmp_path: Path, capsys) -> None:
    empty = tmp_path / "empty_run"
    empty.mkdir()
    code = summarize_main([str(empty)])
    err = capsys.readouterr().err
    assert code == 2
    assert "missing summary.json" in err


def test_missing_directory_fails(tmp_path: Path, capsys) -> None:
    code = summarize_main([str(tmp_path / "no_such_run")])
    err = capsys.readouterr().err
    assert code == 2
    assert "does not exist" in err


def test_missing_telemetry_reliability_is_labelled(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(
        tmp_path / "travel_envelope_000001",
        {
            "test_type": "travel_envelope",
            "ok": True,
            "planned_trials": 2,
            "completed_trials": 2,
        },
    )
    code = summarize_main([str(run_dir)])
    out = capsys.readouterr().out
    assert code == 0
    assert "telemetry_reliability: not present" in out
    assert "total_sample_attempts: not present" in out
    assert "loss_rate: not present" in out
    assert "n_trials_with_degraded_telemetry: not present" in out
    assert "host_echo_count: not present" in out
    assert "can_interface: not present" in out
    assert "mode: not present" in out
    assert "derived: not present" in out
    assert "trials: not present" in out
    assert "csv_metrics: not present" in out
