"""Read-only acrobat-inspect-run (no CAN, no writes)."""

from __future__ import annotations

import json
from pathlib import Path

from acrobat.campaign.schema import RAW_CSV_FIELDS
from acrobat.cli.inspect_run import main as inspect_main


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
        lines.append(",".join(str(row.get(name, "")) for name in header))
    (run_dir / "raw.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _base_row(**fields: str) -> dict[str, str]:
    row = {name: "" for name in RAW_CSV_FIELDS}
    row.update(fields)
    return row


def _trial6_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = [
        _base_row(
            timestamp_monotonic_s="100.00",
            timestamp_utc="2026-08-27T12:00:00.000000Z",
            trial_id="6",
            phase="preflight",
            event_type="sample_valid",
            requested_delta_deg="90",
            command_speed_dps="20",
            angle_deg="0.10",
            quality_flag="sample_valid",
            reply_latency_s="0.011",
            consecutive_loss_count="0",
            total_loss_count="0",
            response_hex="92 0A 00 00 00 00 00 00",
        ),
        _base_row(
            timestamp_monotonic_s="100.10",
            timestamp_utc="2026-08-27T12:00:00.100000Z",
            trial_id="6",
            phase="motion",
            event_type="command_0xA8",
            requested_delta_deg="90",
            command_speed_dps="20",
            command_hex="A8 00 14 00 28 23 00 00",
            command_issued="True",
            quality_flag="ok",
            t_command_monotonic_s="100.10",
        ),
    ]
    # 25 valid samples before stop (motion), plus a duplicate sample event that
    # must not double-count the angle window.
    for i in range(25):
        t = 100.20 + 0.05 * i
        angle = 0.20 + i * 0.5
        rows.append(
            _base_row(
                timestamp_monotonic_s=f"{t:.2f}",
                timestamp_utc="2026-08-27T12:00:00.200000Z",
                trial_id="6",
                phase="motion",
                event_type="sample_valid",
                requested_delta_deg="90",
                command_speed_dps="20",
                angle_deg=f"{angle:.2f}",
                quality_flag="sample_valid",
                reply_latency_s="0.012",
                consecutive_loss_count="0",
                total_loss_count="0",
                t_command_monotonic_s="100.10",
                response_hex="92 14 00 00 00 00 00 00",
            )
        )
        rows.append(
            _base_row(
                timestamp_monotonic_s=f"{t:.2f}",
                trial_id="6",
                phase="motion",
                event_type="sample",
                requested_delta_deg="90",
                command_speed_dps="20",
                angle_deg=f"{angle:.2f}",
                quality_flag="ok",
                t_command_monotonic_s="100.10",
            )
        )
    rows.append(
        _base_row(
            timestamp_monotonic_s="101.50",
            timestamp_utc="2026-08-27T12:00:01.500000Z",
            trial_id="6",
            phase="motion",
            event_type="sample_loss",
            requested_delta_deg="90",
            command_speed_dps="20",
            quality_flag="sample_loss",
            timeout_duration_s="0.25",
            consecutive_loss_count="1",
            total_loss_count="1",
            candidate_count="1",
            rejection_reason="query_shaped_host_query",
            command_hex="92 00 00 00 00 00 00 00",
            response_hex="92 00 00 00 00 00 00 00",
            t_command_monotonic_s="100.10",
        )
    )
    rows.append(
        _base_row(
            timestamp_monotonic_s="101.51",
            trial_id="6",
            phase="motion",
            event_type="invalid_candidate",
            requested_delta_deg="90",
            command_speed_dps="20",
            quality_flag="query_shaped_host_query",
            rejection_reason="query_shaped_host_query",
            response_hex="92 00 00 00 00 00 00 00",
            consecutive_loss_count="1",
            total_loss_count="1",
        )
    )
    rows.append(
        _base_row(
            timestamp_monotonic_s="101.60",
            timestamp_utc="2026-08-27T12:00:01.600000Z",
            trial_id="6",
            phase="post_stop",
            event_type="stop_0x81",
            requested_delta_deg="90",
            command_speed_dps="20",
            command_hex="81 00 00 00 00 00 00 00",
            stop_issued="True",
            quality_flag="ok",
            t_command_monotonic_s="100.10",
            t_stop_monotonic_s="101.60",
            stop_attempt_status="sent",
        )
    )
    for i in range(22):
        t = 101.70 + 0.05 * i
        rows.append(
            _base_row(
                timestamp_monotonic_s=f"{t:.2f}",
                trial_id="6",
                phase="post_stop",
                event_type="sample_valid",
                requested_delta_deg="90",
                command_speed_dps="20",
                angle_deg=f"{12.0 + i * 0.01:.2f}",
                quality_flag="sample_valid",
                reply_latency_s="0.013",
                consecutive_loss_count="0",
                total_loss_count="1",
                t_command_monotonic_s="100.10",
                t_stop_monotonic_s="101.60",
            )
        )
    rows.append(
        _base_row(
            timestamp_monotonic_s="103.00",
            timestamp_utc="2026-08-27T12:00:03.000000Z",
            trial_id="6",
            phase="abort_cleanup",
            event_type="stop_0x81",
            command_hex="81 00 00 00 00 00 00 00",
            stop_issued="True",
            quality_flag="cleanup_sent",
            stop_attempt_status="sent",
            t_stop_monotonic_s="103.00",
        )
    )
    return rows


def test_trial_6_timeline(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(
        tmp_path / "extended_travel_speed_sweep_120000",
        {
            "test_type": "extended_travel_speed_sweep",
            "ok": False,
            "abort_reason": "interrupted",
            "raw_schema_version": 2,
            "final_cleanup_stop_attempted": True,
            "final_cleanup_stop_succeeded": True,
            "final_cleanup_stop_failure": None,
            "trials": [
                {
                    "trial_id": 6,
                    "requested_delta_deg": 90.0,
                    "command_speed_dps": 20.0,
                }
            ],
        },
    )
    _write_csv(run_dir, _trial6_rows())
    before_summary = (run_dir / "summary.json").read_text(encoding="utf-8")
    before_csv = (run_dir / "raw.csv").read_text(encoding="utf-8")
    code = inspect_main([str(run_dir), "--trial-id", "6"])
    out = capsys.readouterr().out
    assert code == 0
    assert (run_dir / "summary.json").read_text(encoding="utf-8") == before_summary
    assert (run_dir / "raw.csv").read_text(encoding="utf-8") == before_csv
    assert "INTERNAL MOTOR ANGLE ONLY" in out
    assert "angle_label: internal motor angle from 0x92 only" in out
    assert "raw_schema_version: 2" in out
    assert "trial_id: 6" in out
    assert "requested_delta_deg: 90" in out
    assert "command_speed_dps: 20" in out
    assert "event_type=command_0xA8" in out
    assert "event_type=stop_0x81" in out
    assert "dt_from_0xA8_s=" in out
    assert "dt_from_normal_0x81_s=" in out
    assert "dt_0xA8_to_normal_0x81_s: 1.5" in out
    assert "command_0xA8: timestamp_monotonic_s=100.1" in out
    assert "normal_0x81: timestamp_monotonic_s=101.6" in out
    assert "by_phase:" in out
    assert "by_event_type:" in out
    assert "by_quality_flag:" in out
    assert "query_shaped_host_query=" in out
    assert "before_normal_stop_n: 20" in out
    assert "after_normal_stop_n: 20" in out
    assert "missing_replies:" in out
    assert "n: 1" in out
    assert "timeout_duration_s=0.25" in out
    assert "consecutive_loss_count=1" in out
    assert "total_loss_count=1" in out
    assert "abort_cleanup:" in out
    assert "issued: true" in out
    assert "timestamp_monotonic_s=103" in out
    assert "outcome: succeeded" in out
    assert "cleanup_sent" in out
    assert "read_only: true" in out
    assert "internal motor angle from 0x92 only" in out


def test_default_trial_id_is_six(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(
        tmp_path / "extended_travel_speed_sweep_010000",
        {"test_type": "extended_travel_speed_sweep", "raw_schema_version": 2, "ok": True},
    )
    rows = _trial6_rows()
    rows.insert(
        0,
        _base_row(
            timestamp_monotonic_s="90.00",
            trial_id="1",
            phase="motion",
            event_type="command_0xA8",
            requested_delta_deg="30",
            command_speed_dps="2",
            command_hex="A8 00 02 00 00 00 00 00",
        ),
    )
    _write_csv(run_dir, rows)
    code = inspect_main([str(run_dir)])
    out = capsys.readouterr().out
    assert code == 0
    assert "trial_id: 6" in out
    assert "requested_delta_deg: 90" in out
    assert "requested_delta_deg: 30" not in out


def test_incomplete_run_without_stop(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(
        tmp_path / "extended_travel_speed_sweep_020000",
        {
            "test_type": "extended_travel_speed_sweep",
            "ok": False,
            "abort_reason": "5 consecutive missed valid 0x92 replies",
            "raw_schema_version": 2,
            "final_cleanup_stop_attempted": True,
            "final_cleanup_stop_succeeded": True,
        },
    )
    _write_csv(
        run_dir,
        [
            _base_row(
                timestamp_monotonic_s="10",
                trial_id="6",
                phase="motion",
                event_type="command_0xA8",
                requested_delta_deg="45",
                command_speed_dps="10",
                command_hex="A8 00 0A 00 00 00 00 00",
                quality_flag="ok",
            ),
            _base_row(
                timestamp_monotonic_s="10.2",
                trial_id="6",
                phase="motion",
                event_type="sample_loss",
                quality_flag="sample_loss",
                timeout_duration_s="0.25",
                consecutive_loss_count="5",
                total_loss_count="5",
            ),
            _base_row(
                timestamp_monotonic_s="10.3",
                trial_id="6",
                phase="abort_cleanup",
                event_type="stop_0x81",
                command_hex="81 00 00 00 00 00 00 00",
                quality_flag="cleanup_sent",
                stop_attempt_status="sent",
            ),
        ],
    )
    code = inspect_main([str(run_dir), "--trial-id", "6"])
    out = capsys.readouterr().out
    assert code == 0
    assert "normal_0x81: not present" in out
    assert "dt_0xA8_to_normal_0x81_s: not present" in out
    assert "before_normal_stop: not present (no normal 0x81)" in out
    assert "after_normal_stop: not present (no normal 0x81)" in out
    assert "missing_replies:" in out
    assert "consecutive_loss_count=5" in out
    assert "issued: true" in out
    assert "outcome: succeeded" in out
    assert "dt_from_0xA8_s=0.2" in out


def test_absent_fields_and_missing_trial(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(
        tmp_path / "extended_large_step_response_030000",
        {"test_name": "extended_large_step_response", "ok": True},
    )
    _write_csv(
        run_dir,
        [
            _base_row(
                timestamp_monotonic_s="1",
                trial_id="1",
                phase="motion",
                event_type="sample",
                angle_deg="1.5",
            )
        ],
    )
    code = inspect_main([str(run_dir), "--trial-id", "6"])
    out = capsys.readouterr().out
    assert code == 0
    assert "test_type: extended_large_step_response" in out
    assert "raw_schema_version: not present" in out
    assert "requested_delta_deg: not present" in out
    assert "command_speed_dps: not present" in out
    assert "csv_rows: not present" in out
    assert "event_timeline:" in out
    assert "(none)" in out
    assert "command_0xA8: not present" in out
    assert "by_phase: not present" in out
    assert "issued: false" in out
    assert "outcome: not issued" in out
    assert "summary.final_cleanup_stop_attempted: not present" in out


def test_summary_condition_when_csv_incomplete(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(
        tmp_path / "extended_travel_speed_sweep_040000",
        {
            "test_type": "extended_travel_speed_sweep",
            "raw_schema_version": 2,
            "trials": [{"trial_id": 6, "requested_delta_deg": 60.0, "command_speed_dps": 5.0}],
            "final_cleanup_stop_attempted": False,
        },
    )
    (run_dir / "raw.csv").write_text(
        "timestamp_monotonic_s,phase,event_type,trial_id\n1.0,motion,note,6\n",
        encoding="utf-8",
    )
    code = inspect_main([str(run_dir), "--trial-id", "6"])
    out = capsys.readouterr().out
    assert code == 0
    assert "requested_delta_deg: 60" in out
    assert "command_speed_dps: 5" in out
    assert "angle_deg=not present" in out
    assert "rejection_reason=not present" in out
    assert "by_rejection_reason:" in out


def test_missing_directory_and_empty_run(tmp_path: Path, capsys) -> None:
    code = inspect_main([str(tmp_path / "no_such_run")])
    err = capsys.readouterr().err
    assert code == 2
    assert "does not exist" in err
    empty = tmp_path / "empty_run"
    empty.mkdir()
    code = inspect_main([str(empty)])
    err = capsys.readouterr().err
    assert code == 2
    assert "missing summary.json and raw.csv" in err


def test_rejects_non_positive_trial_id(tmp_path: Path, capsys) -> None:
    run_dir = _write_summary(tmp_path / "run", {"ok": True})
    (run_dir / "raw.csv").write_text("trial_id\n6\n", encoding="utf-8")
    code = inspect_main([str(run_dir), "--trial-id", "0"])
    err = capsys.readouterr().err
    assert code == 2
    assert "positive integer" in err
