#!/usr/bin/env python3
"""Open the Acrobat MJCF in the MuJoCo viewer.

On macOS, `launch_passive` needs mjpython. This script uses `launch()`, which
runs the Simulate GUI on the main thread and works with the venv Python.

  .venv/bin/pip install -e '.[sim]'
  .venv/bin/python sim/view_acrobat.py

Alternatively:

  .venv/bin/python -m mujoco.viewer --mjcf=sim/acrobat.xml
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from acrobat.plant import load_plant
from acrobat.plant_mjcf import write_mjcf


def main() -> int:
    xml_path = write_mjcf(load_plant())
    try:
        import mujoco
        import mujoco.viewer
    except ImportError:
        print("MuJoCo is not installed. Run: pip install -e '.[sim]'", file=sys.stderr)
        print(f"MJCF written to {xml_path}", file=sys.stderr)
        return 1
    model = mujoco.MjModel.from_xml_path(str(xml_path))
    data = mujoco.MjData(model)
    print(f"loaded {xml_path}")
    print("q=0 hangs down (world −Z). Body +X is along the link; body +Z is the hinge.")
    print("Pause / reset from the Simulate sidebar. Close the window to quit.")
    mujoco.viewer.launch(model, data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
