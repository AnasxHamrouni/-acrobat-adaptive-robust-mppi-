#!/usr/bin/env python3
"""Bake STL vertices into the joint frames using visual: poses in acrobat_plant.yaml.

Copies the original exports to sim/meshes/raw/ on first run, then writes aligned
STLs next to the MJCF. Geom poses in the XML stay at identity after this.
"""

from __future__ import annotations

import math
import struct
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

MESH_DIR = ROOT / "sim" / "meshes"
RAW_DIR = MESH_DIR / "raw"
PLANT = ROOT / "params" / "acrobat_plant.yaml"


def _load_binary_stl(path: Path) -> tuple[bytes, list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]]:
    data = path.read_bytes()
    header, n = data[:80], struct.unpack_from("<I", data, 80)[0]
    tris = []
    off = 84
    for _ in range(n):
        nx, ny, nz, x1, y1, z1, x2, y2, z2, x3, y3, z3 = struct.unpack_from("<12f", data, off)
        tris.append(((nx, ny, nz), (x1, y1, z1), (x2, y2, z2), (x3, y3, z3)))
        off += 50
    return header, tris


def _write_binary_stl(path: Path, header: bytes, tris: list) -> None:
    buf = bytearray(header[:80].ljust(80, b"\0"))
    buf += struct.pack("<I", len(tris))
    for n, a, b, c in tris:
        buf += struct.pack("<12fH", *n, *a, *b, *c, 0)
    path.write_bytes(buf)


def _rot_zyx(euler_xyz: tuple[float, float, float], p: tuple[float, float, float]) -> tuple[float, float, float]:
    """Apply extrinsic XYZ Euler (same as MuJoCo eulerseq xyz) to a point."""
    rx, ry, rz = euler_xyz
    x, y, z = p
    # Rx
    cr, sr = math.cos(rx), math.sin(rx)
    y, z = cr * y - sr * z, sr * y + cr * z
    # Ry
    cr, sr = math.cos(ry), math.sin(ry)
    x, z = cr * x + sr * z, -sr * x + cr * z
    # Rz
    cr, sr = math.cos(rz), math.sin(rz)
    x, y = cr * x - sr * y, sr * x + cr * y
    return x, y, z


def _nudge_normal(n, a, b, c):
    ax, ay, az = a
    bx, by, bz = b
    cx, cy, cz = c
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    mag = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / mag, ny / mag, nz / mag)


def transform_tris(tris, euler, pos):
    out = []
    t = (float(pos[0]), float(pos[1]), float(pos[2]))
    e = (float(euler[0]), float(euler[1]), float(euler[2]))
    for _n, a, b, c in tris:
        a2 = tuple(u + v for u, v in zip(_rot_zyx(e, a), t))
        b2 = tuple(u + v for u, v in zip(_rot_zyx(e, b), t))
        c2 = tuple(u + v for u, v in zip(_rot_zyx(e, c), t))
        out.append((_nudge_normal(_n, a2, b2, c2), a2, b2, c2))
    return out


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    plant = yaml.safe_load(PLANT.read_text(encoding="utf-8"))
    visual = plant["visual"]
    for key, filename in (
        ("link1_mesh", "link1-shoulder-joint.stl"),
        ("link2_mesh", "link2-elbow-joint.stl"),
    ):
        dest = MESH_DIR / filename
        raw = RAW_DIR / filename
        if not raw.exists():
            if not dest.exists():
                print(f"missing {dest}", file=sys.stderr)
                return 1
            raw.write_bytes(dest.read_bytes())
            print(f"saved original → {raw}")
        header, tris = _load_binary_stl(raw)
        pose = visual[key]
        aligned = transform_tris(tris, pose["euler_xyz_rad"], pose["pos_m"])
        _write_binary_stl(dest, header, aligned)
        print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
