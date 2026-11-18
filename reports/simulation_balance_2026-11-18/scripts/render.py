import sys, json
from pathlib import Path
import numpy as np
import mujoco
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).parent))
from mj_runs import variant  # noqa: E402
from acrobat.plant_mjcf import render_mjcf
from acrobat.sim_view import _set_q, subsample_indices
from acrobat.mppi_cost import wrap_pi
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

S = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
PANELS = [
    ("current__mppi", 0, 1.0, False, "Robot today", "MPPI"),
    ("tip300_elbow70__lqr_e4_R3", 300, 0.7, False, "+300 g tip, elbow friction 70%", "MPPI + LQR catch"),
    ("tip300_frictionless__mppi_lqr", 300, 1.0, True, "+300 g tip, no friction (ideal)", "MPPI + LQR catch"),
]
FPS, W = 15, 400
try:
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 17); small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 14)
except Exception:
    font = small = ImageFont.load_default()

def model_for(tip_g, ef):
    plant = variant(tip_g / 1000.0, ef)
    xml = render_mjcf(plant)
    if tip_g:
        xml = xml.replace('<site name="distal_joint"', '<geom name="tip_mass" type="sphere" pos="0.18 0 0" size="0.022" rgba="0.85 0.15 0.15 1" contype="0" conaffinity="0"/>\n          <site name="distal_joint"', 1)
    path = OUT / f"render_{tip_g}_{ef}.xml"; path.write_text(xml)
    m = mujoco.MjModel.from_xml_path(str(path)); m.vis.global_.offwidth = 960; m.vis.global_.offheight = 960
    return m

panels = []
for run, tip, ef, fl, title, ctl in PANELS:
    d = np.load(S / f"{run}.npz"); t, q, mode = d["t"], d["q"], d["mode"]
    model = model_for(tip, ef); data = mujoco.MjData(model)
    cam = mujoco.MjvCamera(); mujoco.mjv_defaultFreeCamera(model, cam)
    cam.lookat[:] = (0, 0, 0.0); cam.distance = 1.75; cam.azimuth = 90; cam.elevation = 0; model.vis.global_.fovy = 40
    idx = subsample_indices(len(q), 0.002, FPS)
    frames = []
    with mujoco.Renderer(model, height=W, width=W) as r:
        for i in idx:
            _set_q(mujoco, model, data, q[i]); r.update_scene(data, camera=cam); frames.append(r.render().copy())
    panels.append((frames, t[idx], q[idx], mode[idx], title, ctl))

n = min(len(p[0]) for p in panels)
gif = []
for k in range(n):
    canvas = Image.new("RGB", (W * len(panels), W + 70), (255, 255, 255)); dr = ImageDraw.Draw(canvas)
    for j, (frames, tt, qq, mm, title, ctl) in enumerate(panels):
        canvas.paste(Image.fromarray(frames[k]), (j * W, 70))
        e1 = abs(np.degrees(wrap_pi(qq[k][0] - np.pi)))
        dr.text((j * W + 10, 6), title, fill=(0, 0, 0), font=font)
        status = "LQR catch" if mm[k] == 1 else "MPPI"
        col = (20, 130, 40) if e1 < 10 else (90, 90, 90)
        dr.text((j * W + 10, 32), f"{ctl}  |  t = {tt[k]:4.1f} s  |  now: {status}", fill=(60, 60, 60), font=small)
        dr.text((j * W + 10, 50), f"shoulder {e1:5.1f} deg from upright", fill=col, font=small)
        if j: dr.line([(j * W, 0), (j * W, W + 70)], fill=(200, 200, 200), width=2)
    gif.append(canvas.quantize(colors=128))
gif[0].save(OUT / "swingup_comparison.gif", save_all=True, append_images=gif[1:], duration=int(1000 / FPS), loop=0)

fig, axes = plt.subplots(len(PANELS), 1, figsize=(9, 7), sharex=True)
for ax, (run, tip, ef, fl, title, ctl) in zip(axes, PANELS):
    d = np.load(S / f"{run}.npz"); t, q, mode = d["t"], d["q"], d["mode"]
    e1 = np.degrees(wrap_pi(q[:, 0] - np.pi))
    e1 = np.where(np.r_[False, np.abs(np.diff(e1)) > 180], np.nan, e1)
    ax.plot(t, e1, lw=1.2, color="#2a6fdb", label="shoulder from upright")
    ax.fill_between(t, -180, 180, where=mode == 1, color="#2ca02c", alpha=0.15, label="LQR catch active")
    ax.axhspan(-10, 10, color="#999", alpha=0.15)
    ax.set_ylim(-185, 185); ax.set_yticks([-180, -90, 0, 90, 180]); ax.set_ylabel("deg"); ax.set_title(f"{title} ({ctl})", fontsize=10, loc="left")
    ax.grid(alpha=0.3)
axes[0].legend(loc="lower right", fontsize=8); axes[-1].set_xlabel("time (s)")
fig.tight_layout(); fig.savefig(OUT / "shoulder_angle.png", dpi=130)
print("ok", n, "frames")
