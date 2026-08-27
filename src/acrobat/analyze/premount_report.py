"""Markdown/PDF for pre-mount motor performance benchmark (offline)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from acrobat.campaign import CAMPAIGN_DISCLAIMER
from acrobat.analyze.tables import write_json

_LETTER = (8.5, 11.0)
_BLUE = "#0072B2"
_ORANGE = "#D55E00"


def _fmt(value: Any) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, float):
        return f"{value:.4g}"
    return str(value)


def _fmt_n(value: Any, digits: int = 3) -> str:
    if value is None or value == "":
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{number:.{digits}g}"


def _bound_map(bundle: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    payload = bundle.get("mppi_motor_bench_bounds") or {}
    rows = payload.get("bounds") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if isinstance(row, dict) and row.get("name"):
            out[str(row["name"])] = row
    return out


def _combined_envelope(bundle: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = bundle.get("validated_operating_envelope") or bundle.get("operating_envelope") or []
    return [
        row
        for row in rows
        if isinstance(row, dict) and row.get("row_kind") == "combined_magnitude"
    ]


def premount_executive_findings(bundle: Mapping[str, Any]) -> list[str]:
    """Data-driven findings for later MPPI. Internal motor angle only."""

    inventory = [r for r in (bundle.get("campaign_inventory") or []) if isinstance(r, dict)]
    live = [r for r in inventory if not r.get("dry_run")]
    ok_runs = [r for r in live if r.get("ok") is True]
    planned = sum(int(r.get("planned_trials") or 0) for r in live)
    completed = sum(int(r.get("completed_trials") or 0) for r in live)
    bounds = _bound_map(bundle)
    delay = bounds.get("internal_angle_delay_s") or {}
    mag = bounds.get("achieved_speed_magnitude_dps") or {}
    pos = bounds.get("achieved_velocity_signed_positive_dps") or {}
    neg = bounds.get("achieved_velocity_signed_negative_dps") or {}
    track = bounds.get("speed_magnitude_tracking_error_dps") or {}
    relax = bounds.get("stop_relaxation_deg") or {}
    rev = bounds.get("reversal_delay_s") or {}
    asym = bounds.get("direction_asymmetry_deg") or {}
    aborts = bounds.get("reliability_abort_count") or {}

    findings = [
        (
            f"{len(ok_runs)} of {len(live)} curated live runs completed every planned "
            f"trial ({completed} / {planned} trials). All handbook runs used schema v2 "
            "timestamps. Aborted debug sessions were excluded from this set."
        ),
        (
            f"Command-to-motion delay (first |Δangle| ≥ 0.02° after 0xA8) had mean "
            f"{_fmt_n(delay.get('mean'))} s "
            f"(min {_fmt_n(delay.get('min'))} s, max {_fmt_n(delay.get('max'))} s, "
            f"n={_fmt(delay.get('n'))}). An MPPI prediction horizon should budget at "
            "least the observed maximum delay, not assume instantaneous 0xA8 response."
        ),
        (
            f"Achieved speed magnitude mean(|v|) over active-motion 0x92 windows was "
            f"{_fmt_n(mag.get('mean'))} deg/s "
            f"(range {_fmt_n(mag.get('min'))}–{_fmt_n(mag.get('max'))} deg/s, "
            f"n={_fmt(mag.get('n'))}). Signed means were "
            f"{_fmt_n(pos.get('mean'))} deg/s clockwise and "
            f"{_fmt_n(neg.get('mean'))} deg/s counterclockwise. These must stay "
            "separate; averaging them together is not a speed metric."
        ),
    ]

    undershoot: list[str] = []
    for row in _combined_envelope(bundle):
        commanded = row.get("tested_speed_dps")
        achieved = row.get("achieved_speed_magnitude_mean_deg_s")
        amp = row.get("tested_amplitude_deg")
        if commanded is None or achieved is None:
            continue
        try:
            cmd = float(commanded)
            got = float(achieved)
        except (TypeError, ValueError):
            continue
        if cmd >= 20 and got < 0.85 * cmd:
            undershoot.append(
                f"{_fmt_n(amp, 3)}° @ {_fmt_n(cmd, 3)} deg/s commanded → "
                f"{_fmt_n(got, 3)} deg/s achieved"
            )
    if undershoot:
        findings.append(
            "Commanded speed was not a reliable achieved-speed bound at the high end. "
            "Unloaded internal-angle speed saturated well below 120 deg/s: "
            + "; ".join(undershoot)
            + ". Tight tracking held at 5–10 deg/s on 30–90° travels, and 20 deg/s "
            "was close to commanded on those longer moves. Short 5° steps undershoot "
            "because the motion window is too brief to reach the commanded slope."
        )
    else:
        findings.append(
            f"Speed-magnitude tracking error mean was {_fmt_n(track.get('mean'))} deg/s "
            f"(n={_fmt(track.get('n'))}). Use envelope rows, not a single pooled error, "
            "when setting robust/adaptive speed weights."
        )

    findings.extend(
        [
            (
                f"Direction asymmetry (mean positive minus mean negative active increment "
                f"error) was {_fmt_n(asym.get('mean'))} deg. Treat clockwise and "
                "counterclockwise 0xA8 mapping as mildly biased, not identical."
            ),
            (
                f"Reversal-leg delay mean was {_fmt_n(rev.get('mean'))} s "
                f"(n={_fmt(rev.get('n'))}), similar to start delay. Direction changes "
                "are stacked 0xA8 increments, not a braking reverse."
            ),
            (
                f"Ten seconds after 0x81, internal-angle relaxation ranged "
                f"{_fmt_n(relax.get('min'))} to {_fmt_n(relax.get('max'))} deg "
                f"(mean {_fmt_n(relax.get('mean'))} deg, n={_fmt(relax.get('n'))}). "
                "0x81 is stop/coast, not a hold and not a brake. MPPI must not model "
                "it as clamping the joint."
            ),
            (
                f"Reliability abort count on this curated live set was "
                f"{_fmt(aborts.get('mean') if aborts.get('mean') is not None else aborts.get('max'))}. "
                "That does not include earlier telemetry-loss aborts left in the raw "
                "archive and excluded from handbook bounds."
            ),
            (
                "Pooled active-command error spans tens of degrees because mid-motion "
                "stop trials never finish the requested increment. Completed long "
                "travels (especially 90°) show ~0.01° increment error. Do not use the "
                "pooled min/max active error as a tracking specification."
            ),
        ]
    )
    return findings


def premount_conclusions(bundle: Mapping[str, Any]) -> list[str]:
    del bundle
    return [
        "Use incremental 0xA8 as the motor command primitive for later Acrobat MPPI; "
        "do not switch to undocumented torque, velocity-mode, or absolute-position "
        "opcodes on this bench.",
        "Delay-compensate with the measured 0xA8-to-motion latency (budget the "
        "observed maximum, ~0.11 s on this dataset).",
        "Treat ~20 deg/s as the well-tracked unloaded speed for cost weights. Do not "
        "ingest commanded 50 or 120 deg/s as achieved capability; observed magnitude "
        "saturated near 90–97 deg/s on 90° / 120 deg/s trials.",
        "Keep signed +/− velocity bounds separate. Never reintroduce a combined "
        "signed achieved-speed number (the prior −0.0013 deg/s figure is invalid).",
        "After 0x81, expect small continued motion (order 1° at 10 s), not a clamp. "
        "There is no verified braking performance.",
        "These bounds are unloaded internal-motor-angle priors only. Elbow-to-shoulder "
        "Acrobat dynamics, gearbox/output-shaft kinematics, torque, current, and "
        "thermal derating still require mounted-robot instrumentation.",
    ]


def write_premount_markdown(output_dir: Path, bundle: Mapping[str, Any]) -> Path:
    lines = [
        "# Acrobat Pre-Mount MS12025 V3 Motor Performance Benchmark",
        "",
        "*High-fidelity handbook for later adaptive robust MPPI — internal motor angle only.*",
        "",
        f"> **Scope and safety.** {CAMPAIGN_DISCLAIMER}",
        "",
        "These bench tests quantify motor-side delay, tracking, speed envelope, "
        "reversals, stop/coast uncertainty, and unloaded repeatability. They do **not** "
        "identify complete underactuated elbow-to-shoulder Acrobat dynamics.",
        "",
        "## Executive findings",
        "",
    ]
    for i, item in enumerate(premount_executive_findings(bundle), start=1):
        lines.append(f"{i}. {item}")
        lines.append("")
    lines.extend(
        [
            "## Conclusions for later MPPI",
            "",
        ]
    )
    for item in premount_conclusions(bundle):
        lines.append(f"- {item}")
    lines.extend(
        [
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
            "be used as an MPPI bound.",
            "",
            "This report summarizes speed using:",
            "",
            "- **Achieved speed magnitude** = `mean(|v|)` over the documented active-motion "
            "interval (`phase=motion`) only.",
            "- **Direction-stratified signed means** for positive and negative trials "
            "separately.",
            "- Pre-command, settle, post-stop, and near-zero/no-motion windows are excluded.",
            "",
            "Achieved speed is estimated from internal motor-angle samples; **not** "
            "output-shaft speed.",
            "",
            "## Test matrix",
            "",
            "| Run | Type | Planned | Completed | Dry-run | OK | Abort |",
            "|---|---|---:|---:|---|---|---|",
        ]
    )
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
    lines.extend(
        [
            "",
            "### Amplitude × speed × direction coverage",
            "",
            "| |A| (deg) | Speed (deg/s) | Direction | N |",
            "|---:|---:|---|---:|",
        ]
    )
    for row in bundle.get("campaign_coverage") or []:
        lines.append(
            f"| {row.get('amplitude_abs_deg')} | {row.get('speed_dps')} | "
            f"{row.get('direction')} | {row.get('n')} |"
        )
    lines.extend(
        [
            "",
            "## MPPI motor-bench bounds",
            "",
            "| Bound | Mean | Min | Max | N | Unit |",
            "|---|---:|---:|---:|---:|---|",
        ]
    )
    for name, row in _bound_map(bundle).items():
        lines.append(
            f"| `{name}` | {_fmt_n(row.get('mean'))} | {_fmt_n(row.get('min'))} | "
            f"{_fmt_n(row.get('max'))} | {_fmt(row.get('n'))} | {_fmt(row.get('unit'))} |"
        )
    lines.extend(
        [
            "",
            "## Validated operating envelope (magnitude rows)",
            "",
            "Combined rows report **Achieved speed magnitude mean** (`mean(|v|)` on "
            "`phase=motion`). Direction-stratified signed velocities are in the tables "
            "JSON. A signed combined average is never shown as achieved motor speed.",
            "",
            "### Raw CSV schema versions",
            "",
            "- **Schema v1** (legacy): some completed live runs wrote `phase=motion` "
            "samples with **blank** `timestamp_monotonic_s` / `timestamp_utc`. Those "
            "runs remain valid for **angle-only** metrics. Time-based velocity and "
            "delay are `unavailable_missing_timestamps` and must not be fabricated.",
            "- **Schema v2**: every event and `0x92` sample row has monotonic and UTC "
            "timestamps.",
            "",
            "| Amplitude (deg) | Commanded (deg/s) | N | |error| mean (deg) | "
            "Delay mean (s) | Achieved |v| mean (deg/s) | Tracking error mean (deg/s) |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in _combined_envelope(bundle):
        lines.append(
            "| {a} | {s} | {n} | {e} | {d} | {mag} | {err} |".format(
                a=_fmt(row.get("tested_amplitude_deg")),
                s=_fmt(row.get("tested_speed_dps")),
                n=_fmt(
                    row.get("n_velocity_ok")
                    if row.get("n_velocity_ok") is not None
                    else row.get("repetitions")
                ),
                e=_fmt(row.get("active_motion_error_mean_abs_deg")),
                d=_fmt(row.get("delay_mean_s")),
                mag=_fmt(row.get("achieved_speed_magnitude_mean_deg_s")),
                err=_fmt(row.get("speed_magnitude_tracking_error_mean_deg_s")),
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
            "- velocity is estimated from timestamped `0x92` samples (schema v2)",
            "- handbook excludes aborted debug runs; those remain in the Pi `data/` archive",
            "",
            "## Next instrumentation",
            "",
            "- external elbow/output reference",
            "- shoulder encoder after mounting",
            "- supply current and motor temperature",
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
        _page_title(plt, pdf, bundle)
        _page_findings(plt, pdf, bundle)
        _page_conclusions_protocol(plt, pdf)
        _page_inventory(plt, pdf, bundle)
        _page_bounds(plt, pdf, bundle)
        _page_envelope(plt, pdf, bundle)
        for key, caption in (
            ("commanded_vs_achieved_speed", "Commanded vs achieved speed (internal motor angle)"),
            ("fig02_acceleration_proxy", "Acceleration proxy from 0x92 slope (estimated)"),
            ("fig03_direction_asymmetry", "Direction asymmetry (clockwise vs counterclockwise)"),
            ("fig04_reversal_closure_drift", "Reversal closure / drift"),
            ("fig05_stop_relaxation", "Relaxation 10 s after 0x81 (stop/coast, not a hold)"),
            ("fig06_endurance_cycles", "Unloaded endurance cycles"),
        ):
            _page_figure(plt, pdf, imread, figure_files, key, caption)
        _page_limitations(plt, pdf)
    write_json(output_dir / "pdf_report_index.json", {"pdf": str(pdf_path), "style": "high_fidelity"})
    return pdf_path


def _new_page(plt):
    fig = plt.figure(figsize=_LETTER)
    fig.patch.set_facecolor("white")
    return fig


def _page_title(plt, pdf, bundle: Mapping[str, Any]) -> None:
    fig = _new_page(plt)
    fig.text(0.08, 0.90, "Acrobat", fontsize=12, color=_BLUE, weight="bold", va="top")
    fig.text(
        0.08,
        0.84,
        "MS12025 V3 Pre-Mount Motor\nPerformance Handbook",
        fontsize=20,
        weight="bold",
        va="top",
    )
    fig.text(
        0.08,
        0.70,
        "High-fidelity characterization for later adaptive robust MPPI",
        fontsize=12,
        style="italic",
        va="top",
        color="#333333",
    )
    fig.text(
        0.08,
        0.60,
        CAMPAIGN_DISCLAIMER,
        fontsize=9.5,
        va="top",
        wrap=True,
        bbox={
            "boxstyle": "round,pad=0.7",
            "facecolor": "#F5F8FB",
            "edgecolor": _BLUE,
            "linewidth": 1.2,
        },
    )
    inventory = [r for r in (bundle.get("campaign_inventory") or []) if isinstance(r, dict)]
    live = [r for r in inventory if not r.get("dry_run")]
    body = (
        f"Live handbook runs: {len(live)}\n"
        f"Dry-runs included: {bundle.get('dry_run_count', 0)}\n"
        f"Parser warnings: {bundle.get('parse_warning_count', 0)}\n"
        "Offline analysis only. can_opened: false. Raw data/ not modified.\n"
        "Verified live TX: 0x92, 0xA8, 0x81. Angle source: 0x92, 0.01 deg/LSB, CW+."
    )
    fig.text(0.08, 0.36, body, fontsize=10.5, va="top", family="sans-serif")
    fig.text(
        0.08,
        0.12,
        "Do not use the prior combined signed speed ≈ −0.0013 deg/s as an MPPI bound.",
        fontsize=9,
        va="top",
        color=_ORANGE,
        weight="bold",
    )
    pdf.savefig(fig, dpi=300)
    plt.close(fig)


def _page_findings(plt, pdf, bundle: Mapping[str, Any]) -> None:
    fig = _new_page(plt)
    fig.text(0.08, 0.94, "1. Executive findings", fontsize=14, weight="bold", va="top")
    y = 0.88
    for i, item in enumerate(premount_executive_findings(bundle), start=1):
        wrapped = _wrap(item, 92)
        block = f"{i}. {wrapped}"
        fig.text(0.08, y, block, fontsize=8.6, va="top", wrap=True)
        y -= 0.018 * (wrapped.count("\n") + 3)
        if y < 0.08:
            break
    pdf.savefig(fig, dpi=300)
    plt.close(fig)


def _page_conclusions_protocol(plt, pdf) -> None:
    fig = _new_page(plt)
    fig.text(0.08, 0.94, "2. Conclusions for later MPPI", fontsize=14, weight="bold", va="top")
    y = 0.88
    for item in premount_conclusions({}):
        fig.text(0.10, y, "•  " + _wrap(item, 88), fontsize=9.2, va="top")
        y -= 0.018 * (_wrap(item, 88).count("\n") + 2.4)
    fig.text(0.08, 0.42, "3. Test protocol", fontsize=14, weight="bold", va="top")
    ax = fig.add_axes([0.08, 0.08, 0.84, 0.30])
    ax.axis("off")
    table = ax.table(
        cellText=[
            ["Angle source", "0x92 multi-turn; signed LE DATA[1:7]; 0.01 deg/LSB; CW+"],
            ["Motion command", "0xA8 incremental position (not torque / velocity mode)"],
            ["Stop command", "0x81 stop/coast — not hold, not braking"],
            ["CAN node / reply ID", "0x141 (same-ID replies)"],
            ["Bench supply", "24 V, typically 2 A current limit (physical, not software)"],
            ["Velocity", "Windowed OLS slope of timestamped 0x92, phase=motion only"],
            ["Delay metric", "First |Δangle| ≥ 0.02° after 0xA8"],
            ["Relaxation metric", "Angle at +10 s after 0x81 minus pre-stop settled"],
        ],
        colLabels=["Item", "Value"],
        loc="upper center",
        cellLoc="left",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.scale(1.0, 1.45)
    pdf.savefig(fig, dpi=300)
    plt.close(fig)


def _page_inventory(plt, pdf, bundle: Mapping[str, Any]) -> None:
    fig = _new_page(plt)
    fig.text(0.08, 0.94, "4. Handbook live-run matrix", fontsize=14, weight="bold", va="top")
    ax = fig.add_axes([0.06, 0.12, 0.88, 0.78])
    ax.axis("off")
    rows = []
    for row in bundle.get("campaign_inventory") or []:
        rows.append(
            [
                str(row.get("run_name") or "")[:36],
                str(row.get("test_type") or "")[:28],
                str(row.get("completed_trials")),
                str(row.get("planned_trials")),
                "yes" if row.get("ok") else "no",
            ]
        )
    if rows:
        table = ax.table(
            cellText=rows,
            colLabels=["Run", "Type", "Done", "Planned", "OK"],
            loc="upper center",
            cellLoc="left",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(7.5)
        table.scale(1.0, 1.55)
    pdf.savefig(fig, dpi=300)
    plt.close(fig)


def _page_bounds(plt, pdf, bundle: Mapping[str, Any]) -> None:
    fig = _new_page(plt)
    fig.text(0.08, 0.94, "5. MPPI motor-bench bounds", fontsize=14, weight="bold", va="top")
    fig.text(
        0.08,
        0.90,
        "Preliminary internal-motor-angle ranges. Not torque, thermal, current, or output-shaft.",
        fontsize=9,
        va="top",
        color="#444444",
    )
    ax = fig.add_axes([0.06, 0.10, 0.88, 0.76])
    ax.axis("off")
    rows = []
    for name, row in _bound_map(bundle).items():
        rows.append(
            [
                name,
                _fmt_n(row.get("mean")),
                _fmt_n(row.get("min")),
                _fmt_n(row.get("max")),
                str(row.get("n") or "—"),
                str(row.get("unit") or ""),
            ]
        )
    if rows:
        table = ax.table(
            cellText=rows,
            colLabels=["Bound", "Mean", "Min", "Max", "N", "Unit"],
            loc="upper center",
            cellLoc="left",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(7.2)
        table.scale(1.0, 1.45)
    pdf.savefig(fig, dpi=300)
    plt.close(fig)


def _page_envelope(plt, pdf, bundle: Mapping[str, Any]) -> None:
    fig = _new_page(plt)
    fig.text(
        0.08,
        0.94,
        "6. Operating envelope (combined magnitude)",
        fontsize=14,
        weight="bold",
        va="top",
    )
    fig.text(
        0.08,
        0.90,
        "Achieved |v| is mean(|v|) on phase=motion. High commanded speeds that are not reached are still listed.",
        fontsize=8.5,
        va="top",
        color="#444444",
    )
    ax = fig.add_axes([0.04, 0.08, 0.92, 0.78])
    ax.axis("off")
    rows = []
    for row in _combined_envelope(bundle):
        rows.append(
            [
                _fmt_n(row.get("tested_amplitude_deg"), 3),
                _fmt_n(row.get("tested_speed_dps"), 3),
                str(
                    row.get("n_velocity_ok")
                    if row.get("n_velocity_ok") is not None
                    else row.get("repetitions")
                    or "—"
                ),
                _fmt_n(row.get("delay_mean_s")),
                _fmt_n(row.get("achieved_speed_magnitude_mean_deg_s")),
                _fmt_n(row.get("speed_magnitude_tracking_error_mean_deg_s")),
                _fmt_n(row.get("active_motion_error_mean_abs_deg")),
            ]
        )
    if rows:
        table = ax.table(
            cellText=rows,
            colLabels=[
                "Amp",
                "Cmd",
                "N",
                "Delay s",
                "|v| mean",
                "Track err",
                "|err| deg",
            ],
            loc="upper center",
            cellLoc="center",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(7)
        table.scale(1.0, 1.28)
    pdf.savefig(fig, dpi=300)
    plt.close(fig)


def _page_figure(plt, pdf, imread, figure_files, key: str, caption: str) -> None:
    pngs = [
        path
        for path in (figure_files.get(key) or [])
        if path.suffix.lower() == ".png" and path.is_file()
    ]
    if not pngs:
        return
    fig = _new_page(plt)
    fig.text(0.08, 0.95, caption, fontsize=11, weight="bold", va="top")
    ax = fig.add_axes([0.06, 0.12, 0.88, 0.78])
    ax.imshow(imread(pngs[0]))
    ax.axis("off")
    fig.text(
        0.08,
        0.07,
        "Internal motor angle from 0x92. Not output-shaft or Acrobat joint motion.",
        fontsize=8,
        color="#555555",
        va="top",
    )
    pdf.savefig(fig, dpi=300)
    plt.close(fig)


def _page_limitations(plt, pdf) -> None:
    fig = _new_page(plt)
    fig.text(0.08, 0.94, "7. Limitations and next instrumentation", fontsize=14, weight="bold", va="top")
    lim = (
        "Limitations\n\n"
        "• Internal motor angle only; no output-shaft or elbow-joint reference.\n"
        "• Shoulder encoder not yet mounted; no full Acrobat plant ID.\n"
        "• No supply-current, motor-temperature, or calibrated torque fixture.\n"
        "• 0x81 is stop/coast, not active hold or braking.\n"
        "• Acceleration proxy is a finite-difference of 0x92 velocity, not IMU.\n"
        "• Handbook uses curated successful live runs; aborted debug folders remain off-report.\n\n"
        "Next instrumentation\n\n"
        "• External elbow / output-shaft reference after mounting.\n"
        "• Shoulder encoder and link-side inertial parameters.\n"
        "• Supply current and validated temperature.\n"
        "• Calibrated load / torque fixture if torque-mode work is ever required."
    )
    fig.text(
        0.08,
        0.86,
        lim,
        fontsize=10,
        va="top",
        bbox={
            "boxstyle": "round,pad=0.7",
            "facecolor": "#F7F7F7",
            "edgecolor": "#666666",
            "linewidth": 1.0,
        },
    )
    fig.text(
        0.08,
        0.18,
        "Reproducibility: acrobat-analyze-benchmarks, can_opened false, "
        "see provenance.json. This PDF is regenerated offline from the immutable "
        "handbook tables; raw data/ is not rewritten.",
        fontsize=8.5,
        va="top",
        wrap=True,
    )
    pdf.savefig(fig, dpi=300)
    plt.close(fig)


def _wrap(text: str, width: int) -> str:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if len(trial) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return "\n".join(lines)
