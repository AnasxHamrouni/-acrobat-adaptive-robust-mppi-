"""Markdown and optional multi-page PDF reports."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from acrobat.analyze.metrics import DISCLAIMER
from acrobat.analyze.tables import write_json


def write_markdown_report(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    figure_names: Sequence[str],
    formats: Sequence[str],
) -> Path:
    lines: list[str] = [
        "# Acrobat MS12025 V3 motor benchmark report",
        "",
        f"> {DISCLAIMER}",
        "",
        "## Inventory",
        "",
        f"- Live runs: **{bundle.get('live_run_count', 0)}**",
        f"- Dry-run runs: **{bundle.get('dry_run_count', 0)}**",
        f"- Parse warnings: **{bundle.get('parse_warning_count', 0)}**",
        "",
        "### Counts by experiment",
        "",
    ]
    counts = bundle.get("counts_by_experiment") or {}
    if counts:
        lines.append("| Experiment | N |")
        lines.append("|---|---:|")
        for name, count in sorted(counts.items()):
            lines.append(f"| `{name}` | {count} |")
        lines.append("")
    else:
        lines.append("_No runs discovered._")
        lines.append("")

    lines.extend(
        [
            "## Post-stop drift (internal motor angle)",
            "",
            "Pre-stop settled delta is taken at **+2.0 s** after `0xA8`. "
            "Post-stop relaxation is drift vs that settled angle at **+10 s** after `0x81`.",
            "",
        ]
    )
    by_cmd = bundle.get("post_stop_drift_by_command") or []
    if by_cmd:
        lines.append(
            "| Requested Δ (deg) | N | Settled Δ mean | Move error mean | "
            "Relaxation mean | Abs relaxation mean |"
        )
        lines.append("|---:|---:|---:|---:|---:|---:|")
        for row in by_cmd:
            lines.append(
                "| {requested_delta_deg:+.2f} | {n} | {settled} | {err} | {rel} | {rel_abs} |".format(
                    requested_delta_deg=row["requested_delta_deg"],
                    n=row["n"],
                    settled=_fmt(row.get("settled_delta_mean_deg")),
                    err=_fmt(row.get("move_error_mean_deg")),
                    rel=_fmt(row.get("relaxation_mean_deg")),
                    rel_abs=_fmt(row.get("relaxation_mean_abs_deg")),
                )
            )
        lines.append("")
    else:
        lines.append("_No live post-stop-drift summaries found._")
        lines.append("")

    enc = [r for r in (bundle.get("encoder_noise") or []) if not r.get("dry_run")]
    lines.extend(["## Encoder noise (`0x90`)", ""])
    if enc:
        lines.append("| Run | Samples | Mean | Stdev | Min | Max | Unique |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for row in enc:
            lines.append(
                "| `{run}` | {n} | {mean} | {stdev} | {mn} | {mx} | {u} |".format(
                    run=row.get("run_name"),
                    n=row.get("samples_recorded"),
                    mean=_fmt(row.get("corrected_mean"), 3),
                    stdev=_fmt(row.get("corrected_stdev"), 3),
                    mn=row.get("corrected_min"),
                    mx=row.get("corrected_max"),
                    u=row.get("corrected_unique"),
                )
            )
        lines.append("")
    else:
        lines.append("_No live encoder-noise summaries found._")
        lines.append("")

    lines.extend(["## Figures", ""])
    preferred = "png" if "png" in formats else (formats[0] if formats else "png")
    for name in figure_names:
        rel = f"figures/{name}.{preferred}"
        lines.append(f"### `{name}`")
        lines.append("")
        lines.append(f"![{name}]({rel})")
        lines.append("")

    lines.extend(
        [
            "## Protocol notes",
            "",
            "- Same-ID replies on `0x141` (node 1).",
            "- Multi-turn `0x92`: signed LE `DATA[1:7]`, 0.01 deg/LSB, clockwise positive.",
            "- Incremental motion `0xA8` at 2.0 deg/s; stop `0x81`.",
            "- Supply context: 24 V / 2 A limit (physical; not software-enforced).",
            "",
            "## Artifacts",
            "",
            "- `tables/` — derived CSV/JSON",
            "- `figures/` — plots",
            "- `provenance.json` — source hashes and tool metadata",
            "",
        ]
    )

    path = output_dir / "REPORT.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_pdf_report(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    figure_files: Mapping[str, Sequence[Path]],
) -> Path | None:
    """Build a multi-page PDF from text summary + PNG/SVG figures if matplotlib is present."""

    try:
        import matplotlib

        matplotlib.use("Agg")
        from matplotlib.backends.backend_pdf import PdfPages
        import matplotlib.pyplot as plt
        from matplotlib.image import imread
    except ImportError:
        return None

    pdf_path = output_dir / "motor_benchmark_report.pdf"
    with PdfPages(pdf_path) as pdf:
        fig = plt.figure(figsize=(8.5, 11))
        fig.clf()
        text = [
            "Acrobat MS12025 V3 motor benchmark",
            "",
            DISCLAIMER,
            "",
            f"Live runs: {bundle.get('live_run_count', 0)}",
            f"Dry-run runs: {bundle.get('dry_run_count', 0)}",
            "",
            "Counts:",
        ]
        for name, count in sorted((bundle.get("counts_by_experiment") or {}).items()):
            text.append(f"  - {name}: {count}")
        text.append("")
        text.append("Post-stop drift by command:")
        for row in bundle.get("post_stop_drift_by_command") or []:
            text.append(
                "  {req:+.2f} deg: settled={settled} relax={rel}".format(
                    req=row["requested_delta_deg"],
                    settled=_fmt(row.get("settled_delta_mean_deg")),
                    rel=_fmt(row.get("relaxation_mean_deg")),
                )
            )
        fig.text(0.08, 0.95, "\n".join(text), va="top", family="monospace", fontsize=9)
        pdf.savefig(fig)
        plt.close(fig)

        for name, paths in figure_files.items():
            pngs = [p for p in paths if p.suffix.lower() == ".png" and p.is_file()]
            if not pngs:
                continue
            img = imread(pngs[0])
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.imshow(img)
            ax.axis("off")
            ax.set_title(name.replace("_", " "))
            pdf.savefig(fig)
            plt.close(fig)

    write_json(output_dir / "pdf_report_index.json", {"pdf": str(pdf_path)})
    return pdf_path


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)
