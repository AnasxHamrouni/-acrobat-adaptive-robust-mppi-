"""Publication-quality offline plots (matplotlib optional)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

# Accessible blue / orange (Wong-inspired) for positive vs negative motion.
COLOR_POS = "#0072B2"
COLOR_NEG = "#D55E00"
COLOR_REF = "#666666"
COLOR_MARK = "#009E73"


class PlottingUnavailableError(RuntimeError):
    """Raised when matplotlib is not installed."""


def _pyplot():
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import rcParams

        rcParams.update(
            {
                "font.size": 10,
                "axes.titlesize": 11,
                "axes.labelsize": 10,
                "legend.fontsize": 8,
                "xtick.labelsize": 9,
                "ytick.labelsize": 9,
                "figure.dpi": 150,
                "savefig.dpi": 300,
                "axes.spines.top": False,
                "axes.spines.right": False,
            }
        )
    except ImportError as exc:
        raise PlottingUnavailableError(
            "matplotlib is required for plots. Install with: pip install 'acrobat-bench[reports]'"
        ) from exc
    return plt


def _successful_post_stop(bundle: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for row in bundle.get("post_stop_drift") or []:
        if row.get("dry_run") or row.get("ok") is not True:
            continue
        if row.get("requested_delta_deg") is None:
            continue
        if row.get("pre_stop_settled_delta_deg") is None:
            continue
        rows.append(row)
    return rows


def render_plots(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    formats: Sequence[str],
    style: str = "high_fidelity",
) -> dict[str, list[Path]]:
    """Write numbered thesis figures under ``output_dir/figures/``."""

    plt = _pyplot()
    figures = output_dir / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    written: dict[str, list[Path]] = {}

    if style == "high_fidelity":
        specs = [
            ("fig01_requested_vs_settled", _fig1_requested_vs_settled),
            ("fig02_relaxation_vs_requested", _fig2_relaxation_vs_requested),
            ("fig03_post_stop_timelines", _fig3_post_stop_timelines),
            ("fig04_encoder_stability", _fig4_encoder_stability),
        ]
    elif style == "pre_mount_motor_performance_benchmark":
        specs = [
            ("commanded_vs_achieved_speed", _fig_speed_cmd_vs_achieved),
            ("fig02_acceleration_proxy", _fig_accel_proxy),
            ("fig03_direction_asymmetry", _fig_direction_asymmetry),
            ("fig04_reversal_closure_drift", _fig_reversal_drift),
            ("fig05_stop_relaxation", _fig_stop_relaxation),
            ("fig06_endurance_cycles", _fig_endurance),
        ]
    else:
        specs = [
            ("post_stop_settled_vs_requested", _fig1_requested_vs_settled),
            ("post_stop_relaxation_vs_requested", _fig2_relaxation_vs_requested),
            ("post_stop_drift_timelines", _fig3_post_stop_timelines),
            ("encoder_noise_stdev", _fig4_encoder_stability),
            ("inventory_counts", _fig_inventory_counts),
        ]

    for name, builder in specs:
        fig = builder(plt, bundle)
        if fig is None:
            continue
        paths: list[Path] = []
        for fmt in formats:
            out = figures / f"{name}.{fmt}"
            save_kwargs: dict[str, Any] = {"bbox_inches": "tight"}
            if fmt.lower() == "png":
                save_kwargs["dpi"] = 300
            fig.savefig(out, **save_kwargs)
            paths.append(out)
        plt.close(fig)
        written[name] = paths
    return written


def _fig1_requested_vs_settled(plt, bundle: Mapping[str, Any]):
    rows = _successful_post_stop(bundle)
    if not rows:
        return None
    pos = [r for r in rows if float(r["requested_delta_deg"]) > 0]
    neg = [r for r in rows if float(r["requested_delta_deg"]) < 0]
    fig, ax = plt.subplots(figsize=(5.8, 4.6))
    lim = max(
        abs(float(r["requested_delta_deg"])) for r in rows
    )
    lim = max(lim, max(abs(float(r["pre_stop_settled_delta_deg"])) for r in rows)) * 1.2
    ax.plot([-lim, lim], [-lim, lim], color=COLOR_REF, linestyle="--", linewidth=1.0, label="y = x")
    if pos:
        ax.scatter(
            [float(r["requested_delta_deg"]) for r in pos],
            [float(r["pre_stop_settled_delta_deg"]) for r in pos],
            color=COLOR_POS,
            s=55,
            zorder=3,
            label="Positive increment",
        )
    if neg:
        ax.scatter(
            [float(r["requested_delta_deg"]) for r in neg],
            [float(r["pre_stop_settled_delta_deg"]) for r in neg],
            color=COLOR_NEG,
            s=55,
            marker="s",
            zorder=3,
            label="Negative increment",
        )
    ax.set_xlabel("Requested increment (deg)")
    ax.set_ylabel("Settled increment at 2 s after 0xA8 (deg)")
    ax.set_title("Figure 1. Requested versus 2-second pre-stop settled increment")
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, loc="upper left")
    ax.text(
        0.02,
        0.02,
        "n=1 per command; internal motor angle",
        transform=ax.transAxes,
        fontsize=8,
        color=COLOR_REF,
        va="bottom",
    )
    return fig


def _fig2_relaxation_vs_requested(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in _successful_post_stop(bundle)
        if r.get("post_stop_relaxation_deg") is not None
    ]
    if not rows:
        return None
    pos = [r for r in rows if float(r["requested_delta_deg"]) > 0]
    neg = [r for r in rows if float(r["requested_delta_deg"]) < 0]
    fig, ax = plt.subplots(figsize=(5.8, 4.6))
    ax.axhline(0.0, color=COLOR_REF, linestyle="--", linewidth=1.0)
    if pos:
        ax.scatter(
            [float(r["requested_delta_deg"]) for r in pos],
            [float(r["post_stop_relaxation_deg"]) for r in pos],
            color=COLOR_POS,
            s=55,
            zorder=3,
            label="Positive increment",
        )
    if neg:
        ax.scatter(
            [float(r["requested_delta_deg"]) for r in neg],
            [float(r["post_stop_relaxation_deg"]) for r in neg],
            color=COLOR_NEG,
            s=55,
            marker="s",
            zorder=3,
            label="Negative increment",
        )
    ax.set_xlabel("Requested increment (deg)")
    ax.set_ylabel("Relaxation at 10 s after 0x81 (deg)")
    ax.set_title("Figure 2. Signed 10-second post-stop relaxation versus requested increment")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, loc="best")
    ax.text(
        0.02,
        0.02,
        "0x81 issued after pre-stop measurement; n=1 per command",
        transform=ax.transAxes,
        fontsize=8,
        color=COLOR_REF,
        va="bottom",
    )
    return fig


def _timeline_series(row: dict[str, Any]) -> list[tuple[float, float]]:
    series: list[tuple[float, float]] = []
    for key, value in row.items():
        if not str(key).startswith("drift_vs_pre_stop_t") or value is None:
            continue
        token = str(key).removeprefix("drift_vs_pre_stop_t").removesuffix("_deg")
        try:
            series.append((float(token), float(value)))
        except ValueError:
            continue
    series.sort()
    return series


def _fig3_post_stop_timelines(plt, bundle: Mapping[str, Any]):
    rows = [r for r in _successful_post_stop(bundle) if _timeline_series(r)]
    if not rows:
        return None
    pos = [r for r in rows if float(r["requested_delta_deg"]) > 0]
    neg = [r for r in rows if float(r["requested_delta_deg"]) < 0]
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.2), sharey=True)
    panels = (
        (axes[0], pos, COLOR_POS, "Positive increments"),
        (axes[1], neg, COLOR_NEG, "Negative increments"),
    )
    for ax, group, color, title in panels:
        ax.axhline(0.0, color=COLOR_REF, linestyle="--", linewidth=1.0)
        ax.axvline(0.25, color=COLOR_MARK, linestyle=":", linewidth=1.0, alpha=0.8)
        for row in sorted(group, key=lambda r: float(r["requested_delta_deg"])):
            series = _timeline_series(row)
            xs = [p[0] for p in series]
            ys = [p[1] for p in series]
            label = f"{float(row['requested_delta_deg']):+.2f}° (n=1)"
            ax.plot(xs, ys, marker="o", color=color, linewidth=1.4, markersize=4.5, label=label)
        ax.set_title(title)
        ax.set_xlabel("Time after 0x81 (s)")
        ax.grid(True, alpha=0.25)
        ax.legend(frameon=False, fontsize=7)
        ax.text(
            0.25,
            0.98,
            "first sample 0.25 s",
            transform=ax.get_xaxis_transform(),
            fontsize=7,
            color=COLOR_MARK,
            ha="left",
            va="top",
        )
    axes[0].set_ylabel("Drift vs pre-stop settled angle (deg)")
    fig.suptitle(
        "Figure 3. Post-stop relaxation timeline relative to pre-stop settled angle",
        fontsize=11,
        y=1.02,
    )
    fig.tight_layout()
    return fig


def _fig4_encoder_stability(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in (bundle.get("encoder_noise") or [])
        if not r.get("dry_run") and r.get("corrected_stdev") is not None
    ]
    if not rows:
        return None
    fig, axes = plt.subplots(
        1, 2, figsize=(8.4, 3.8), gridspec_kw={"width_ratios": [1.15, 1.0]}
    )
    ax = axes[0]
    y_pos = list(range(len(rows)))
    stdevs = [float(r["corrected_stdev"]) for r in rows]
    labels = []
    for r in rows:
        n = r.get("samples_recorded") or r.get("samples_requested")
        interval = r.get("interval_s")
        labels.append(f"n={n}, Δt={interval}s")
    ax.hlines(y_pos, 0, stdevs, color=COLOR_POS, linewidth=2.0)
    ax.plot(stdevs, y_pos, "o", color=COLOR_POS, markersize=8)
    for y, s in zip(y_pos, stdevs):
        ax.text(s + max(stdevs + [0.05]) * 0.03, y, f"{s:.3f}", va="center", fontsize=8)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Corrected encoder standard deviation (counts)")
    ax.set_xlim(left=0)
    ax.set_title("Standard deviation (lollipop)")
    ax.grid(True, axis="x", alpha=0.25)

    ax2 = axes[1]
    ax2.axis("off")
    table_data = []
    for r in rows:
        table_data.append(
            [
                str(r.get("samples_recorded")),
                f"{float(r.get('interval_s')):.2f}",
                f"{float(r['corrected_mean']):.1f}",
                f"{float(r['corrected_stdev']):.3f}",
                f"{int(r['corrected_min'])}–{int(r['corrected_max'])}",
            ]
        )
    table = ax2.table(
        cellText=table_data,
        colLabels=["N", "Interval (s)", "Mean", "Stdev", "Range"],
        loc="center",
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.scale(1.15, 1.35)
    ax2.set_title("Discrete count summary", pad=12)

    fig.suptitle(
        "Figure 4. Encoder stability (corrected 0x90 counts; two runs)",
        fontsize=11,
        y=1.03,
    )
    fig.tight_layout()
    return fig


def _fig_inventory_counts(plt, bundle: Mapping[str, Any]):
    counts = bundle.get("counts_by_experiment") or {}
    if not counts:
        return None
    names = sorted(counts)
    values = [counts[n] for n in names]
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    ax.bar(names, values, color="#455a64")
    ax.set_ylabel("Run count")
    ax.set_title("Discovered experiment runs")
    ax.tick_params(axis="x", rotation=25)
    ax.grid(True, axis="y", alpha=0.3)
    return fig


def _campaign_trials(bundle: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [r for r in (bundle.get("campaign_trials") or []) if isinstance(r, dict)]


def _fig_speed_cmd_vs_achieved(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in _campaign_trials(bundle)
        if r.get("command_speed_dps") is not None
        and r.get("achieved_velocity_magnitude_mean_deg_s") is not None
        and r.get("velocity_quality_flag") == "ok"
    ]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(6.4, 5.0))
    pos = [r for r in rows if r.get("motion_direction") == "positive"]
    neg = [r for r in rows if r.get("motion_direction") == "negative"]
    if pos:
        ax.scatter(
            [abs(float(r["command_speed_dps"])) for r in pos],
            [float(r["achieved_velocity_magnitude_mean_deg_s"]) for r in pos],
            color=COLOR_POS,
            marker="o",
            s=48,
            label=f"Positive (n={len(pos)})",
            zorder=3,
        )
    if neg:
        ax.scatter(
            [abs(float(r["command_speed_dps"])) for r in neg],
            [float(r["achieved_velocity_magnitude_mean_deg_s"]) for r in neg],
            color=COLOR_NEG,
            marker="s",
            s=48,
            label=f"Negative (n={len(neg)})",
            zorder=3,
        )
    xs = [abs(float(r["command_speed_dps"])) for r in rows]
    ys = [float(r["achieved_velocity_magnitude_mean_deg_s"]) for r in rows]
    lim = max(xs + ys + [0.0]) * 1.15
    if lim <= 0:
        lim = 1.0
    ax.plot([0.0, lim], [0.0, lim], color=COLOR_REF, linestyle="--", linewidth=1.0, label="y = x")
    ax.set_xlim(0.0, lim)
    ax.set_ylim(0.0, lim)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("Commanded speed magnitude (deg/s)")
    ax.set_ylabel("Achieved speed magnitude from internal 0x92 (deg/s)")
    ax.set_title("Commanded versus achieved speed (internal motor angle)")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, loc="upper left")
    caption = (
        "Achieved speed is estimated from internal motor-angle samples; not output-shaft speed.\n"
        f"n={len(rows)} trials. Aggregation: mean(|v|) over documented active-motion "
        "(phase=motion) 0x92 windows only; pre-command, settle, post-stop, and near-zero "
        "excluded. Clockwise positive. Opposite-direction signed velocities are not averaged "
        "into one achieved-speed value."
    )
    fig.text(0.02, 0.01, caption, fontsize=7.5, color=COLOR_REF, wrap=True, va="bottom")
    fig.subplots_adjust(bottom=0.28)
    return fig


def _fig_accel_proxy(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in _campaign_trials(bundle)
        if r.get("peak_estimated_acceleration_dps2") is not None
    ]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    ax.scatter(
        [abs(float(r.get("requested_delta_deg") or 0)) for r in rows],
        [float(r["peak_estimated_acceleration_dps2"]) for r in rows],
        color=COLOR_POS,
    )
    ax.set_xlabel("Requested |increment| (deg)")
    ax.set_ylabel("Peak acceleration proxy (deg/s²)")
    ax.set_title("Figure 2. Peak acceleration proxy estimated from 0x92")
    ax.grid(True, alpha=0.25)
    ax.text(
        0.02,
        0.02,
        "Estimated from windowed velocity; omit if sampling is insufficient",
        transform=ax.transAxes,
        fontsize=8,
        color=COLOR_REF,
    )
    return fig


def _fig_direction_asymmetry(plt, bundle: Mapping[str, Any]):
    rows = [r for r in _campaign_trials(bundle) if r.get("active_error_deg") is not None]
    if not rows:
        return None
    pos = [float(r["active_error_deg"]) for r in rows if float(r.get("requested_delta_deg") or 0) > 0]
    neg = [float(r["active_error_deg"]) for r in rows if float(r.get("requested_delta_deg") or 0) < 0]
    if not pos and not neg:
        return None
    fig, ax = plt.subplots(figsize=(6.0, 4.2))
    labels, vals, colors = [], [], []
    if pos:
        labels.append(f"+ direction (n={len(pos)})")
        vals.append(sum(pos) / len(pos))
        colors.append(COLOR_POS)
    if neg:
        labels.append(f"− direction (n={len(neg)})")
        vals.append(sum(neg) / len(neg))
        colors.append(COLOR_NEG)
    ax.bar(labels, vals, color=colors)
    ax.axhline(0.0, color=COLOR_REF, linestyle="--")
    ax.set_ylabel("Mean active-motion error (deg)")
    ax.set_title("Figure 3. Positive/negative direction asymmetry")
    ax.grid(True, axis="y", alpha=0.25)
    return fig


def _fig_reversal_drift(plt, bundle: Mapping[str, Any]):
    rows = [r for r in _campaign_trials(bundle) if r.get("test_type") == "reversal_cycle"]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    xs = [r.get("cycle_id") or r.get("trial_id") for r in rows]
    ys = [r.get("active_error_deg") for r in rows]
    ax.plot(xs, ys, marker="o", color=COLOR_POS, linewidth=1.2)
    ax.axhline(0.0, color=COLOR_REF, linestyle="--")
    ax.set_xlabel("Cycle / trial")
    ax.set_ylabel("Active-motion error (deg)")
    ax.set_title("Figure 4. Reversal cycle error (internal motor-angle proxy)")
    ax.grid(True, alpha=0.25)
    return fig


def _fig_stop_relaxation(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in _campaign_trials(bundle)
        if r.get("test_type") == "stop_response" and r.get("relaxation_at_10s_deg") is not None
    ]
    if not rows:
        rows = [r for r in _campaign_trials(bundle) if r.get("relaxation_at_10s_deg") is not None]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    ax.scatter(
        [float(r.get("requested_delta_deg") or 0) for r in rows],
        [float(r["relaxation_at_10s_deg"]) for r in rows],
        color=COLOR_NEG,
    )
    ax.axhline(0.0, color=COLOR_REF, linestyle="--")
    ax.set_xlabel("Requested increment (deg)")
    ax.set_ylabel("Relaxation at +10 s after 0x81 (deg)")
    ax.set_title("Figure 5. Stop-response relaxation (0x81 is not a hold)")
    ax.grid(True, alpha=0.25)
    return fig


def _fig_endurance(plt, bundle: Mapping[str, Any]):
    rows = [r for r in _campaign_trials(bundle) if r.get("test_type") == "endurance_cycle"]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    ax.plot(
        [r.get("cycle_id") or r.get("trial_id") for r in rows],
        [r.get("active_error_deg") for r in rows],
        marker="o",
        color=COLOR_POS,
    )
    ax.set_xlabel("Cycle")
    ax.set_ylabel("Active-motion error (deg)")
    ax.set_title("Figure 6. Endurance active-error vs cycle (not a thermal test)")
    ax.grid(True, alpha=0.25)
    return fig
