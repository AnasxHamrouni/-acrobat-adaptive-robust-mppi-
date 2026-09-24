# Acrobat MuJoCo model

Plant numbers: [`params/acrobat_plant.yaml`](../params/acrobat_plant.yaml). How they were computed: [`params/METHODOLOGY.md`](../params/METHODOLOGY.md).

**Reference notebook:** [`notebooks/acrobat_reference.ipynb`](../notebooks/acrobat_reference.ipynb) — hanging-frame EOMs, live plant numbers, architecture, and plots from recent MPPI logs.

```bash
.venv/bin/pip install -e '.[sim]'
.venv/bin/python sim/view_acrobat.py
PYTHONPATH=src .venv/bin/python -m acrobat.cli.sim_verify --mode passive
PYTHONPATH=src .venv/bin/python -m acrobat.cli.sim_verify --mode open_loop
PYTHONPATH=src .venv/bin/python -m acrobat.cli.sim_verify --mode pd
PYTHONPATH=src .venv/bin/python -m acrobat.cli.sim_verify --mode match
PYTHONPATH=src .venv/bin/python -m acrobat.cli.mppi_run --task regulate
PYTHONPATH=src .venv/bin/python -m acrobat.cli.mppi_run --task pump
PYTHONPATH=src .venv/bin/python -m acrobat.cli.mppi_run --task swingup --backend mujoco --viewer --video
# Replay logged q on the 3D model (works for planar or MuJoCo trials):
PYTHONPATH=src .venv/bin/python -m acrobat.cli.mppi_run --replay data/sim/YYYY-MM-DD/mppi_regulate_HHMMSS --viewer --video
# `--encoder-noise` uses measured q after regulate. `sample: true` is rejected.
# `--viewer` opens Simulate (macOS may need mjpython); `--video` writes replay.gif.
```

On macOS this uses `mujoco.viewer.launch` (not `launch_passive`). Equivalent:

```bash
.venv/bin/python -m mujoco.viewer --mjcf=sim/acrobat.xml
```

`acrobat.xml` is generated. Edit the YAML, not the XML.

- Body frames: hinges about **Z**, links along **+X** (SolidWorks joint CS).
- MuJoCo world is **Z-up**. A `shoulder_mount` maps plant +X → world −Z so `q = 0` hangs **down**.
- `l1` / `l2` place the next hinge (joint-to-joint). Meshes may extend past that.
- Inertial from scale-corrected SolidWorks tensors, not from mesh density.
- Elbow motor `±3.5 N·m`, gear 1. Command delay is **not** in the XML.
