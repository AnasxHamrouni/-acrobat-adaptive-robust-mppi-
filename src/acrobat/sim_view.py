"""Replay a logged Acrobat trajectory on the MuJoCo model (kinematic)."""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import numpy as np

from acrobat.mppi_cost import wrap_pi
from acrobat.plant import AcrobatPlant, load_plant
from acrobat.plant_mjcf import write_mjcf

Array = np.ndarray


def resolve_run_csv(path: Path) -> Path:
    path = Path(path)
    if path.is_file():
        return path
    csv_path = path / "raw.csv"
    if csv_path.is_file():
        return csv_path
    raise FileNotFoundError(f"no raw.csv under {path}")


def load_run_q(path: Path) -> tuple[Array, Array]:
    """Return (t, q) with q shape (T, 2) from a run directory or CSV."""
    rows = list(csv.DictReader(resolve_run_csv(path).open(encoding="utf-8")))
    if not rows:
        raise ValueError(f"empty trajectory in {path}")
    t = np.array([float(r["t"]) for r in rows], dtype=float)
    q = np.column_stack(
        (
            np.array([float(r["q1"]) for r in rows], dtype=float),
            np.array([float(r["q2"]) for r in rows], dtype=float),
        )
    )
    return t, q


def wrap_q(q: Array) -> Array:
    q = np.asarray(q, dtype=float)
    out = q.copy()
    out[..., 0] = wrap_pi(out[..., 0])
    out[..., 1] = wrap_pi(out[..., 1])
    return out


def _mj_model(plant: AcrobatPlant | None = None, xml_path: Path | None = None):
    import mujoco

    plant = plant if plant is not None else load_plant()
    path = write_mjcf(plant, xml_path)
    model = mujoco.MjModel.from_xml_path(str(path))
    data = mujoco.MjData(model)
    # Offscreen gif may be square / taller than MuJoCo's default 480 fb.
    model.vis.global_.offwidth = max(int(model.vis.global_.offwidth), 960)
    model.vis.global_.offheight = max(int(model.vis.global_.offheight), 960)
    return mujoco, model, data


def _set_q(mujoco, model, data, q_row: Array) -> None:
    data.qpos[:2] = wrap_q(q_row)
    data.qvel[:2] = 0.0
    mujoco.mj_forward(model, data)


def subsample_indices(n: int, dt: float, fps: float) -> Array:
    if n < 2:
        return np.array([0], dtype=int)
    duration = max((n - 1) * dt, 1e-9)
    count = max(2, int(round(duration * fps)))
    return np.linspace(0, n - 1, count).astype(int)


def _replay_camera(mujoco, model, plant: AcrobatPlant | None = None):
    """Side view centered on the shoulder with room for hang and upright."""
    plant = plant if plant is not None else load_plant()
    # Visual meshes extend past joint-to-joint length; leave headroom for upright.
    reach = float(plant.l1_m + plant.l2_m)
    cam = mujoco.MjvCamera()
    mujoco.mjv_defaultFreeCamera(model, cam)
    cam.type = mujoco.mjtCamera.mjCAMERA_FREE
    cam.fixedcamid = -1
    cam.lookat[:] = (0.0, 0.0, 0.0)
    cam.distance = max(4.0, 7.5 * reach)
    cam.azimuth = 90.0
    cam.elevation = 0.0
    model.vis.global_.fovy = 40.0
    return cam


def render_frames(
    q: Array,
    dt: float,
    *,
    plant: AcrobatPlant | None = None,
    xml_path: Path | None = None,
    fps: float = 20.0,
    width: int = 640,
    height: int = 640,
    camera: str | None = None,
) -> list[Array]:
    """Offscreen RGB frames of the kinematic replay."""
    plant = plant if plant is not None else load_plant()
    mujoco, model, data = _mj_model(plant, xml_path)
    q = np.asarray(q, dtype=float)
    idx = subsample_indices(len(q), dt, fps)
    frames: list[Array] = []
    cam = None if camera is not None else _replay_camera(mujoco, model, plant)
    with mujoco.Renderer(model, height=height, width=width) as renderer:
        for i in idx:
            _set_q(mujoco, model, data, q[i])
            if camera is not None:
                try:
                    renderer.update_scene(data, camera=camera)
                except Exception:
                    if cam is None:
                        cam = _replay_camera(mujoco, model, plant)
                    renderer.update_scene(data, camera=cam)
            else:
                renderer.update_scene(data, camera=cam)
            frames.append(np.array(renderer.render()))
    return frames


