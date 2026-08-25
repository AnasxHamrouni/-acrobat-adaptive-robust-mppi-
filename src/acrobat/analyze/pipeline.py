"""Orchestrate offline benchmark discovery → tables → plots → reports."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from acrobat.analyze.discover import discover_runs
from acrobat.analyze.load_prior import load_bundle_from_prior_report
from acrobat.analyze.metrics import build_analysis_bundle
from acrobat.analyze.parse import load_runs
from acrobat.analyze.plots import PlottingUnavailableError, render_plots
from acrobat.analyze.provenance import build_provenance, write_provenance
from acrobat.analyze.report import write_markdown_report, write_pdf_report
from acrobat.analyze.premount_report import write_premount_markdown, write_premount_pdf
from acrobat.analyze.tables import write_json, write_tables
from acrobat.analyze.models import RunPaths


def run_benchmark_analysis(
    *,
    input_root: Path | None = None,
    output_dir: Path,
    include_dates: list[str] | None = None,
    formats: Sequence[str] = ("png", "svg", "pdf"),
    include_dry_run: bool = True,
    make_pdf_report: bool = True,
    report_style: str = "high_fidelity",
    prior_report_dir: Path | None = None,
    analysis_command: Sequence[str] | None = None,
) -> dict[str, object]:
    """Analyze existing run folders or a prior report; write derived artifacts.

    Never opens CAN, never modifies files under ``input_root`` or ``prior_report_dir``.
    """

    output_dir = Path(output_dir)
    if output_dir.exists():
        if any(output_dir.iterdir()):
            raise FileExistsError(
                f"Output directory already exists and is not empty: {output_dir}"
            )
    else:
        output_dir.mkdir(parents=True, exist_ok=False)

    formats_norm = [fmt.lower().lstrip(".") for fmt in formats]
    for fmt in formats_norm:
        if fmt not in {"png", "svg", "pdf"}:
            raise ValueError(f"Unsupported figure format {fmt!r}; use png, svg, pdf")
    if report_style not in {
        "high_fidelity",
        "legacy",
        "pre_mount_motor_performance_benchmark",
    }:
        raise ValueError(f"Unsupported report style {report_style!r}")

    run_paths: list[RunPaths] = []
    extra_sources: list[Path] = []
    records_count = 0

    if prior_report_dir is not None:
        prior = Path(prior_report_dir)
        if prior.resolve() == output_dir.resolve():
            raise ValueError("Output directory must differ from --from-prior-report")
        bundle = load_bundle_from_prior_report(prior)
        records_count = int(bundle.get("live_run_count", 0)) + int(
            bundle.get("dry_run_count", 0)
        )
        tables = prior / "tables"
        for name in (
            "analysis_summary.json",
            "post_stop_drift.csv",
            "post_stop_drift_by_command.csv",
            "encoder_noise.csv",
            "actuator_characterize.csv",
            "incremental_position.csv",
            "inventory.csv",
            "health_and_angle.csv",
        ):
            path = tables / name
            if path.is_file():
                extra_sources.append(path)
        prov = prior / "provenance.json"
        if prov.is_file():
            extra_sources.append(prov)
        input_root_resolved: Path | None = None
    else:
        if input_root is None:
            raise ValueError("Either input_root or prior_report_dir is required")
        input_root_resolved = Path(input_root)
        run_paths = discover_runs(input_root_resolved, include_dates=include_dates)
        records = load_runs(run_paths)
        if not include_dry_run:
            records = [r for r in records if not r.dry_run]
        records_count = len(records)
        bundle = build_analysis_bundle(records)

    write_json(output_dir / "analysis_bundle.json", bundle)
    table_paths = write_tables(output_dir, bundle)
    derived_dir = output_dir / "derived"
    derived_dir.mkdir(parents=True, exist_ok=True)
    bounds_path = derived_dir / "mppi_motor_bench_bounds.json"
    write_json(bounds_path, bundle.get("mppi_motor_bench_bounds") or {"available": False})
    table_paths["mppi_motor_bench_bounds"] = bounds_path

    figure_map: dict[str, list[Path]] = {}
    plot_error: str | None = None
    try:
        figure_map = render_plots(
            output_dir, bundle, formats=formats_norm, style=report_style
        )
    except PlottingUnavailableError as exc:
        plot_error = str(exc)

    figure_names = list(figure_map)
    if report_style == "pre_mount_motor_performance_benchmark":
        report_md = write_premount_markdown(output_dir, bundle)
    else:
        report_md = write_markdown_report(
            output_dir,
            bundle,
            figure_names=figure_names,
            formats=formats_norm,
            style=report_style,
        )

    pdf_path = None
    if make_pdf_report and plot_error is None:
        if report_style == "pre_mount_motor_performance_benchmark":
            pdf_path = write_premount_pdf(
                output_dir, bundle, figure_files=figure_map
            )
        else:
            pdf_path = write_pdf_report(
                output_dir,
                bundle,
                figure_files=figure_map,
                style=report_style,
            )

    written: dict[str, Path] = {
        "analysis_bundle": output_dir / "analysis_bundle.json",
        "report_md": report_md,
        **table_paths,
    }
    for name, paths in figure_map.items():
        for path in paths:
            written[f"figure_{name}_{path.suffix.lstrip('.')}"] = path
    if pdf_path is not None:
        written["report_pdf"] = pdf_path

    provenance = build_provenance(
        input_root=input_root_resolved,
        output_dir=output_dir,
        runs=run_paths,
        include_dates=include_dates,
        formats=formats_norm,
        written_artifacts=written,
        analysis_command=analysis_command,
        prior_report_dir=Path(prior_report_dir) if prior_report_dir else None,
        report_style=report_style,
        extra_source_files=extra_sources,
    )
    if plot_error:
        provenance["plotting_error"] = plot_error
    provenance_path = write_provenance(output_dir, provenance)
    written["provenance"] = provenance_path

    # Re-hash provenance into a sidecar index after writing (provenance excludes itself).
    return {
        "input_root": None if input_root_resolved is None else str(input_root_resolved),
        "prior_report_dir": None if prior_report_dir is None else str(prior_report_dir),
        "output_dir": str(output_dir),
        "run_count": records_count,
        "bundle": bundle,
        "artifacts": {key: str(path) for key, path in written.items()},
        "plotting_error": plot_error,
        "exclusions": [
            r for r in (bundle.get("dataset_quality") or []) if r.get("category") == "exclusion"
        ],
    }
