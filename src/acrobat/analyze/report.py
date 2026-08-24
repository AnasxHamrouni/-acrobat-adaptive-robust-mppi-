"""Thesis-quality Markdown and multi-page PDF report generation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from acrobat.analyze.metrics import (
    DISCLAIMER,
    INTERPRETATION_FOR_CONTROL,
    LIMITATIONS_BULLETS,
    REPORT_SUBTITLE,
    REPORT_TITLE,
    SCOPE_STATEMENT,
)
from acrobat.analyze.tables import write_json


def _fmt_deg(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):+.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_num(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def _successful_characterize(bundle: Mapping[str, Any]) -> dict[str, Any] | None:
    for row in bundle.get("actuator_characterize") or []:
        if row.get("ok") is True and int(row.get("completed_steps") or 0) >= 6:
            return row
    return None


def _protocol_table_rows() -> list[list[str]]:
    return [
        ["Angle source", "0x92 multi-turn; signed LE DATA[1:7]; 0.01 deg/LSB; CW +"],
        ["Motion command", "0xA8 incremental; 2.0 deg/s"],
        ["Stop command", "0x81"],
        ["CAN node / reply ID", "0x141 (same-ID replies)"],
        ["Bench supply context", "24 V, 2 A current limit"],
        ["Pre-stop settled metric", "Internal motor angle at 2 s after 0xA8"],
        ["Post-stop relaxation metric", "Angle vs settled, at 10 s after 0x81"],
        ["Measurement scope", "Internal motor angle only"],
    ]


def write_markdown_report(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    figure_names: Sequence[str],
    formats: Sequence[str],
    style: str = "high_fidelity",
) -> Path:
    if style == "high_fidelity":
        return _write_thesis_markdown(output_dir, bundle, formats=formats)
    return _write_legacy_markdown(output_dir, bundle, figure_names=figure_names, formats=formats)


def _write_thesis_markdown(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    formats: Sequence[str],
) -> Path:
    preferred = "png" if "png" in formats else (formats[0] if formats else "png")
    success = bundle.get("post_stop_drift_successful") or []
    enc = [r for r in (bundle.get("encoder_noise") or []) if not r.get("dry_run")]
    char_ok = _successful_characterize(bundle)
    exclusions = [
        r for r in (bundle.get("dataset_quality") or []) if r.get("category") == "exclusion"
    ]

    lines: list[str] = [
        f"# {REPORT_TITLE}",
        "",
        f"*{REPORT_SUBTITLE}*",
        "",
        f"> **Scope.** {SCOPE_STATEMENT}",
        "",
        "## Executive findings",
        "",
        (
            "Active incremental motion reached the requested internal motor-angle "
            "increments within ±0.01 deg at the 2-second pre-stop observation for the "
            "six successful single-run command cases."
        ),
        "",
        (
            "`0x81` was followed by direction-dependent relaxation that was already "
            "present at the first 0.25 s post-stop measurement and remained "
            "approximately stable to 10 seconds in these runs."
        ),
        "",
        (
            "Positive commands relaxed negatively and negative commands relaxed "
            "positively relative to the pre-stop settled position."
        ),
        "",
        (
            "Consequently, `0x81` must not be treated as a verified position-hold "
            "state in subsequent control experiments."
        ),
        "",
        (
            "The stationary encoder readings were stable to 0–0.503 corrected counts "
            "in the two recorded tests."
        ),
        "",
        (
            "These findings are exploratory because every tested drift command has "
            "**n=1**."
        ),
        "",
        "## Scope and method",
        "",
        (
            "This report summarizes offline analysis of timestamped MS12025 V3 bench "
            "runs. Angles are decoded from verified multi-turn `0x92` replies. "
            "Motion used incremental `0xA8` at 2.0 deg/s; stop used `0x81`. "
            "Observed facts are separated from interpretations labeled as "
            "“consistent with” rather than measured physical causes."
        ),
        "",
        "### Table 1. Test protocol and scope",
        "",
        "| Item | Value |",
        "|---|---|",
    ]
    for item, value in _protocol_table_rows():
        lines.append(f"| {item} | {value} |")
    lines.extend(
        [
            "",
            "## Dataset and data quality",
            "",
            (
                f"The analyzed corpus contains **{bundle.get('live_run_count', 0)} live runs**, "
                f"**{bundle.get('dry_run_count', 0)} dry-runs**, and "
                f"**{bundle.get('parse_warning_count', 0)} parser warnings**."
            ),
            "",
            "### Table 3. Dataset quality and exclusions",
            "",
            "| Category | Item | N | Status | Reason |",
            "|---|---|---:|---|---|",
        ]
    )
    for row in bundle.get("dataset_quality") or []:
        lines.append(
            "| {cat} | `{item}` | {n} | {status} | {reason} |".format(
                cat=row.get("category"),
                item=row.get("item"),
                n=row.get("n"),
                status=row.get("status"),
                reason=row.get("reason") or "—",
            )
        )
    if exclusions:
        lines.extend(
            [
                "",
                (
                    "Excluded from primary post-stop figures: aborted or incomplete runs "
                    f"({len(exclusions)} listed above), including the network-down "
                    "post-stop-drift attempt and incomplete characterization sessions."
                ),
            ]
        )

    lines.extend(
        [
            "",
            "## Results",
            "",
            "### Post-stop drift (successful cases only)",
            "",
            (
                "Six successful post-stop-drift command cases were retained for primary "
                "figures and Table 2. Each command magnitude has **n=1**."
            ),
            "",
            "### Table 2. Successful post-stop-drift results",
            "",
            (
                "| Requested (deg) | Settled @ 2 s (deg) | Command error (deg) | "
                "Relaxation @ 10 s (deg) | Retained @ 10 s (deg) | Retained fraction | N |"
            ),
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in success:
        frac = row.get("retained_fraction_pct")
        frac_s = "—" if frac is None else f"{int(frac)}%"
        lines.append(
            "| {req} | {setl} | {err} | {rel} | {ret} | {frac} | {n} |".format(
                req=_fmt_deg(row.get("requested_delta_deg")),
                setl=_fmt_deg(row.get("settled_increment_deg")),
                err=_fmt_deg(row.get("command_error_deg")),
                rel=_fmt_deg(row.get("relaxation_at_10s_deg")),
                ret=_fmt_deg(row.get("retained_increment_deg")),
                frac=frac_s,
                n=row.get("n", 1),
            )
        )
    lines.extend(
        [
            "",
            (
                "Retained increment = settled increment + relaxation. "
                "Retained fraction = retained increment / requested increment. "
                "Values shown to 0.01 deg; fractions to whole percent."
            ),
            "",
            f"![Figure 1](figures/fig01_requested_vs_settled.{preferred})",
            "",
            (
                "**Figure 1.** Requested versus 2-second pre-stop settled increment "
                "(internal motor angle). Dashed line is y=x. Positive and negative "
                "commands are distinguished. Caption note: n=1 per command; one "
                "network-down +0.25° attempt excluded."
            ),
            "",
            f"![Figure 2](figures/fig02_relaxation_vs_requested.{preferred})",
            "",
            (
                "**Figure 2.** Signed 10-second post-stop relaxation versus requested "
                "increment after `0x81`. Caption note: n=1 per command; zero reference shown."
            ),
            "",
            f"![Figure 3](figures/fig03_post_stop_timelines.{preferred})",
            "",
            (
                "**Figure 3.** Post-stop relaxation timeline relative to the pre-stop "
                "settled angle at samples 0.25, 0.5, 1, 2, 5, and 10 s. The first "
                "available measurement is at 0.25 s. Caption note: n=1 per command; "
                "panels separate positive and negative increments."
            ),
            "",
            "### Encoder noise",
            "",
            "### Table 4. Encoder-noise summary",
            "",
            "| Run | Samples | Interval (s) | Mean (counts) | Stdev (counts) | Range | Unique | N |",
            "|---|---:|---:|---:|---:|---|---:|---:|",
        ]
    )
    for row in enc:
        lines.append(
            "| `{run}` | {n} | {dt} | {mean} | {stdev} | {mn}–{mx} | {u} | 1 |".format(
                run=row.get("run_name"),
                n=row.get("samples_recorded"),
                dt=_fmt_num(row.get("interval_s"), 2),
                mean=_fmt_num(row.get("corrected_mean"), 1),
                stdev=_fmt_num(row.get("corrected_stdev"), 3),
                mn=row.get("corrected_min"),
                mx=row.get("corrected_max"),
                u=row.get("corrected_unique"),
            )
        )
    lines.extend(
        [
            "",
            f"![Figure 4](figures/fig04_encoder_stability.{preferred})",
            "",
            (
                "**Figure 4.** Encoder stability for the two recorded tests "
                "(corrected `0x90` counts). Lollipop display includes the zero-stdev "
                "case without a blank categorical bar. Caption note: n=1 run per row."
            ),
            "",
            "### Actuator characterization (context only)",
            "",
        ]
    )
    if char_ok:
        lines.append(
            (
                "One successful six-step bidirectional-repeatability session completed "
                f"(mean absolute command error {_fmt_num(char_ok.get('command_error_mean_abs'), 2)} deg; "
                f"maximum absolute command error {_fmt_num(char_ok.get('command_error_max_abs'), 2)} deg; "
                f"net final angle drift {_fmt_deg(char_ok.get('net_final_angle_drift_deg'), 2)} deg). "
                "This is **not** reported as a repeatability characterization because only "
                "one full run completed. Three additional attempts aborted after an unexpected "
                "`0x81` frame; one attempt was not operator-confirmed."
            )
        )
    else:
        lines.append("No completed six-step characterization run was present in the corpus.")

    lines.extend(
        [
            "",
            "## Interpretation for actuator/control use",
            "",
            f"> **Interpretation for control.** {INTERPRETATION_FOR_CONTROL}",
            "",
            (
                "Observed facts are consistent with a direction-dependent post-stop "
                "relaxation of the internal motor angle after `0x81`. The physical "
                "mechanism was not measured in these tests."
            ),
            "",
            "## Limitations and next experiments",
            "",
            "> **Limitations**",
            ">",
        ]
    )
    for bullet in LIMITATIONS_BULLETS:
        lines.append(f"> - {bullet}")
    lines.extend(
        [
            "",
            (
                "Recommended next experiments (not performed here): repeated trials per "
                "command (n≥5), external shaft/joint reference sensing, load and "
                "temperature logging, and validation of an active-hold command as an "
                "alternative to treating `0x81` as a position hold."
            ),
            "",
            "## Reproducibility note",
            "",
            (
                "This report was generated offline by `acrobat-analyze-benchmarks`. "
                "The tool does not open CAN, does not import a live CAN transport for "
                "analysis, does not modify raw `data/` run folders, and does not require "
                "network access. See `provenance.json` for the analysis command, git "
                "commit/dirty state, source and output hashes, package versions, and "
                "`can_opened: false`."
            ),
            "",
        ]
    )

    path = output_dir / "REPORT.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _write_legacy_markdown(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    figure_names: Sequence[str],
    formats: Sequence[str],
) -> Path:
    lines = [
        f"# {REPORT_TITLE}",
        "",
        f"> {DISCLAIMER}",
        "",
        f"Live runs: {bundle.get('live_run_count', 0)}; "
        f"dry-runs: {bundle.get('dry_run_count', 0)}; "
        f"parse warnings: {bundle.get('parse_warning_count', 0)}.",
        "",
    ]
    preferred = "png" if "png" in formats else (formats[0] if formats else "png")
    for name in figure_names:
        lines.append(f"![{name}](figures/{name}.{preferred})")
        lines.append("")
    path = output_dir / "REPORT.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_pdf_report(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    figure_files: Mapping[str, Sequence[Path]],
    style: str = "high_fidelity",
) -> Path | None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        from matplotlib.backends.backend_pdf import PdfPages
        import matplotlib.pyplot as plt
        from matplotlib.image import imread
    except ImportError:
        return None

    pdf_path = output_dir / "Acrobat_MS12025_V3_Motor_Bench_Characterization.pdf"
    if style != "high_fidelity":
        pdf_path = output_dir / "motor_benchmark_report.pdf"

    with PdfPages(pdf_path) as pdf:
        _pdf_title_page(plt, pdf, bundle)
        _pdf_findings_and_protocol(plt, pdf, bundle)
        _pdf_dataset_and_results_table(plt, pdf, bundle)
        _pdf_embed_figure(
            plt,
            pdf,
            imread,
            figure_files,
            "fig01_requested_vs_settled",
            fallback_keys=("post_stop_settled_vs_requested",),
        )
        _pdf_embed_figure(
            plt,
            pdf,
            imread,
            figure_files,
            "fig02_relaxation_vs_requested",
            fallback_keys=("post_stop_relaxation_vs_requested",),
        )
        _pdf_embed_figure(
            plt,
            pdf,
            imread,
            figure_files,
            "fig03_post_stop_timelines",
            fallback_keys=("post_stop_drift_timelines",),
        )
        _pdf_encoder_and_interpretation(plt, pdf, bundle, figure_files, imread)

    write_json(output_dir / "pdf_report_index.json", {"pdf": str(pdf_path)})
    return pdf_path


def _pdf_title_page(plt, pdf, bundle: Mapping[str, Any]) -> None:
    fig = plt.figure(figsize=(8.5, 11))
    fig.patch.set_facecolor("white")
    fig.text(0.08, 0.88, REPORT_TITLE, fontsize=16, weight="bold", va="top")
    fig.text(0.08, 0.82, REPORT_SUBTITLE, fontsize=11, style="italic", va="top")
    fig.text(
        0.08,
        0.72,
        "Scope\n" + SCOPE_STATEMENT,
        fontsize=10,
        va="top",
        bbox={
            "boxstyle": "round,pad=0.6",
            "facecolor": "#F5F8FB",
            "edgecolor": "#0072B2",
            "linewidth": 1.2,
        },
        wrap=True,
    )
    body = (
        f"Live runs: {bundle.get('live_run_count', 0)}\n"
        f"Dry-runs: {bundle.get('dry_run_count', 0)}\n"
        f"Parser warnings: {bundle.get('parse_warning_count', 0)}\n"
        f"Successful post-stop command cases: "
        f"{len(bundle.get('post_stop_drift_successful') or [])} (n=1 each)\n\n"
        "Offline analysis only. can_opened: false. Raw data not modified."
    )
    fig.text(0.08, 0.48, body, fontsize=10, va="top", family="sans-serif")
    pdf.savefig(fig)
    plt.close(fig)


def _pdf_findings_and_protocol(plt, pdf, bundle: Mapping[str, Any]) -> None:
    fig = plt.figure(figsize=(8.5, 11))
    findings = (
        "1. Executive findings\n\n"
        "• Active incremental motion reached the requested internal motor-angle "
        "increments within ±0.01 deg at the 2-second pre-stop observation for the "
        "six successful single-run command cases.\n\n"
        "• 0x81 was followed by direction-dependent relaxation already present at "
        "the first 0.25 s post-stop measurement and approximately stable to 10 s.\n\n"
        "• Positive commands relaxed negatively and negative commands relaxed "
        "positively relative to the pre-stop settled position.\n\n"
        "• Consequently, 0x81 must not be treated as a verified position-hold state "
        "in subsequent control experiments.\n\n"
        "• Stationary encoder readings were stable to 0–0.503 corrected counts in "
        "the two recorded tests.\n\n"
        "• Findings are exploratory because every tested drift command has n=1.\n\n"
        "2. Scope and method\n\n"
        "Angles: 0x92 signed LE DATA[1:7], 0.01 deg/LSB, CW+. Motion: 0xA8 at "
        "2.0 deg/s. Stop: 0x81. CAN ID: 0x141. Supply context: 24 V / 2 A.\n"
        "Settled metric: 2 s after 0xA8. Relaxation metric: vs settled at 10 s after 0x81."
    )
    fig.text(0.08, 0.95, findings, fontsize=9.5, va="top", wrap=True)
    # Table 1
    ax = fig.add_axes([0.08, 0.08, 0.84, 0.38])
    ax.axis("off")
    ax.set_title("Table 1. Test protocol and scope", loc="left", fontsize=10)
    table = ax.table(
        cellText=_protocol_table_rows(),
        colLabels=["Item", "Value"],
        loc="upper center",
        cellLoc="left",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.scale(1.0, 1.35)
    pdf.savefig(fig)
    plt.close(fig)


def _pdf_dataset_and_results_table(plt, pdf, bundle: Mapping[str, Any]) -> None:
    fig = plt.figure(figsize=(8.5, 11))
    ax1 = fig.add_axes([0.06, 0.55, 0.88, 0.40])
    ax1.axis("off")
    ax1.set_title("Table 3. Dataset quality and exclusions", loc="left", fontsize=10)
    quality = bundle.get("dataset_quality") or []
    qrows = [
        [
            str(r.get("category")),
            str(r.get("item"))[:42],
            str(r.get("n")),
            str(r.get("status")),
            str(r.get("reason") or "—")[:40],
        ]
        for r in quality
    ]
    if qrows:
        table = ax1.table(
            cellText=qrows,
            colLabels=["Category", "Item", "N", "Status", "Reason"],
            loc="upper center",
            cellLoc="left",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(6.5)
        table.scale(1.0, 1.15)

    ax2 = fig.add_axes([0.06, 0.08, 0.88, 0.42])
    ax2.axis("off")
    ax2.set_title(
        "Table 2. Successful post-stop-drift results (n=1 per command)",
        loc="left",
        fontsize=10,
    )
    success = bundle.get("post_stop_drift_successful") or []
    srows = []
    for r in success:
        frac = r.get("retained_fraction_pct")
        srows.append(
            [
                _fmt_deg(r.get("requested_delta_deg")),
                _fmt_deg(r.get("settled_increment_deg")),
                _fmt_deg(r.get("command_error_deg")),
                _fmt_deg(r.get("relaxation_at_10s_deg")),
                _fmt_deg(r.get("retained_increment_deg")),
                "—" if frac is None else f"{int(frac)}%",
            ]
        )
    if srows:
        table2 = ax2.table(
            cellText=srows,
            colLabels=[
                "Requested",
                "Settled 2s",
                "Cmd err",
                "Relax 10s",
                "Retained",
                "Fraction",
            ],
            loc="upper center",
            cellLoc="center",
        )
        table2.auto_set_font_size(False)
        table2.set_fontsize(8)
        table2.scale(1.0, 1.4)
    pdf.savefig(fig)
    plt.close(fig)


def _pdf_embed_figure(plt, pdf, imread, figure_files, key: str, fallback_keys=()) -> None:
    path = _first_png(figure_files, key, *fallback_keys)
    if path is None:
        return
    img = imread(path)
    fig, ax = plt.subplots(figsize=(8.5, 11))
    ax.imshow(img)
    ax.axis("off")
    fig.tight_layout(pad=0.4)
    pdf.savefig(fig)
    plt.close(fig)


def _pdf_encoder_and_interpretation(plt, pdf, bundle, figure_files, imread) -> None:
    # Page with figure 4 if available, else encoder table only
    path = _first_png(figure_files, "fig04_encoder_stability", "encoder_noise_stdev")
    fig = plt.figure(figsize=(8.5, 11))
    if path is not None:
        ax = fig.add_axes([0.06, 0.48, 0.88, 0.46])
        ax.imshow(imread(path))
        ax.axis("off")
    ax2 = fig.add_axes([0.08, 0.28, 0.84, 0.16])
    ax2.axis("off")
    ax2.set_title("Table 4. Encoder-noise summary", loc="left", fontsize=10)
    enc = [r for r in (bundle.get("encoder_noise") or []) if not r.get("dry_run")]
    erows = [
        [
            str(r.get("samples_recorded")),
            _fmt_num(r.get("interval_s"), 2),
            _fmt_num(r.get("corrected_mean"), 1),
            _fmt_num(r.get("corrected_stdev"), 3),
            f"{r.get('corrected_min')}–{r.get('corrected_max')}",
        ]
        for r in enc
    ]
    if erows:
        table = ax2.table(
            cellText=erows,
            colLabels=["N samples", "Interval (s)", "Mean", "Stdev", "Range"],
            loc="upper center",
            cellLoc="center",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1.0, 1.3)

    fig.text(
        0.08,
        0.22,
        "Interpretation for control\n" + INTERPRETATION_FOR_CONTROL,
        fontsize=8.5,
        va="top",
        wrap=True,
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": "#FFF8F0",
            "edgecolor": "#D55E00",
            "linewidth": 1.1,
        },
    )
    lim = "Limitations\n" + "\n".join(f"• {b}" for b in LIMITATIONS_BULLETS)
    fig.text(
        0.08,
        0.08,
        lim,
        fontsize=8.5,
        va="top",
        bbox={
            "boxstyle": "round,pad=0.5",
            "facecolor": "#F7F7F7",
            "edgecolor": "#666666",
            "linewidth": 1.0,
        },
    )
    pdf.savefig(fig)
    plt.close(fig)

    # Final reproducibility page
    fig2 = plt.figure(figsize=(8.5, 11))
    char_ok = _successful_characterize(bundle)
    char_text = (
        "One successful 6-step bidirectional session completed "
        f"(mean/max abs command error {_fmt_num(char_ok.get('command_error_mean_abs'), 2)}/"
        f"{_fmt_num(char_ok.get('command_error_max_abs'), 2)} deg; "
        f"net final drift {_fmt_deg(char_ok.get('net_final_angle_drift_deg'), 2)} deg). "
        "Not a repeatability result (only one full run). Three attempts received unexpected "
        "0x81; one was not operator-confirmed."
        if char_ok
        else "No completed six-step characterization run."
    )
    text = (
        "Actuator characterization (context)\n\n"
        + char_text
        + "\n\nReproducibility note\n\n"
        "Generated offline by acrobat-analyze-benchmarks. No CAN open, no live CAN "
        "transport import for analysis, no mutation of raw data/, no network required. "
        "See provenance.json for analysis command, git commit/dirty state, hashes, "
        "package versions, and can_opened: false."
    )
    fig2.text(0.08, 0.92, text, fontsize=9.5, va="top", wrap=True)
    pdf.savefig(fig2)
    plt.close(fig2)


def _first_png(figure_files: Mapping[str, Sequence[Path]], *keys: str) -> Path | None:
    for key in keys:
        for path in figure_files.get(key) or []:
            if path.suffix.lower() == ".png" and path.is_file():
                return path
        # also accept pdf/svg conversion via png only
    return None
