"""Matplotlib plots for offline motor benchmarks (optional dependency)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence


class PlottingUnavailableError(RuntimeError):
    """Raised when matplotlib is not installed."""


def _pyplot():
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise PlottingUnavailableError(
            "matplotlib is required for plots. Install with: pip install 'acrobat-bench[reports]'"
        ) from exc
    return plt


def render_plots(
    output_dir: Path,
    bundle: Mapping[str, Any],
    *,
    formats: Sequence[str],
) -> dict[str, list[Path]]:
    """Write figure files under ``output_dir/figures/`` for each requested format."""

    plt = _pyplot()
    figures = output_dir / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    written: dict[str, list[Path]] = {}

    specs = [
        ("post_stop_settled_vs_requested", _fig_settled_vs_requested),
        ("post_stop_relaxation_vs_requested", _fig_relaxation_vs_requested),
        ("post_stop_drift_timelines", _fig_drift_timelines),
        ("encoder_noise_stdev", _fig_encoder_noise),
        ("inventory_counts", _fig_inventory_counts),
    ]
    for name, builder in specs:
        fig = builder(plt, bundle)
        if fig is None:
            continue
        paths: list[Path] = []
        for fmt in formats:
            if fmt.lower() == "pdf" and name == "inventory_counts":
                # PDF multi-page report is separate; still allow single-figure PDF.
                pass
            out = figures / f"{name}.{fmt}"
            fig.savefig(out, bbox_inches="tight", dpi=150)
            paths.append(out)
        plt.close(fig)
        written[name] = paths
    return written


def _fig_settled_vs_requested(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in (bundle.get("post_stop_drift") or [])
        if not r.get("dry_run") and r.get("ok") is not False
    ]
    if not rows:
        return None
    xs = [r["requested_delta_deg"] for r in rows if r.get("requested_delta_deg") is not None]
    ys = [
        r["pre_stop_settled_delta_deg"]
        for r in rows
        if r.get("pre_stop_settled_delta_deg") is not None
    ]
    if len(xs) != len(ys) or not xs:
        # Align by filtering both present
        pairs = [
            (r["requested_delta_deg"], r["pre_stop_settled_delta_deg"])
            for r in rows
            if r.get("requested_delta_deg") is not None
            and r.get("pre_stop_settled_delta_deg") is not None
        ]
        if not pairs:
            return None
        xs, ys = zip(*pairs)
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    lim = max(abs(min(xs + ys)), abs(max(xs + ys)), 0.1) * 1.15
    ax.plot([-lim, lim], [-lim, lim], color="0.7", linestyle="--", label="ideal 1:1")
    ax.scatter(xs, ys, color="#1f4e79", zorder=3, label="runs")
    ax.set_xlabel("Requested delta (deg)")
    ax.set_ylabel("Pre-stop settled delta (deg)")
    ax.set_title("Post-stop drift: settled vs requested\n(internal motor angle)")
    ax.grid(True, alpha=0.3)
    ax.legend(frameon=False)
    ax.set_aspect("equal", adjustable="box")
    return fig


def _fig_relaxation_vs_requested(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in (bundle.get("post_stop_drift") or [])
        if not r.get("dry_run")
        and r.get("ok") is not False
        and r.get("requested_delta_deg") is not None
        and r.get("post_stop_relaxation_deg") is not None
    ]
    if not rows:
        return None
    xs = [r["requested_delta_deg"] for r in rows]
    ys = [r["post_stop_relaxation_deg"] for r in rows]
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    ax.axhline(0.0, color="0.7", linestyle="--")
    ax.scatter(xs, ys, color="#9c2a1b", zorder=3)
    ax.set_xlabel("Requested delta (deg)")
    ax.set_ylabel("Post-stop relaxation at +10 s (deg)")
    ax.set_title(
        "Direction-dependent post-stop relaxation after 0x81\n(internal motor angle)"
    )
    ax.grid(True, alpha=0.3)
    return fig


def _fig_drift_timelines(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in (bundle.get("post_stop_drift") or [])
        if not r.get("dry_run") and r.get("ok") is not False
    ]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    plotted = False
    for row in rows:
        series: list[tuple[float, float]] = []
        for key, value in row.items():
            if not key.startswith("drift_vs_pre_stop_t") or value is None:
                continue
            token = key.removeprefix("drift_vs_pre_stop_t").removesuffix("_deg")
            try:
                series.append((float(token), float(value)))
            except ValueError:
                continue
        if not series:
            continue
        series.sort()
        xs = [p[0] for p in series]
        ys = [p[1] for p in series]
        label = f"{row.get('requested_delta_deg'):+.2f}°"
        ax.plot(xs, ys, marker="o", label=label)
        plotted = True
    if not plotted:
        plt.close(fig)
        return None
    ax.axhline(0.0, color="0.7", linestyle="--")
    ax.set_xlabel("Time after stop (s)")
    ax.set_ylabel("Drift vs pre-stop settled (deg)")
    ax.set_title("Post-stop drift timelines (internal motor angle)")
    ax.grid(True, alpha=0.3)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    return fig


def _fig_encoder_noise(plt, bundle: Mapping[str, Any]):
    rows = [
        r
        for r in (bundle.get("encoder_noise") or [])
        if not r.get("dry_run") and r.get("corrected_stdev") is not None
    ]
    if not rows:
        return None
    labels = [r["run_name"] for r in rows]
    values = [float(r["corrected_stdev"]) for r in rows]
    fig, ax = plt.subplots(figsize=(max(6.0, 0.55 * len(labels) + 2), 4.2))
    ax.bar(range(len(values)), values, color="#2e7d32")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Corrected encoder stdev (counts)")
    ax.set_title("Encoder noise (0x90 corrected counts)")
    ax.grid(True, axis="y", alpha=0.3)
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
