#!/usr/bin/env python3
"""Plot Orbis stream CSV from test_orbis_spi1.py (works on Pi or Mac).

CSV columns: t_s, mt, pos, deg, err, warn, crc_ok, word

Examples:
  python3 scripts/plot_orbis_csv.py data/orbis_elbow.csv
  python3 scripts/plot_orbis_csv.py data/orbis_elbow.csv --out data/orbis_elbow_plot.png --show
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path


def load_csv(path: Path) -> dict[str, list[float]]:
    cols = ("t_s", "mt", "pos", "deg", "err", "warn", "crc_ok")
    data: dict[str, list[float]] = {c: [] for c in cols}
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in cols if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"CSV missing columns {missing}; got {reader.fieldnames}")
        for row in reader:
            for c in cols:
                data[c].append(float(row[c]))
    if not data["t_s"]:
        raise SystemExit(f"No rows in {path}")
    return data


def main() -> int:
    p = argparse.ArgumentParser(description="Plot Orbis encoder CSV (deg & multiturn vs time)")
    p.add_argument("csv", type=Path, help="Path to CSV from stream --csv ...")
    p.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output PNG (default: <csv_stem>_plot.png next to the CSV)",
    )
    p.add_argument("--show", action="store_true", help="Open interactive window (needs display)")
    args = p.parse_args()

    csv_path = args.csv
    if not csv_path.is_file():
        print(f"File not found: {csv_path}", file=sys.stderr)
        return 1

    out = args.out or csv_path.with_name(f"{csv_path.stem}_plot.png")

    try:
        import matplotlib

        if not args.show:
            matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib required: pip install matplotlib", file=sys.stderr)
        return 1

    d = load_csv(csv_path)
    n = len(d["t_s"])
    crc_ok = sum(1 for v in d["crc_ok"] if v) / n
    err_n = sum(1 for v in d["err"] if v)
    warn_n = sum(1 for v in d["warn"] if v)
    deg_min, deg_max = min(d["deg"]), max(d["deg"])
    print(
        f"{csv_path}: {n} samples, t={d['t_s'][0]:.2f}..{d['t_s'][-1]:.2f}s, "
        f"deg=[{deg_min:.2f}, {deg_max:.2f}], crc_ok={crc_ok:.1%}, err={err_n}, warn={warn_n}"
    )

    fig, axes = plt.subplots(2, 1, sharex=True, figsize=(10, 6))
    axes[0].plot(d["t_s"], d["deg"], lw=0.8)
    axes[0].set_ylabel("deg")
    axes[0].set_title(f"Orbis — {csv_path.name}")
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(d["t_s"], d["mt"], lw=0.8, color="C1")
    axes[1].set_ylabel("multiturn")
    axes[1].set_xlabel("t (s)")
    axes[1].grid(True, alpha=0.3)

    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    print(f"wrote {out}")

    if args.show:
        plt.show()
    else:
        plt.close(fig)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
