"""Offline pre-mount analysis (no CAN)."""

from __future__ import annotations

import json
from pathlib import Path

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
    payload = json.loads((out / "derived" / "mppi_motor_bench_bounds.json").read_text())
    assert payload["can_opened"] is False
    assert result.get("plotting_error") or (out / "figures").exists()


def test_analyze_does_not_import_campaign_session() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "acrobat" / "analyze"
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "MotorCAN" not in text
        assert "campaign.session" not in text
        assert "from acrobat.motor" not in text
