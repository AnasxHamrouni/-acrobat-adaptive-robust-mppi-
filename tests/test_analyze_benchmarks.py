"""Offline acrobat-analyze-benchmarks (no CAN)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from acrobat.analyze.discover import discover_runs
from acrobat.analyze.load_prior import load_bundle_from_prior_report
from acrobat.analyze.metrics import (
    build_analysis_bundle,
    post_stop_drift_by_command,
    retained_fraction,
    retained_increment_deg,
)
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
    assert "actuator_characterize" in names
    assert len(runs) >= 10


def test_include_date_filter() -> None:
    runs = discover_runs(FIXTURE_ROOT, include_dates=["2026-08-24"])
    assert runs
    assert all(r.date == "2026-08-24" for r in runs)


def test_include_date_missing_raises() -> None:
    with pytest.raises(FileNotFoundError):
        discover_runs(FIXTURE_ROOT, include_dates=["1999-01-01"])


def test_retained_increment_and_fraction_formulas() -> None:
    retained = retained_increment_deg(0.24, -0.15)
    assert retained == pytest.approx(0.09)
    assert retained_fraction(retained, 0.25) == pytest.approx(0.36)
    retained_neg = retained_increment_deg(-0.49, 0.14)
    assert retained_neg == pytest.approx(-0.35)
    assert retained_fraction(retained_neg, -0.50) == pytest.approx(0.70)
    assert retained_increment_deg(None, 0.1) is None
    assert retained_fraction(0.1, 0.0) is None


def test_post_stop_metrics_match_observed_signs() -> None:
    records = load_runs(discover_runs(FIXTURE_ROOT, include_dates=["2026-08-24"]))
    bundle = build_analysis_bundle(records)
    by_cmd = {row["requested_delta_deg"]: row for row in bundle["post_stop_drift_by_command"]}
    assert by_cmd[0.10]["relaxation_mean_deg"] == pytest.approx(-0.05, abs=1e-6)
    assert by_cmd[-0.10]["relaxation_mean_deg"] == pytest.approx(0.07, abs=1e-6)
    assert by_cmd[0.50]["settled_delta_mean_deg"] == pytest.approx(0.50, abs=1e-6)
    assert by_cmd[-0.50]["relaxation_mean_deg"] == pytest.approx(0.14, abs=1e-6)
    assert by_cmd[0.25]["relaxation_mean_deg"] == pytest.approx(-0.15, abs=1e-6)
    success = {r["requested_delta_deg"]: r for r in bundle["post_stop_drift_successful"]}
    assert success[0.25]["retained_increment_deg"] == pytest.approx(0.09, abs=1e-6)
    assert success[0.25]["retained_fraction_pct"] == 36
    assert success[0.25]["n"] == 1
    assert all(r["n"] == 1 for r in bundle["post_stop_drift_successful"])


def test_encoder_noise_fixture_stats() -> None:
    records = load_runs(discover_runs(FIXTURE_ROOT, include_dates=["2026-08-24"]))
    enc = {r.paths.name: r.summary for r in records if r.experiment == "encoder_noise"}
    assert enc["encoder_noise_110001"]["corrected"]["stdev"] == pytest.approx(0.503)
    assert enc["encoder_noise_110002"]["corrected"]["stdev"] == 0.0


def test_pipeline_writes_high_fidelity_artifacts(tmp_path: Path) -> None:
    out = tmp_path / "report"
    result = run_benchmark_analysis(
        input_root=FIXTURE_ROOT,
        output_dir=out,
        include_dates=["2026-08-23", "2026-08-24"],
        formats=["png", "svg", "pdf"],
        make_pdf_report=True,
        report_style="high_fidelity",
        analysis_command=["acrobat-analyze-benchmarks", "--demo"],
    )
    assert result["run_count"] >= 10
    report = (out / "REPORT.md").read_text(encoding="utf-8")
    assert "Acrobat MS12025 V3 Motor Bench Characterization" in report
    assert "All reported angles are internal motor angles decoded from 0x92" in report
    assert "n=1" in report
    assert "must not be treated as a verified position-hold" in report
    assert "Interpretation for control" in report
    assert "Limitations" in report
    assert (out / "provenance.json").is_file()
    assert (out / "tables" / "post_stop_drift_successful.csv").is_file()
    assert (out / "tables" / "dataset_quality.csv").is_file()
    provenance = json.loads((out / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["can_opened"] is False
    assert provenance["raw_inputs_modified"] is False
    assert provenance["offline"] is True
    assert provenance["analysis_command"] == ["acrobat-analyze-benchmarks", "--demo"]
    assert "git_dirty" in provenance
    assert "package_versions" in provenance
    exclusions = result["exclusions"]
    assert any("Network is down" in str(r.get("reason")) for r in exclusions)
    if result.get("plotting_error"):
        pytest.skip(result["plotting_error"])
    assert (out / "figures" / "fig01_requested_vs_settled.png").is_file()
    assert (out / "figures" / "fig02_relaxation_vs_requested.svg").is_file()
    assert (out / "figures" / "fig03_post_stop_timelines.pdf").is_file()
    assert (out / "figures" / "fig04_encoder_stability.png").is_file()
    assert (out / "Acrobat_MS12025_V3_Motor_Bench_Characterization.pdf").is_file()


def test_from_prior_report_immutable(tmp_path: Path) -> None:
    prior = tmp_path / "prior"
    run_benchmark_analysis(
        input_root=FIXTURE_ROOT,
        output_dir=prior,
        include_dates=["2026-08-24"],
        formats=["png"],
        make_pdf_report=False,
        report_style="high_fidelity",
    )
    marker = prior / "tables" / "post_stop_drift.csv"
    before = marker.read_bytes()
    out = tmp_path / "high_fidelity"
    result = run_benchmark_analysis(
        prior_report_dir=prior,
        output_dir=out,
        formats=["png"],
        make_pdf_report=False,
        report_style="high_fidelity",
    )
    assert marker.read_bytes() == before
    assert result["prior_report_dir"] == str(prior)
    assert (out / "REPORT.md").is_file()
    loaded = load_bundle_from_prior_report(prior)
    assert loaded["live_run_count"] >= 1
    assert loaded["post_stop_drift_successful"]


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

    # Source-level guarantee: analysis modules must not pull MotorCAN / bus APIs.
    root = Path(analyze_pkg.__file__).resolve().parent
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "MotorCAN" not in text
        assert "can.interface" not in text
        assert "from can " not in text
        assert "import can" not in text
        assert "from acrobat.motor" not in text
        assert "import acrobat.motor" not in text

    # Importing analyze alone must not load acrobat.motor in a clean subprocess.
    import subprocess
    import sys

    probe = (
        "import sys; import acrobat.analyze; "
        "raise SystemExit(0 if 'acrobat.motor' not in sys.modules else 1)"
    )
    completed = subprocess.run(
        [sys.executable, "-c", probe],
        check=False,
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parents[1]),
        env={**dict(**{k: v for k, v in __import__('os').environ.items()}), "PYTHONPATH": "src"},
    )
    assert completed.returncode == 0, completed.stderr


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
            "post_stop_relaxation_deg": -0.15,
        },
    ]
    agg = post_stop_drift_by_command(rows)
    assert len(agg) == 1
    assert agg[0]["n"] == 1
    assert agg[0]["relaxation_mean_deg"] == pytest.approx(-0.15)
    assert agg[0]["retained_increment_mean_deg"] == pytest.approx(0.09)
