"""Offline pre-mount analysis (no CAN)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from acrobat.analyze.discover import discover_runs
from acrobat.analyze.metrics import build_analysis_bundle
from acrobat.analyze.parse import load_runs
from acrobat.analyze.pipeline import run_benchmark_analysis
from acrobat.campaign.schema import CAMPAIGN_TEST_TYPES

FIXTURE_ROOT = Path(__file__).resolve().parent / "fixtures" / "benchmark_data"


def test_discover_campaign_prefix() -> None:
    runs = discover_runs(FIXTURE_ROOT)
    names = {r.experiment for r in runs}
    assert "step_response" in names
    assert "step_response" in CAMPAIGN_TEST_TYPES


def test_campaign_bundle_and_bounds() -> None:
    records = load_runs(discover_runs(FIXTURE_ROOT, include_dates=["2026-08-24"]))
    bundle = build_analysis_bundle(records)
    assert bundle["campaign_trials"]
    assert bundle["operating_envelope"]
    bounds = bundle["mppi_motor_bench_bounds"]
    names = {b["name"] for b in bounds["bounds"]}
    assert "internal_angle_delay_s" in names
    assert "torque bounds" in bounds["never_emitted"]
    delay = next(b for b in bounds["bounds"] if b["name"] == "internal_angle_delay_s")
    assert delay["n"] == 2
    assert delay["flag"].startswith("preliminary")


def test_premount_report_style(tmp_path: Path) -> None:
    out = tmp_path / "premount"
    result = run_benchmark_analysis(
        input_root=FIXTURE_ROOT,
        output_dir=out,
        include_dates=["2026-08-24"],
        formats=["png"],
        make_pdf_report=False,
        report_style="pre_mount_motor_performance_benchmark",
    )
    assert (out / "REPORT.md").is_file()
    assert (out / "derived" / "mppi_motor_bench_bounds.json").is_file()
    report = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "internal motor" in report.lower() or "INTERNAL MOTOR" in report
    assert "MPPI" in report
    assert "Executive findings" in report
    assert "Conclusions for later MPPI" in report
    payload = json.loads((out / "derived" / "mppi_motor_bench_bounds.json").read_text())
    assert payload["can_opened"] is False
    assert result.get("plotting_error") or (out / "figures").exists()


def test_signed_vs_magnitude_velocity_aggregation() -> None:
    from acrobat.analyze.premount import operating_envelope_table

    trials = [
        {
            "requested_delta_deg": 10.0,
            "command_speed_dps": 2.0,
            "motion_direction": "positive",
            "velocity_quality_flag": "ok",
            "achieved_velocity_signed_mean_deg_s": 2.0,
            "achieved_velocity_magnitude_mean_deg_s": 2.0,
            "velocity_tracking_error_magnitude_deg_s": 0.0,
            "active_error_deg": 0.0,
        },
        {
            "requested_delta_deg": -10.0,
            "command_speed_dps": 2.0,
            "motion_direction": "negative",
            "velocity_quality_flag": "ok",
            "achieved_velocity_signed_mean_deg_s": -2.0,
            "achieved_velocity_magnitude_mean_deg_s": 2.0,
            "velocity_tracking_error_magnitude_deg_s": 0.0,
            "active_error_deg": 0.0,
        },
    ]
    rows = operating_envelope_table(trials)
    combined = next(r for r in rows if r["row_kind"] == "combined_magnitude")
    pos = next(r for r in rows if r["motion_direction"] == "positive")
    neg = next(r for r in rows if r["motion_direction"] == "negative")
    assert combined["achieved_speed_magnitude_mean_deg_s"] == pytest.approx(2.0)
    assert combined["speed_magnitude_tracking_error_mean_deg_s"] == pytest.approx(0.0)
    assert combined["positive_achieved_velocity_mean_deg_s"] == pytest.approx(2.0)
    assert combined["negative_achieved_velocity_mean_deg_s"] == pytest.approx(-2.0)
    assert combined["signed_directional_balance_mean_deg_s"] == pytest.approx(0.0)
    assert combined["signed_directional_balance_is_speed_metric"] is False
    assert "achieved_velocity_mean_dps" not in combined
    assert pos["achieved_velocity_signed_mean_deg_s"] == pytest.approx(2.0)
    assert neg["achieved_velocity_signed_mean_deg_s"] == pytest.approx(-2.0)
    for row in rows:
        assert "Achieved vel." not in str(row)
        notes = str(row.get("notes") or "")
        if row.get("signed_directional_balance_mean_deg_s") == 0.0:
            assert row["signed_directional_balance_is_speed_metric"] is False
            assert "not a speed" in notes or row["row_kind"] == "direction"


def test_velocity_fixture_recomputes_from_motion_phase_csv() -> None:
    records = load_runs(discover_runs(FIXTURE_ROOT, include_dates=["2026-08-26"]))
    bundle = build_analysis_bundle(records)
    trials = bundle["campaign_trials"]
    assert len(trials) == 2
    mags = [t["achieved_velocity_magnitude_mean_deg_s"] for t in trials]
    assert all(m == pytest.approx(2.0, abs=0.08) for m in mags)
    by_dir = {t["motion_direction"]: t for t in trials}
    assert by_dir["positive"]["achieved_velocity_signed_mean_deg_s"] == pytest.approx(2.0, abs=0.08)
    assert by_dir["negative"]["achieved_velocity_signed_mean_deg_s"] == pytest.approx(-2.0, abs=0.08)
    assert by_dir["positive"]["velocity_tracking_error_magnitude_deg_s"] == pytest.approx(0.0, abs=0.08)
    assert by_dir["positive"]["motion_delay_s"] == pytest.approx(0.05, abs=0.03)
    assert by_dir["positive"]["rise_time_10_90_s"] == pytest.approx(4.0, abs=0.2)
    assert by_dir["positive"]["timing_quality_flag"] == "ok"
    envelope = bundle["validated_operating_envelope"]
    combined = next(r for r in envelope if r["row_kind"] == "combined_magnitude")
    assert combined["achieved_speed_magnitude_mean_deg_s"] == pytest.approx(2.0, abs=0.08)
    assert combined["signed_directional_balance_is_speed_metric"] is False
    assert "achieved_velocity_mean_dps" not in combined
    names = {b["name"] for b in bundle["mppi_motor_bench_bounds"]["bounds"]}
    assert "achieved_speed_magnitude_dps" in names
    assert "achieved_velocity_signed_positive_dps" in names
    assert "achieved_velocity_dps" not in names
    prior = bundle["mppi_motor_bench_bounds"]["invalid_prior_signed_combined_achieved_velocity_dps"]
    assert prior["valid_as_mppi_bound"] is False
    assert prior["example_value"] == pytest.approx(-0.0013)


def test_premount_report_flags_invalid_signed_combined(tmp_path: Path) -> None:
    out = tmp_path / "vel_fix"
    result = run_benchmark_analysis(
        input_root=FIXTURE_ROOT,
        output_dir=out,
        include_dates=["2026-08-26"],
        formats=["png"],
        make_pdf_report=False,
        report_style="pre_mount_motor_performance_benchmark",
    )
    report = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "-0.0013" in report
    assert "invalid" in report.lower()
    assert "Achieved speed magnitude mean" in report
    assert "| Achieved vel. (deg/s) |" not in report
    env = json.loads((out / "tables" / "validated_operating_envelope.json").read_text())
    assert env
    assert all("achieved_velocity_mean_dps" not in row for row in env)
    assert (out / "tables" / "estimated_velocity_samples.csv").is_file()
    bounds = json.loads((out / "derived" / "mppi_motor_bench_bounds.json").read_text())
    mag = next(b for b in bounds["bounds"] if b["name"] == "achieved_speed_magnitude_dps")
    assert mag["available"] is True
    assert mag["mean"] == pytest.approx(2.0, abs=0.08)
    if not result.get("plotting_error"):
        assert (out / "figures" / "commanded_vs_achieved_speed.png").is_file()
    assert "schema v1" in report.lower() or "Schema v1" in report


def test_legacy_blank_timestamps_are_angle_only() -> None:
    records = load_runs(discover_runs(FIXTURE_ROOT, include_dates=["2026-08-27"]))
    bundle = build_analysis_bundle(records)
    trials = bundle["campaign_trials"]
    assert len(trials) == 2
    for trial in trials:
        assert trial["active_error_deg"] is not None
        assert trial["achieved_velocity_magnitude_mean_deg_s"] is None
        assert trial["motion_delay_s"] is None
        assert trial["rise_time_10_90_s"] is None
        assert trial["velocity_quality_flag"] == "unavailable_missing_timestamps"
    mag = next(
        b for b in bundle["mppi_motor_bench_bounds"]["bounds"] if b["name"] == "achieved_speed_magnitude_dps"
    )
    assert mag["available"] is False


def test_analyze_does_not_import_campaign_session() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "acrobat" / "analyze"
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "MotorCAN" not in text
        assert "campaign.session" not in text
        assert "from acrobat.motor" not in text
