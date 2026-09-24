#!/usr/bin/env python3
"""Recompute used inertia from CAD + scale masses in params/acrobat_plant.yaml.

  python params/scale_inertia.py
  python params/scale_inertia.py --write
  python params/scale_inertia.py --mjcf
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from acrobat.plant import DEFAULT_PLANT_PATH, apply_used_blocks, compute_used_block, load_plant
from acrobat.plant_mjcf import write_mjcf


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--plant",
        type=Path,
        default=DEFAULT_PLANT_PATH,
        help="Plant YAML path",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Refresh each link's used: block in-place (keeps the comment prologue)",
    )
    parser.add_argument(
        "--mjcf",
        action="store_true",
        help="Write sim/acrobat.xml from the plant file",
    )
    args = parser.parse_args()
    plant_path = args.plant.resolve()
    with plant_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)

    print("link1 used:")
    yaml.safe_dump(compute_used_block(raw["link1"]), sys.stdout, sort_keys=False)
    print("link2 used:")
    yaml.safe_dump(compute_used_block(raw["link2"]), sys.stdout, sort_keys=False)
    print(
        "planar Izz (2D / MPPI): "
        f"link1={compute_used_block(raw['link1'])['i_planar_izz']:.6g}  "
        f"link2={compute_used_block(raw['link2'])['i_planar_izz']:.6g}"
    )

    if args.write:
        _write_used(plant_path, apply_used_blocks(raw))
        print(f"wrote used blocks → {plant_path}")

    if args.mjcf:
        xml_path = write_mjcf(load_plant(plant_path))
        print(f"wrote {xml_path}")
    return 0


def _write_used(path: Path, updated: dict) -> None:
    text = path.read_text(encoding="utf-8")
    dumped = yaml.safe_dump(updated, sort_keys=False, allow_unicode=True)
    # Keep the comment prologue; replace from the first top-level key.
    idx = text.find("\nmeta:")
    if idx < 0:
        idx = text.find("meta:")
        prologue = text[:idx] if idx >= 0 else ""
        path.write_text(prologue + dumped, encoding="utf-8")
        return
    prologue = text[: idx + 1]
    path.write_text(prologue + dumped, encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
