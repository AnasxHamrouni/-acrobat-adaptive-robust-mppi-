"""Markdown/PDF for pre-mount motor performance benchmark (offline)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from acrobat.campaign import CAMPAIGN_DISCLAIMER
from acrobat.analyze.tables import write_json


def _fmt(value: Any) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, float):
        return f"{value:.4g}"
    return str(value)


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
        "## Velocity estimation and aggregation",
        "",
        "Internal-motor-angle velocity is **directional** (clockwise positive) and "
        "is derived from timestamped internal `0x92` samples using the documented "
        "windowed ordinary-least-squares / local-regression slope. Mixing positive "
        "and negative signed velocities into one combined average **cancels** and "
        "can yield a near-zero number that is not motor speed.",
        "",
        "The prior report's operating-envelope field **Achieved vel. (deg/s) ≈ "
        "-0.0013** is **invalid as a speed-performance metric** and **must not** "
        "be used as an MPPI bound. That figure is a sign-cancelled mix of opposing "
        "directions (and, on some runs, settle/post-stop samples), not achieved "
        "motor velocity.",
        "",
        "This report summarizes speed using:",
        "",
        "- **Achieved speed magnitude** = `mean(|v|)` over the documented active-motion "
        "interval (`phase=motion`) only.",
        "- **Direction-stratified signed means** for positive and negative trials "
        "separately.",
        "- Pre-command, settle, post-stop, and near-zero/no-motion windows are excluded. "
        "If that interval cannot be determined, velocity is reported unavailable "
        "with a quality warning rather than fabricated.",
        "",
        "Achieved speed is estimated from internal motor-angle samples; **not** "
        "output-shaft speed.",
        "",
        "### Raw CSV schema versions",
        "",
        "- **Schema v1** (legacy): some completed live runs wrote `phase=motion` "
        "samples with **blank** `timestamp_monotonic_s` / `timestamp_utc`. Those "
        "runs remain valid for **angle-only** metrics (settled increment, active "
        "error). Time-based velocity, delay, rise, and agility metrics are "
        "`unavailable_missing_timestamps` and must not be fabricated. Do not "
        "modify those raw files.",
        "- **Schema v2** (`raw_schema_version: 2`): every event and `0x92` sample "
        "row has a monotonic clock (`time.monotonic()`) and a timezone-aware UTC "
        "ISO-8601 timestamp. Command-issue time is captured at the `0xA8` send "
        "boundary; `0x81` has a separate stop-issued timestamp. Velocity/delay/"
        "agility metrics are derived when active-motion sampling quality is "
        "sufficient.",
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
    lines.extend(
        [
            "",
            "## Results",
            "",
            "### Validated operating envelope",
            "",
            "Combined rows are **magnitude-based**. Direction rows report signed "
            "velocity for one direction only. A signed combined average is never "
            "shown as achieved motor speed.",
            "",
            "| Row | Amplitude (deg) | Commanded speed (deg/s) | Direction | N | "
            "|error| mean (deg) | Delay mean (s) | "
            "Achieved speed magnitude mean (deg/s) | "
            "Achieved speed magnitude stdev (deg/s) | "
            "Positive achieved velocity mean (deg/s) | "
            "Negative achieved velocity mean (deg/s) | "
            "Speed magnitude tracking error mean (deg/s) | Quality |",
            "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    envelope = bundle.get("validated_operating_envelope") or bundle.get("operating_envelope") or []
    for row in envelope:
        lines.append(
            "| {kind} | {a} | {s} | {dir} | {n} | {e} | {d} | {mag} | {sd} | {p} | {neg} | {err} | {q} |".format(
                kind=_fmt(row.get("row_kind")),
                a=_fmt(row.get("tested_amplitude_deg")),
                s=_fmt(row.get("tested_speed_dps")),
                dir=_fmt(row.get("motion_direction")),
                n=_fmt(row.get("n_velocity_ok") if row.get("n_velocity_ok") is not None else row.get("repetitions")),
                e=_fmt(row.get("active_motion_error_mean_abs_deg")),
                d=_fmt(row.get("delay_mean_s")),
                mag=_fmt(row.get("achieved_speed_magnitude_mean_deg_s")),
                sd=_fmt(row.get("achieved_speed_magnitude_stdev_deg_s")),
                p=_fmt(row.get("positive_achieved_velocity_mean_deg_s")),
                neg=_fmt(row.get("negative_achieved_velocity_mean_deg_s")),
                err=_fmt(row.get("speed_magnitude_tracking_error_mean_deg_s")),
                q=_fmt(row.get("velocity_quality_flag")),
            )
        )
    lines.extend(
        [
            "",
            "## Implications for later elbow motor use in Acrobat",
            "",
            "Use `0xA8` as the tested incremental primitive. After `0x81`, do not "
            "assume a verified hold. Bounds in `derived/mppi_motor_bench_bounds.json` "
            "are preliminary internal-motor-angle ranges only. Signed velocity bounds "
            "are exported **per direction**; speed-magnitude and magnitude "
            "tracking-error bounds replace any invalid combined signed achieved-speed "
            "bound. Do not ingest the prior `-0.0013 deg/s` figure.",
            "",
            "## Limitations",
            "",
            "- internal motor angle only; no output-shaft or elbow-joint reference",
            "- shoulder encoder not yet mounted",
            "- no supply-current or motor-temperature logging",
            "- no calibrated load/torque fixture",
            "- `0x81` is stop, not active hold or braking",
            "- velocity is estimated from timestamped `0x92` samples (schema v2); "
            "schema-v1 timestamp-missing runs stay angle-only",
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
        fig.text(0.08, 0.82, CAMPAIGN_DISCLAIMER, fontsize=9, wrap=True)
        fig.text(
            0.08,
            0.62,
            "Preparatory for robust adaptive MPPI. Not complete elbow-to-shoulder dynamics.",
            fontsize=10,
        )
        fig.text(
            0.08,
            0.48,
            "Velocity is directional. Mixing +/− signed velocities can cancel to near zero "
            "(e.g. prior −0.0013 deg/s). That value is invalid as speed or as an MPPI bound. "
            "This report uses magnitude and direction-stratified 0x92 estimates.",
            fontsize=9,
            wrap=True,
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
