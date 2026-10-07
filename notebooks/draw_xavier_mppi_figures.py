"""Figures for notebooks/xavier_robust_mppi.ipynb.

Run from the repo root:

    python notebooks/draw_xavier_mppi_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

OUT = Path(__file__).resolve().parent / "figures"

NAVY = "#1d3557"
CORAL = "#c4543a"
CORAL_BG = "#fdece6"
GOLD = "#c4a35a"
GOLD_BG = "#fbf6e8"
TEAL = "#1d7874"
TEAL_BG = "#e7f4f3"
BLUE_BG = "#e8f1f8"
INK = "#1c2834"
MUTED = "#5c6b7a"
PAPER = "#f7f4ef"
LINE = "#d5dde5"


def _box(ax, x, y, w, h, fc, ec, lw=1.4, radius=0.18):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.012,rounding_size={radius}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        mutation_aspect=None,
    )
    ax.add_patch(patch)
    return patch


def _text(ax, x, y, s, size=10, color=INK, weight="regular", ha="left", va="center"):
    ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, linespacing=1.35)


def _arrow(ax, x1, y1, x2, y2):
    ax.add_patch(
        FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            arrowstyle="-|>",
            mutation_scale=12,
            linewidth=1.3,
            color=TEAL,
            shrinkA=0,
            shrinkB=0,
        )
    )


def architecture(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(12.4, 7.4), dpi=160)
    ax.set_xlim(0, 124)
    ax.set_ylim(0, 74)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    _text(ax, 2, 71.2, "This Xavier NX, and the part the controller uses", size=15, color=NAVY, weight="medium")

    _box(ax, 2, 4, 58, 63, "#f4f7fb", "#8aa0b8", lw=1.3, radius=0.4)
    _text(ax, 5, 63.2, "One module  ·  8 GB shared", size=12, color=NAVY, weight="medium")

    _box(ax, 5, 42, 24, 17.5, GOLD_BG, GOLD, radius=0.3)
    _text(ax, 7, 56.2, "CPU", size=12, color="#8a6a1f", weight="medium")
    _text(ax, 7, 52.6, "6 Carmel cores", size=10)
    _text(ax, 7, 49.4, "Adaptive update", size=10)
    _text(ax, 7, 46.4, "lives here", size=10, color=MUTED)

    _box(ax, 32, 42, 24, 17.5, CORAL_BG, CORAL, radius=0.3)
    _text(ax, 34, 56.2, "GPU  ·  Volta", size=12, color=CORAL, weight="medium")
    _text(ax, 34, 52.6, "6 SMs  ·  sm_72", size=10)
    _text(ax, 34, 49.4, "384 CUDA cores", size=10)
    _text(ax, 34, 46.4, "48 tensor cores idle", size=10, color=MUTED)

    _box(ax, 5, 28.5, 51, 10, BLUE_BG, "#7f9bb8", radius=0.25)
    _text(ax, 7.2, 33.4, "8 GB LPDDR4x, about 6.7 GiB visible to Linux", size=10)
    _text(ax, 7.2, 30.4, "The tick’s state is a few megabytes", size=10, color=MUTED)

    _text(ax, 5, 24.2, "Real-time tick: 15 W mode, GPU near 1.1 GHz", size=10)
    _text(ax, 5, 21.0, "Desktop mode holds the GPU at 510 MHz", size=10, color=MUTED)
    _text(ax, 5, 16.6, "A warp is 32 threads on the same instruction.", size=10)
    _text(ax, 5, 13.4, "The chip keeps 64 warps on each SM:", size=10)
    _text(ax, 5, 10.4, "384 warps, 12,288 threads, resident at once.", size=10, weight="medium")

    _box(ax, 66, 28, 55, 39, "white", CORAL, lw=1.5, radius=0.35)
    _text(ax, 69, 62.6, "One SM   ·   Xavier has 6", size=12, color=CORAL, weight="medium")
    _text(ax, 69, 58.6, "64 CUDA cores do the 2×2 step", size=10)

    for i in range(32):
        col = i % 16
        row = i // 16
        color = CORAL if i == 3 else "#f4b8a8"
        ax.add_patch(
            Rectangle((69 + col * 2.55, 50.6 - row * 2.15), 2.15, 1.7, facecolor=color, edgecolor="white", linewidth=0.6)
        )
    _text(ax, 69, 45.6, "One warp: 32 rollouts, one step together", size=9.5, color=MUTED)

    _text(ax, 69, 41.6, "8 tensor cores, no 16×16 tile to fill", size=10)
    for i in range(8):
        ax.add_patch(Rectangle((69 + i * 3.3, 37.6), 2.8, 2.2, facecolor=GOLD_BG, edgecolor=GOLD, linewidth=0.8))
    _text(ax, 69, 34.6, "Suggested robust tick: 6,144 threads", size=10, weight="medium")
    _text(ax, 69, 31.6, "192 warps  ·  32 resident on each SM", size=10, color=MUTED)

    _box(ax, 66, 4, 55, 20.5, TEAL_BG, TEAL, radius=0.3)
    _text(ax, 69, 20.6, "What one thread keeps", size=12, color=TEAL, weight="medium")
    _text(ax, 69, 16.4, "Four state numbers, in registers", size=10)
    _text(ax, 69, 13.2, "One plant draw: mass, inertia, friction,", size=10)
    _text(ax, 69, 10.6, "delay, gain, belt, backlash", size=10)
    _text(ax, 69, 7.2, "400 steps stay in that thread", size=10, color=MUTED)

    fig.tight_layout(pad=0.4)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def parameters(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(12.6, 8.2), dpi=160)
    ax.set_xlim(0, 126)
    ax.set_ylim(0, 82)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor("white")

    _text(ax, 2, 79.2, "Where the controller parameters sit", size=15, color=NAVY, weight="medium")

    _box(ax, 2, 70.2, 122, 6.2, PAPER, LINE, radius=0.2)
    _text(
        ax,
        64,
        73.3,
        "Fixed for this setup     768 sequences   ·   8 plants   ·   horizon 40   ·   20 ms   ·   λ = 0.45   ·   σ = 1.0 N·m",
        size=10,
        color=NAVY,
        ha="center",
        weight="medium",
    )

    _box(ax, 2, 8, 36, 58, GOLD_BG, GOLD, radius=0.35)
    _text(ax, 5, 61.5, "CPU", size=13, color="#8a6a1f", weight="medium")
    _text(ax, 5, 57.6, "Updated from the motor residual", size=9.5, color=MUTED)
    rows = [
        ("delay", "0.055 s", "0.02 – 0.11"),
        ("torque gain", "1.0", "0.8 – 1.0"),
        ("belt efficiency", "1.0", "0.85 – 1.0"),
        ("damping", "0", "0 – 0.05"),
        ("Coulomb", "0 N·m", "0 – 0.15"),
    ]
    y = 53.2
    for name, start, band in rows:
        _text(ax, 5, y, name, size=10, weight="medium")
        _text(ax, 22, y, start, size=10)
        _text(ax, 5, y - 2.5, band, size=8.5, color=MUTED)
        y -= 6.3

    _text(ax, 5, 20.6, "Sampled, moved slowly", size=9.5, color=MUTED)
    _text(ax, 5, 17.4, "mass, CoM, both Izz, backlash", size=10)
    _text(ax, 5, 14.2, "Copied in: state, these values,", size=9.5, color=MUTED)
    _text(ax, 5, 11.4, "and the mean torque sequence", size=9.5, color=MUTED)

    _arrow(ax, 39.2, 37, 45.6, 37)

    _box(ax, 46, 8, 40, 58, CORAL_BG, CORAL, radius=0.35)
    _text(ax, 49, 61.5, "One GPU thread", size=13, color=CORAL, weight="medium")
    _text(ax, 49, 57.6, "6,144 of these, one kernel", size=9.5, color=MUTED)
    _text(ax, 49, 52.8, "Its own plant draw", size=11, weight="medium")
    _text(ax, 49, 49.2, "mass, CoM, Izz, friction,", size=10)
    _text(ax, 49, 46.2, "delay, gain, belt, backlash", size=10)
    _text(ax, 49, 41.4, "Its own 4-number state", size=11, weight="medium")
    _text(ax, 49, 37.8, "q1, q2, dq1, dq2", size=10)
    _text(ax, 49, 33.0, "400 steps on CUDA cores", size=11, weight="medium")
    _text(ax, 49, 29.4, "The 2×2 solve stays here", size=10)
    _box(ax, 49, 12.2, 34, 12.5, "white", GOLD, radius=0.25)
    _text(ax, 51.2, 21.2, "Tensor cores", size=10, weight="medium", color="#8a6a1f")
    _text(ax, 51.2, 17.8, "Idle for this model", size=10)
    _text(ax, 51.2, 14.8, "No 16×16 tile in the EOM", size=9, color=MUTED)

    _arrow(ax, 87.2, 37, 93.6, 37)

    _box(ax, 94, 8, 30, 58, TEAL_BG, TEAL, radius=0.35)
    _text(ax, 97, 61.5, "Back to the CPU", size=13, color=TEAL, weight="medium")
    _text(ax, 97, 56.4, "One cost per thread", size=10)
    _text(ax, 97, 52.6, "Weighted mean on the GPU", size=10)
    _text(ax, 97, 47.4, "40 torques copied back", size=11, weight="medium")
    _text(ax, 97, 43.4, "First entry to the motor", size=10)
    _text(ax, 97, 37.6, "Trajectories stay", size=10)
    _text(ax, 97, 34.6, "on the GPU", size=10)
    _text(ax, 97, 28.4, "Encoders and CAN", size=10, weight="medium")
    _text(ax, 97, 25.2, "never enter the kernel", size=10, color=MUTED)
    _text(ax, 97, 19.2, "Cost weights stay", size=10, weight="medium")
    _text(ax, 97, 16.2, "the nominal regulate,", size=10)
    _text(ax, 97, 13.4, "pump, and swing-up", size=10)

    fig.tight_layout(pad=0.35)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def gpu_ms(clock_hz: float, cores: int, n: np.ndarray, efficiency: float = 1.0) -> np.ndarray:
    flops = n * 400.0 * 250.0
    peak = cores * 2.0 * clock_hz * efficiency
    return flops / peak * 1e3 + 0.05


def benchmark(path: Path, measured_ms_at_768: float = 8.0) -> None:
    n = np.array([256, 512, 768, 2000, 6144, 12288, 24576, 50000, 100000], dtype=float)
    t_cpu = measured_ms_at_768 * (n / 768.0)
    t_xavier = gpu_ms(1.109e9, 384, n, 0.25)
    t_orin = gpu_ms(1.02e9, 1024, n, 0.25)

    fig, ax = plt.subplots(figsize=(10.2, 5.6), dpi=160)
    fig.patch.set_facecolor("white")
    ax.axhline(20, color="#9aa5b1", ls="--", lw=1, label="20 ms period")
    ax.plot(n, t_cpu, color=NAVY, lw=2.2, marker="o", ms=4.5, label="CPU, scaled from 8 ms at 768")
    ax.plot(n, t_xavier, color=CORAL, lw=2.2, marker="s", ms=4.5, label="Xavier, 1.1 GHz, 25% of peak")
    ax.plot(n, t_orin, color=TEAL, lw=2.0, marker="D", ms=4.0, label="Orin Nano 8 GB, ~1.0 GHz, 25% of peak")

    for x, label, dy in ((768, "nominal", 1.35), (6144, "suggested", 1.55)):
        ax.axvline(x, color="#d5dde5", lw=0.8, zorder=0)
        y = float(measured_ms_at_768 * (x / 768.0))
        ax.annotate(
            label,
            xy=(x, y),
            xytext=(x * 1.08, y * dy),
            fontsize=8.5,
            color=MUTED,
            arrowprops={"arrowstyle": "-", "color": "#c5ced6", "lw": 0.7},
        )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Independent rollouts per tick")
    ax.set_ylabel("Milliseconds, planning prediction")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_title("Replace 8 ms with a measured nominal tick", loc="left", fontsize=11, color=NAVY, pad=10)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def prediction_table(measured_ms_at_768: float = 8.0) -> list[tuple]:
    rows = []
    for name, n in (("nominal, M = 1", 768), ("suggested, M = 8", 6144), ("GPU full, M = 16", 12288), ("stretch, M = 32", 24576)):
        rows.append(
            (
                name,
                n,
                measured_ms_at_768 * (n / 768.0),
                float(gpu_ms(1.109e9, 384, np.array([n]), 0.25)[0]),
                float(gpu_ms(1.109e9, 384, np.array([n]), 1.0)[0]),
                float(gpu_ms(1.02e9, 1024, np.array([n]), 0.25)[0]),
            )
        )
    return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    architecture(OUT / "xavier_architecture.png")
    parameters(OUT / "xavier_parameters.png")
    benchmark(OUT / "xavier_benchmark.png")
    for row in prediction_table():
        print(
            f"{row[0]:22}  n={row[1]:6d}  cpu={row[2]:7.1f}  "
            f"xavier25={row[3]:6.2f}  xavierPeak={row[4]:6.2f}  orin25={row[5]:6.2f}"
        )


if __name__ == "__main__":
    main()
