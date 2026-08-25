"""Markdown/PDF for pre-mount motor performance benchmark (offline)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from acrobat.campaign import CAMPAIGN_DISCLAIMER
from acrobat.analyze.tables import write_json


def write_premount_markdown(output_dir: Path, bundle: Mapping[str, Any]) -> Path:
    lines = [
        "# Acrobat Pre-Mount MS12025 V3 Motor Performance Benchmark",
        "",
        f"> **Scope and safety.** {CAMPAIGN_DISCLAIMER}",
        "",
        "These bench tests are preparatory for robust adaptive MPPI: they quantify "
        "motor-side delay, response, speed, reversals, stop uncertainty, and "
        "repeatability. They do not identify the complete underactuated "
        "elbow-to-shoulder dynamics.",
        "",
        "## Test matrix",
        "",
        "| Run | Type | Planned | Completed | Dry-run | OK | Abort |",
        "|---|---|---:|---:|---|---|---|",
    ]
    for row in bundle.get("campaign_inventory") or []:
        lines.append(
            "| `{name}` | {typ} | {p} | {c} | {d} | {ok} | {ab} |".format(
                name=row.get("run_name"),
                typ=row.get("test_type"),
                p=row.get("planned_trials"),
                c=row.get("completed_trials"),
                d=row.get("dry_run"),
                ok=row.get("ok"),
                ab=row.get("abort_reason") or "—",
            )
        )
    lines.extend(["", "### Amplitude × speed × direction coverage", "",
                  "| |A| (deg) | Speed (deg/s) | Direction | N |", "|---:|---:|---|---:|"])
    for row in bundle.get("campaign_coverage") or []:
        lines.append(
            f"| {row.get('amplitude_abs_deg')} | {row.get('speed_dps')} | "
            f"{row.get('direction')} | {row.get('n')} |"
        )
    lines.extend(["", "## Results", "", "### Operating envelope", "",
                  "| Amplitude (deg) | Speed (deg/s) | N | |error| mean (deg) | Delay mean (s) | "
                  "Achieved vel. (deg/s) | Relaxation (deg) |",
                  "|---:|---:|---:|---:|---:|---:|---:|"])
    for row in bundle.get("operating_envelope") or []:
        lines.append(
            "| {a} | {s} | {n} | {e} | {d} | {v} | {r} |".format(
                a=row.get("tested_amplitude_deg"),
                s=row.get("tested_speed_dps"),
                n=row.get("repetitions"),
                e=row.get("active_motion_error_mean_abs_deg"),
                d=row.get("delay_mean_s"),
                v=row.get("achieved_velocity_mean_dps"),
                r=row.get("post_stop_relaxation_mean_deg"),
            )
        )
    lines.extend(
        [
            "",
            "## Implications for later elbow motor use in Acrobat",
            "",
            "Use `0xA8` as the tested incremental primitive. After `0x81`, do not "
            "assume a verified hold. Bounds in `derived/mppi_motor_bench_bounds.json` "
            "are preliminary internal-motor-angle ranges only.",
            "",
            "## Limitations",
            "",
            "- internal motor angle only; no output-shaft or elbow-joint reference",
            "- shoulder encoder not yet mounted",
            "- no supply-current or motor-temperature logging",
            "- no calibrated load/torque fixture",
            "- `0x81` is stop, not active hold or braking",
            "",
            "## Next instrumentation",
            "",
            "- external elbow/output reference",
            "- shoulder encoder after mounting",
            "- supply current",
            "- motor temperature",
            "- calibrated load/torque fixture",
            "",
        ]
    )
    path = output_dir / "REPORT.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_premount_pdf(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    figure_files: Mapping[str, Sequence[Path]],
) -> Path | None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        from matplotlib.backends.backend_pdf import PdfPages
        import matplotlib.pyplot as plt
        from matplotlib.image import imread
    except ImportError:
        return None

    pdf_path = output_dir / "Acrobat_Pre_Mount_Motor_Performance_Benchmark.pdf"
    with PdfPages(pdf_path) as pdf:
        fig = plt.figure(figsize=(8.5, 11))
        fig.text(0.08, 0.9, "Acrobat Pre-Mount Motor Performance Benchmark", fontsize=14, weight="bold")
        fig.text(0.08, 0.7, CAMPAIGN_DISCLAIMER, fontsize=9, wrap=True)
        fig.text(
            0.08,
            0.45,
            "Preparatory for robust adaptive MPPI. Not complete elbow-to-shoulder dynamics.",
            fontsize=10,
        )
        pdf.savefig(fig)
        plt.close(fig)
        for key, paths in figure_files.items():
            pngs = [p for p in paths if p.suffix.lower() == ".png" and p.is_file()]
            if not pngs:
                continue
            fig, ax = plt.subplots(figsize=(8.5, 11))
            ax.imshow(imread(pngs[0]))
            ax.axis("off")
            ax.set_title(key.replace("_", " "))
            pdf.savefig(fig)
            plt.close(fig)
    write_json(output_dir / "pdf_report_index.json", {"pdf": str(pdf_path)})
    _ = bundle
    return pdf_path
