#!/usr/bin/env python3
"""Render mppi_architecture_rewired.png — nominal MPPI vs paper-specific loop rewiring."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

C_BG = "#F4F6F8"
C_CARD = "#FFFFFF"
C_BORDER = "#B8C5D0"
C_TEAL = "#2A9D8F"
C_TEAL_D = "#1D6F65"
C_TEAL_L = "#D8F0EC"
C_GRAY = "#6B7280"
C_PURPLE = "#7C3AED"
C_GOLD = "#CA8A04"
C_GREEN = "#059669"
C_RED = "#DC2626"

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT = (
    REPO_ROOT
    / "docs/adaptive-robust-mppi-review/paper-cards/mppi_architecture_rewired.png"
)


def main() -> None:
    fig = plt.figure(figsize=(24, 15), dpi=160, facecolor=C_BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 24)
    ax.set_ylim(0, 15)
    ax.axis("off")

    def card(
        x,
        y,
        w,
        h,
        title=None,
        body=None,
        fc=C_CARD,
        ec=C_BORDER,
        lw=1.2,
        title_fs=8,
        body_fs=7,
        title_color=C_TEAL_D,
    ):
        p = FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.012,rounding_size=0.08",
            facecolor=fc,
            edgecolor=ec,
            linewidth=lw,
            zorder=2,
        )
        ax.add_patch(p)
        if title:
            ax.text(
                x + w / 2,
                y + h - 0.18,
                title,
                ha="center",
                va="top",
                fontsize=title_fs,
                fontweight="bold",
                color=title_color,
                zorder=3,
            )
        if body:
            ax.text(
                x + w / 2,
                y + h - 0.45,
                body,
                ha="center",
                va="top",
                fontsize=body_fs,
                color="#374151",
                zorder=3,
                linespacing=1.25,
            )

    def arr(x1, y1, x2, y2, c=C_TEAL, lw=1.8, rad=0):
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(
                arrowstyle="-|>",
                color=c,
                lw=lw,
                mutation_scale=14,
                connectionstyle=f"arc3,rad={rad}",
            ),
            zorder=1,
        )

    def block(x, y, w, h, label, fc="#E8F4F2", ec=C_TEAL, fs=7):
        card(x, y, w, h, label, fc=fc, ec=ec, lw=1.4, title_fs=fs, title_color="#134E4A")

    ax.text(
        12,
        14.55,
        "Nominal MPPI pipeline and how each paper rewires it",
        ha="center",
        fontsize=17,
        fontweight="bold",
        color="#111827",
    )
    ax.text(
        12,
        14.12,
        "Architectural view — changed blocks and signal paths (not sticky-note overlays)",
        ha="center",
        fontsize=10,
        color=C_GRAY,
    )

    ax.text(
        12,
        13.55,
        "A. Nominal MPPI (Williams) — baseline architecture",
        ha="center",
        fontsize=11,
        fontweight="bold",
        color=C_TEAL_D,
    )

    y0, h = 11.85, 1.35
    xs = [0.35, 2.55, 4.85, 7.35, 10.05, 12.85, 15.55, 17.85, 20.15]
    ws = [1.95, 2.05, 2.25, 2.45, 2.55, 2.45, 2.05, 1.95, 2.35]
    labels = [
        "Plant\n$x_k$",
        "Warm-start\n$\\bar U$",
        "Sample\n$u^{(i)}=\\bar u+\\epsilon$",
        "Rollout\n$x^+=f(x,u)$",
        "Cost\n$S_i$",
        "Weight\n$w_i,\\bar u$",
        "Apply\n$u_k$",
        "Plant\n$x_{k+1}$",
        "Recede\n$k\\!+\\!1$",
    ]
    for x, w, lab in zip(xs, ws, labels):
        block(x, y0, w, h, lab, fc=C_TEAL_L, ec=C_TEAL)
    for i in range(len(xs) - 1):
        arr(xs[i] + ws[i] + 0.02, y0 + h / 2, xs[i + 1] - 0.02, y0 + h / 2, C_TEAL, 2)
    ax.annotate(
        "",
        xy=(xs[0] + ws[0] / 2, y0 - 0.05),
        xytext=(xs[7] + ws[7] / 2, y0 - 0.05),
        arrowprops=dict(
            arrowstyle="-|>",
            color=C_GRAY,
            lw=1.3,
            linestyle="--",
            connectionstyle="arc3,rad=-0.35",
        ),
        zorder=0,
    )
    ax.text(
        12,
        11.55,
        "closed loop each control period",
        ha="center",
        fontsize=7.5,
        color=C_GRAY,
        style="italic",
    )
    rect = FancyBboxPatch(
        (7.25, 11.75),
        2.65,
        1.55,
        boxstyle="round,pad=0.02,rounding_size=0.06",
        facecolor="none",
        edgecolor=C_GOLD,
        linewidth=2.2,
        linestyle="--",
        zorder=4,
    )
    ax.add_patch(rect)
    ax.text(
        8.55,
        11.68,
        "most papers modify rollouts or execution path",
        ha="center",
        fontsize=7,
        color=C_GOLD,
        fontweight="bold",
    )

    ax.text(
        12,
        10.95,
        "B. Paper architectures — what actually changes in the loop",
        ha="center",
        fontsize=11,
        fontweight="bold",
        color="#111827",
    )

    def mini_pipeline(x, y, w, title, ec, steps, height=1.55):
        card(
            x,
            y,
            w,
            height + 0.55,
            title,
            fc="#FAFAFA",
            ec=ec,
            lw=1.6,
            title_fs=7.5,
            title_color=ec,
        )
        n = len(steps)
        sw = (w - 0.35) / n - 0.08
        sx = x + 0.15
        sy = y + 0.15
        sh = height - 0.05
        centers = []
        for i, (lab, hi) in enumerate(steps):
            bx = sx + i * (sw + 0.08)
            fc = "#FEF3C7" if hi else "#F3F4F6"
            ec2 = C_GOLD if hi else "#D1D5DB"
            block(bx, sy, sw, sh, lab, fc=fc, ec=ec2, fs=6.2)
            centers.append((bx + sw / 2, sy + sh / 2, sw))
        for i in range(n - 1):
            cx1, cy1, sw = centers[i]
            cx2, cy2, _ = centers[i + 1]
            arr(cx1 + sw / 2 - 0.05, cy1, cx2 - sw / 2 + 0.05, cy2, ec, 1.4)

    y1 = 8.55
    pw = 5.65
    mini_pipeline(
        0.35,
        y1,
        pw,
        "Gandhi 2021 — RMPPI (dual state + tracker)",
        C_PURPLE,
        [
            ("Measure\n$\\bar x, x$", False),
            ("MPPI\non $\\bar x$", False),
            ("Tracker\n$u\\!+\\!u_{trk}$", True),
            ("Actual\nplant $x$", True),
            ("Nominal\n$\\bar x$ sim", True),
        ],
    )
    mini_pipeline(
        6.35,
        y1,
        pw,
        "Pravitra 2020 — L1-MPPI (adapt outside rollouts)",
        C_PURPLE,
        [
            ("MPPI\n$f_{nom}$", False),
            ("Rollouts\nunchanged", False),
            ("$\\bar u_k$", False),
            ("L1\n$u\\!+\\!u_{L1}$", True),
            ("Plant", True),
        ],
    )
    mini_pipeline(
        12.35,
        y1,
        pw,
        "Zhang 2025 — DA-MPPI (disturbance in $f$)",
        C_GREEN,
        [
            ("ESMO\n$\\hat d$", True),
            ("Sample\n$u^{(i)}$", False),
            ("Rollout\n$f(x,u,\\hat d)$", True),
            ("Cost\n$S_i$", False),
            ("Apply", False),
        ],
    )
    mini_pipeline(
        18.35,
        y1,
        pw,
        "Jung 2026 — LLA-MPPI (select model, then MPPI)",
        C_GOLD,
        [
            ("Look-back\nscore bank", True),
            ("Pick\n$f_{m^*}$", True),
            ("MPPI on\n$f_{m^*}$", True),
            ("Apply", False),
            ("Measure", False),
        ],
    )

    y2 = 6.35
    mini_pipeline(
        0.35,
        y2,
        7.2,
        "Vahs 2026 — PRMPPI ★ (belief + dual plan + safety switch)",
        C_GOLD,
        [
            ("SVGD\n$\\theta^{(p)}$", True),
            ("Nom\nMPPI", True),
            ("Rob\nbackup", True),
            ("Conformal\nsafe?", True),
            ("$u_{nom}$ or $u_{rob}$", True),
        ],
    )
    mini_pipeline(
        8.0,
        y2,
        7.2,
        "Yin 2023 — Shield / CVaR (cost or apply path)",
        C_RED,
        [
            ("Rollouts\n$f_{nom}$", False),
            ("CVaR\n$\\mathrm{CVaR}(S)$", True),
            ("Weight\n$w_i$", False),
            ("CBF\nshield", True),
            ("$u_k$", False),
        ],
    )
    mini_pipeline(
        15.65,
        y2,
        8.0,
        "Underactuated neighbors (context, not PRMPPI)",
        C_TEAL_D,
        [
            ("Xin 2005\nenergy RDA", False),
            ("Wiebe\nplatform", False),
            ("VIMPPI\nvar. integr.", True),
            ("Nominal\nMPPI ref", False),
        ],
    )

    ax.text(
        12,
        5.55,
        "C. Inside “Parallel rollouts” — nominal $f$ vs paper-specific dynamics blocks",
        ha="center",
        fontsize=11,
        fontweight="bold",
        color="#111827",
    )

    cx, cy, cw, ch = 10.2, 3.35, 3.6, 1.25
    block(
        cx,
        cy,
        cw,
        ch,
        "Nominal MPPI\n$x_{j+1}=f_{nom}(x_j,u_j)$",
        fc=C_TEAL_L,
        ec=C_TEAL,
        fs=8,
    )

    variants = [
        (0.5, 3.55, "L1-MPPI", "Rollouts still\n$f_{nom}$\nAdapt on\nexecution", C_PURPLE, "left"),
        (4.0, 4.85, "DA-MPPI", "$\\hat d$ from ESMO\n$f(x,u,\\hat d)$", C_GREEN, "top-left"),
        (4.0, 2.05, "LLA-MPPI", "Select $f_m$\nfrom bank", C_GOLD, "bottom-left"),
        (16.2, 4.85, "Vahs PRMPPI", "$\\theta^{(p)}$ in $f$\n+ dual plans", C_GOLD, "top-right"),
        (16.2, 2.05, "VIMPPI", "Variational\nintegrator in $f$", C_GREEN, "bottom-right"),
        (19.8, 3.55, "Gandhi RMPPI", "Sim $\\bar x$ & $x$\ntracker loop", C_PURPLE, "right"),
    ]
    for vx, vy, name, desc, col, side in variants:
        block(vx, vy, 3.35, 1.05, name, fc="white", ec=col, fs=7.5)
        ax.text(
            vx + 1.675,
            vy + 0.42,
            desc,
            ha="center",
            va="center",
            fontsize=6.3,
            color="#374151",
            linespacing=1.2,
        )
        if side == "left":
            arr(vx + 3.35, vy + 0.52, cx, cy + ch / 2, col, 1.3, rad=0.15)
        elif side == "right":
            arr(vx, vy + 0.52, cx + cw, cy + ch / 2, col, 1.3, rad=-0.15)
        elif side == "top-left":
            arr(vx + 2.5, vy, cx + 0.5, cy + ch, col, 1.2, rad=0.2)
        elif side == "bottom-left":
            arr(vx + 2.5, vy + 1.05, cx + 0.5, cy, col, 1.2, rad=-0.2)
        elif side == "top-right":
            arr(vx + 0.8, vy, cx + cw - 0.5, cy + ch, col, 1.2, rad=-0.2)
        elif side == "bottom-right":
            arr(vx + 0.8, vy + 1.05, cx + cw - 0.5, cy, col, 1.2, rad=0.2)

    block(6.2, 3.55, 2.5, 0.95, "From MPPI:\n$K$ samples\n$u^{(i)}$", fc="#F3F4F6", ec=C_BORDER, fs=6.5)
    arr(8.7, 4.02, cx, 3.95, C_TEAL, 1.5)
    block(
        14.8,
        3.55,
        2.5,
        0.95,
        "To MPPI:\n$K$ state\ntrajectories",
        fc="#F3F4F6",
        ec=C_BORDER,
        fs=6.5,
    )
    arr(cx + cw, 3.95, 14.8, 4.02, C_TEAL, 1.5)

    ax.text(0.45, 2.85, "Legend", fontsize=9, fontweight="bold", color="#111827")
    items = [
        (C_TEAL, "Teal — nominal MPPI spine"),
        (C_PURPLE, "Purple — outer loop / tracker / L1"),
        (C_GOLD, "Gold — model or parameter adaptation (Vahs, LLA) ★"),
        (C_GREEN, "Green — modified dynamics $f$ (DA, VIMPPI)"),
        (C_RED, "Red — CVaR cost or CBF shield"),
    ]
    yy = 2.55
    for col, lab in items:
        ax.add_patch(Rectangle((0.45, yy - 0.08), 0.35, 0.22, facecolor=col, edgecolor="none"))
        ax.text(0.9, yy + 0.03, lab, fontsize=7.2, va="center", color="#374151")
        yy -= 0.32

    card(
        8.2,
        0.25,
        15.35,
        2.45,
        "Your thesis wedge (belt remotely-driven Acrobot)",
        "Compare architectures on the same plant: nominal MPPI vs energy (Xin) vs one in-rollout adapter vs outer L1.\n"
        "Claim = which rewiring helps swing-up under delay/torque-scale/friction — not a new generic PRMPPI name.",
        fc="#FEE2E2",
        ec=C_RED,
        lw=1.8,
        title_fs=9,
        body_fs=7.5,
    )
    ax.text(
        0.45,
        0.55,
        "Cards: docs/adaptive-robust-mppi-review/paper-cards/01–11",
        fontsize=7,
        color=C_GRAY,
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, bbox_inches="tight", facecolor=fig.get_facecolor(), dpi=160)
    plt.close()
    print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
