"""Orchestrate offline benchmark discovery → tables → plots → reports."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from acrobat.analyze.discover import discover_runs
from acrobat.analyze.metrics import build_analysis_bundle
from acrobat.analyze.parse import load_runs
from acrobat.analyze.plots import PlottingUnavailableError, render_plots
from acrobat.analyze.provenance import build_provenance, write_provenance
from acrobat.analyze.report import write_markdown_report, write_pdf_report
from acrobat.analyze.tables import write_json, write_tables


def run_benchmark_analysis(
    *,
    input_root: Path,
    output_dir: Path,
    include_dates: list[str] | None = None,
    formats: Sequence[str] = ("png",),
    include_dry_run: bool = True,
    make_pdf_report: bool = True,
) -> dict[str, object]:
    """Analyze existing run folders and write derived artifacts under ``output_dir``.

    Never opens CAN, never modifies files under ``input_root``.
    """

    input_root = Path(input_root)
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

    run_paths = discover_runs(input_root, include_dates=include_dates)
    records = load_runs(run_paths)
    if not include_dry_run:
        records = [r for r in records if not r.dry_run]

    bundle = build_analysis_bundle(records)
    write_json(output_dir / "analysis_bundle.json", bundle)
    table_paths = write_tables(output_dir, bundle)

    figure_map: dict[str, list[Path]] = {}
    plot_error: str | None = None
    try:
        figure_map = render_plots(output_dir, bundle, formats=formats_norm)
    except PlottingUnavailableError as exc:
        plot_error = str(exc)

    figure_names = list(figure_map)
    report_md = write_markdown_report(
        output_dir,
        bundle,
        figure_names=figure_names,
        formats=formats_norm,
    )

    pdf_path = None
    if make_pdf_report and plot_error is None:
        pdf_path = write_pdf_report(output_dir, bundle, figure_files=figure_map)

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
        input_root=input_root,
        output_dir=output_dir,
        runs=run_paths,
        include_dates=include_dates,
        formats=formats_norm,
        written_artifacts=written,
    )
    if plot_error:
        provenance["plotting_error"] = plot_error
    provenance_path = write_provenance(output_dir, provenance)
    written["provenance"] = provenance_path

    return {
        "input_root": str(input_root),
        "output_dir": str(output_dir),
        "run_count": len(records),
        "bundle": bundle,
        "artifacts": {key: str(path) for key, path in written.items()},
        "plotting_error": plot_error,
    }
