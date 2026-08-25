"""Offline CLI: derive benchmark tables/plots/reports from existing run folders."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from acrobat.analyze.pipeline import run_benchmark_analysis
from acrobat.cli import configure_logging


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fully offline analysis of Acrobat MS12025 V3 experiment run folders. "
            "Never opens CAN, never modifies raw data, never requires internet. "
            "Results are INTERNAL MOTOR ANGLE only, not output-shaft accuracy."
        )
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Root containing YYYY-MM-DD run folders (default: data, unless --from-prior-report)",
    )
    parser.add_argument(
        "--from-prior-report",
        type=Path,
        default=None,
        help=(
            "Rebuild a high-fidelity report from an existing immutable report's tables/ "
            "(does not mutate that report or raw data/)"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Empty/new directory for derived tables, figures, and reports",
    )
    parser.add_argument(
        "--include-date",
        action="append",
        default=None,
        dest="include_dates",
        help="Limit to YYYY-MM-DD (repeatable). Default: all dates under --input",
    )
    parser.add_argument(
        "--formats",
        nargs="+",
        default=["png", "svg", "pdf"],
        help="Figure formats: png svg pdf (default: png svg pdf)",
    )
    parser.add_argument(
        "--report-style",
        choices=(
            "high_fidelity",
            "high-fidelity",
            "legacy",
            "pre_mount_motor_performance_benchmark",
        ),
        default="high_fidelity",
        help="Report layout style (default: high_fidelity)",
    )
    parser.add_argument(
        "--exclude-dry-run",
        action="store_true",
        help="Omit dry-run sessions from tables and plots",
    )
    parser.add_argument(
        "--no-pdf-report",
        action="store_true",
        help="Skip multi-page PDF report (figures may still include .pdf)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)

    argv_list = list(argv) if argv is not None else list(sys.argv[1:])
    analysis_command = ["acrobat-analyze-benchmarks", *argv_list]

    input_root = args.input
    if args.from_prior_report is None and input_root is None:
        input_root = Path("data")

    report_style = str(args.report_style).replace("-", "_")

    try:
        result = run_benchmark_analysis(
            input_root=input_root,
            output_dir=args.output,
            include_dates=args.include_dates,
            formats=args.formats,
            include_dry_run=not args.exclude_dry_run,
            make_pdf_report=not args.no_pdf_report,
            report_style=report_style,
            prior_report_dir=args.from_prior_report,
            analysis_command=analysis_command,
        )
    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        print(f"analyze-benchmarks failed: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 — surface unexpected errors cleanly
        print(f"analyze-benchmarks aborted: {exc}", file=sys.stderr)
        return 1

    print("Acrobat offline motor benchmark analysis")
    print("  INTERNAL MOTOR ANGLE ONLY — not output-shaft accuracy")
    if result.get("input_root"):
        print(f"  input:  {result['input_root']}")
    if result.get("prior_report_dir"):
        print(f"  prior:  {result['prior_report_dir']}")
    print(f"  output: {result['output_dir']}")
    print(f"  runs:   {result['run_count']}")
    bundle = result["bundle"]
    assert isinstance(bundle, dict)
    print(
        f"  live:   {bundle.get('live_run_count', 0)}  "
        f"dry-run: {bundle.get('dry_run_count', 0)}"
    )
    exclusions = result.get("exclusions") or []
    if exclusions:
        print(f"  exclusions: {len(exclusions)}")
        for row in exclusions:
            print(f"    - {row.get('item')}: {row.get('reason')}")
    if result.get("plotting_error"):
        print(f"  plotting skipped: {result['plotting_error']}", file=sys.stderr)
    artifacts = result["artifacts"]
    assert isinstance(artifacts, dict)
    if "report_md" in artifacts:
        print(f"  report: {artifacts['report_md']}")
    if "report_pdf" in artifacts:
        print(f"  pdf:    {artifacts['report_pdf']}")
    if "provenance" in artifacts:
        print(f"  provenance: {artifacts['provenance']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