def write_replay_gif(frames: list[Array], path: Path, *, fps: float = 20.0) -> Path:
    from PIL import Image

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    images = [Image.fromarray(frame) for frame in frames]
    duration_ms = max(int(round(1000.0 / max(fps, 1.0))), 1)
    images[0].save(
        path,
        save_all=True,
        append_images=images[1:],
        duration=duration_ms,
        loop=0,
    )
    return path


def replay_viewer(
    q: Array,
    dt: float,
    *,
    plant: AcrobatPlant | None = None,
    xml_path: Path | None = None,
    realtime: bool = True,
) -> bool:
    """Open MuJoCo Simulate and play ``q``. Returns False if the GUI cannot start.

    On macOS the passive viewer needs ``mjpython`` (MuJoCo docs). Regular
    CPython then falls back to the caller (gif / matplotlib).
    """
    import mujoco.viewer

    mujoco, model, data = _mj_model(plant, xml_path)
    q = np.asarray(q, dtype=float)
    stride = max(1, int(round(0.02 / max(dt, 1e-9))))
    try:
        with mujoco.viewer.launch_passive(model, data) as viewer:
            t0 = time.perf_counter()
            for i in range(0, len(q), stride):
                if not viewer.is_running():
                    break
                with viewer.lock():
                    _set_q(mujoco, model, data, q[i])
                viewer.sync()
                if realtime:
                    target = float(i) * dt
                    delay = target - (time.perf_counter() - t0)
                    if delay > 0.0:
                        time.sleep(delay)
        return True
    except Exception as exc:
        print(f"MuJoCo Simulate GUI unavailable ({exc}).", file=sys.stderr)
        print(
            "On macOS use: mjpython -m acrobat.cli.mppi_run --replay <run> --viewer",
            file=sys.stderr,
        )
        return False


def replay_matplotlib(frames: list[Array], *, fps: float = 20.0) -> None:
    """Show rendered frames in a matplotlib window (works without mjpython)."""
    import matplotlib.pyplot as plt

    if not frames:
        return
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.set_axis_off()
    ax.set_title("MPPI replay (MuJoCo kinematics)")
    image = ax.imshow(frames[0])
    fig.tight_layout()
    interval = 1.0 / max(fps, 1.0)
    plt.show(block=False)
    for frame in frames[1:]:
        image.set_data(frame)
        fig.canvas.draw_idle()
        plt.pause(interval)
    plt.show()


def visualize_trajectory(
    q: Array,
    dt: float,
    *,
    plant: AcrobatPlant | None = None,
    xml_path: Path | None = None,
    gif_path: Path | None = None,
    viewer: bool = False,
    matplotlib_fallback: bool = True,
    fps: float = 20.0,
) -> dict[str, Path | bool]:
    """Replay ``q``: optional Simulate GUI, optional gif, matplotlib if GUI fails."""
    result: dict[str, Path | bool] = {"viewer": False}
    frames: list[Array] | None = None
    if gif_path is not None or (viewer and matplotlib_fallback):
        frames = render_frames(q, dt, plant=plant, xml_path=xml_path, fps=fps)
    if gif_path is not None:
        assert frames is not None
        result["gif"] = write_replay_gif(frames, gif_path, fps=fps)
    if viewer:
        opened = replay_viewer(q, dt, plant=plant, xml_path=xml_path)
        result["viewer"] = opened
        if not opened and matplotlib_fallback and frames:
            replay_matplotlib(frames, fps=fps)
    return result
