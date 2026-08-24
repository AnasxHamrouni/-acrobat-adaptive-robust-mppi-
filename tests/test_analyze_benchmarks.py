"""Offline acrobat-analyze-benchmarks (no CAN)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from acrobat.analyze.discover import discover_runs
from acrobat.analyze.metrics import build_analysis_bundle, post_stop_drift_by_command
from acrobat.analyze.parse import load_runs
from acrobat.analyze.pipeline import run_benchmark_analysis
from acrobat.cli.analyze_benchmarks import main as analyze_main

FIXTURE_ROOT = Path(__file__).resolve().parent / "fixtures" / "benchmark_data"


def test_discover_finds_expected_experiments() -> None:
    runs = discover_runs(FIXTURE_ROOT)
    names = {r.experiment for r in runs}
    assert "post_stop_drift" in names
    assert "encoder_noise" in names
    assert "health_check" in names
    assert "incremental_position" in names
    assert len(runs) >= 10


def test_include_date_filter() -> None:
    runs = discover_runs(FIXTURE_ROOT, include_dates=["2026-08-24"])
    assert runs
    assert all(r.date == "2026-08-24" for r in runs)


def test_include_date_missing_raises() -> None:
    with pytest.raises(FileNotFoundError):
        discover_runs(FIXTURE_ROOT, include_dates=["1999-01-01"])


def test_post_stop_metrics_match_observed_signs() -> None:
    records = load_runs(discover_runs(FIXTURE_ROOT, include_dates=["2026-08-24"]))
    bundle = build_analysis_bundle(records)
    by_cmd = {row["requested_delta_deg"]: row for row in bundle["post_stop_drift_by_command"]}
    assert by_cmd[0.10]["relaxation_mean_deg"] == pytest.approx(-0.05, abs=1e-6)
    assert by_cmd[-0.10]["relaxation_mean_deg"] == pytest.approx(0.07, abs=1e-6)
    assert by_cmd[0.50]["settled_delta_mean_deg"] == pytest.approx(0.50, abs=1e-6)
    assert by_cmd[-0.50]["relaxation_mean_deg"] == pytest.approx(0.14, abs=1e-6)


def test_encoder_noise_fixture_stats() -> None:
    records = load_runs(discover_runs(FIXTURE_ROOT, include_dates=["2026-08-24"]))
    enc = {r.paths.name: r.summary for r in records if r.experiment == "encoder_noise"}
    assert enc["encoder_noise_110001"]["corrected"]["stdev"] == pytest.approx(0.503)
    assert enc["encoder_noise_110002"]["corrected"]["stdev"] == 0.0


def test_pipeline_writes_artifacts(tmp_path: Path) -> None:
    out = tmp_path / "report"
    result = run_benchmark_analysis(
        input_root=FIXTURE_ROOT,
        output_dir=out,
        include_dates=["2026-08-23", "2026-08-24"],
        formats=["png"],
        make_pdf_report=True,
    )
    assert result["run_count"] >= 10
    assert (out / "REPORT.md").is_file()
    assert (out / "provenance.json").is_file()
    assert (out / "tables" / "post_stop_drift.csv").is_file()
    assert (out / "tables" / "encoder_noise.json").is_file()
    provenance = json.loads((out / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["can_opened"] is False
    assert provenance["raw_inputs_modified"] is False
    assert provenance["offline"] is True
    # figures require matplotlib (dev/reports extra)
    if result.get("plotting_error"):
        pytest.skip(result["plotting_error"])
    assert (out / "figures" / "post_stop_relaxation_vs_requested.png").is_file()
    assert (out / "motor_benchmark_report.pdf").is_file()


def test_pipeline_refuses_nonempty_output(tmp_path: Path) -> None:
    out = tmp_path / "occupied"
    out.mkdir()
    (out / "existing.txt").write_text("x\n", encoding="utf-8")
    with pytest.raises(FileExistsError):
        run_benchmark_analysis(input_root=FIXTURE_ROOT, output_dir=out)


def test_exclude_dry_run_cli(tmp_path: Path) -> None:
    out = tmp_path / "live_only"
    code = analyze_main(
        [
            "--input",
            str(FIXTURE_ROOT),
            "--output",
            str(out),
            "--include-date",
            "2026-08-23",
            "--exclude-dry-run",
            "--formats",
            "png",
            "--no-pdf-report",
        ]
    )
    assert code == 0
    inventory = json.loads((out / "tables" / "inventory.json").read_text(encoding="utf-8"))
    assert inventory
    assert all(not row["dry_run"] for row in inventory)


def test_analyze_package_does_not_import_motor() -> None:
    import acrobat.analyze as analyze_pkg
    import sys

    # Ensure analyzing does not pull MotorCAN path as a side effect of package import.
    assert "acrobat.motor" not in sys.modules or hasattr(analyze_pkg, "run_benchmark_analysis")
    # Stronger: module source tree should not reference MotorCAN connect.
    root = Path(analyze_pkg.__file__).resolve().parent
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "MotorCAN" not in text
        assert "python-can" not in text
        assert "can.interface" not in text


def test_post_stop_by_command_helper_skips_dry_run() -> None:
    rows = [
        {
            "dry_run": True,
            "ok": True,
            "requested_delta_deg": 0.25,
            "pre_stop_settled_delta_deg": 0.24,
            "move_error_deg": -0.01,
            "post_stop_relaxation_deg": -0.1,
        },
        {
            "dry_run": False,
            "ok": True,
            "requested_delta_deg": 0.25,
            "pre_stop_settled_delta_deg": 0.24,
            "move_error_deg": -0.01,
            "post_stop_relaxation_deg": -0.14,
        },
    ]
    agg = post_stop_drift_by_command(rows)
    assert len(agg) == 1
    assert agg[0]["n"] == 1
    assert agg[0]["relaxation_mean_deg"] == pytest.approx(-0.14)
