"""One video per robot version: N, E and X side by side (MuJoCo replay of saved runs).
Usage: render_robot.py OUT_GIF TIP_G TITLE N.npz E.npz X.npz"""
import sys
from pathlib import Path
import numpy as np
import mujoco
from PIL import Image, ImageDraw, ImageFont
from acrobat.cli.baselines_run import plant_variant
from acrobat.mppi_cost import wrap_pi
from acrobat.plant import load_plant
from acrobat.plant_mjcf import render_mjcf
from acrobat.sim_view import _set_q, subsample_indices
out, tip, title = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
runs = list(zip(("N: MPPI + catch", "E: energy (adapted) + catch", "X: Xin et al. 2012 (published)"), sys.argv[4:7]))
FPS, W = 15, 360
font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 16); small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 13)
big = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 19)
xml = render_mjcf(plant_variant(load_plant(), tip_g=tip))
if tip:
    xml = xml.replace('<site name="distal_joint"', f'<geom name="tip_mass" type="sphere" pos="0.18 0 0" size="{0.016 + tip / 20000:.4f}" rgba="0.85 0.15 0.15 1" contype="0" conaffinity="0"/>\n          <site name="distal_joint"', 1)
path = out.with_suffix(".xml"); path.write_text(xml)
model = mujoco.MjModel.from_xml_path(str(path)); model.vis.global_.offwidth = 960; model.vis.global_.offheight = 960; data = mujoco.MjData(model)
cam = mujoco.MjvCamera(); mujoco.mjv_defaultFreeCamera(model, cam); cam.lookat[:] = (0, 0, 0); cam.distance = 1.75; cam.azimuth = 90; cam.elevation = 0; model.vis.global_.fovy = 40
panels = []
for label, f in runs:
    d = np.load(f); t, q, mode = d["t"], d["q"], d["mode"]; idx = subsample_indices(len(q), 0.002, FPS); frames = []
    with mujoco.Renderer(model, height=W, width=W) as r:
        for i in idx:
            _set_q(mujoco, model, data, q[i]); r.update_scene(data, camera=cam); frames.append(r.render().copy())
    panels.append((frames, t[idx], q[idx], mode[idx], label))
n = min(len(p[0]) for p in panels); gif = []; top = 34; head = 64
for k in range(n):
    canvas = Image.new("RGB", (W * 3, W + head + top), (255, 255, 255)); dr = ImageDraw.Draw(canvas)
    dr.text((10, 6), f"{title}   |   t = {panels[0][1][k]:4.1f} s", fill=(0, 0, 0), font=big)
    for j, (frames, tt, qq, mm, label) in enumerate(panels):
        canvas.paste(Image.fromarray(frames[k]), (j * W, top + head))
        e1 = abs(np.degrees(wrap_pi(qq[k][0] - np.pi)))
        dr.text((j * W + 8, top + 4), label, fill=(0, 0, 0), font=font)
        dr.text((j * W + 8, top + 26), "CATCH (LQR)" if mm[k] else "swing-up", fill=(60, 60, 60), font=small)
        dr.text((j * W + 8, top + 44), f"shoulder {e1:5.1f} deg from upright", fill=(20, 130, 40) if e1 < 10 else (90, 90, 90), font=small)
        if j: dr.line([(j * W, top), (j * W, W + head + top)], fill=(200, 200, 200), width=2)
    gif.append(canvas.quantize(colors=128))
gif[0].save(out, save_all=True, append_images=gif[1:], duration=int(1000 / FPS), loop=0)
path.unlink(); print("wrote", out, n, "frames")
