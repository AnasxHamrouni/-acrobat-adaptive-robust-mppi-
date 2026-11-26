"""Side-by-side MuJoCo replay of saved runs. Usage: render_panels.py OUT_GIF TITLE LABEL1 RUN1.npz [LABEL2 RUN2.npz ...]"""
import sys
from pathlib import Path
import numpy as np
import mujoco
from PIL import Image, ImageDraw, ImageFont
from acrobat.mppi_cost import wrap_pi
from acrobat.plant import load_plant
from acrobat.plant_mjcf import render_mjcf
from acrobat.sim_view import _set_q, subsample_indices
out, title = Path(sys.argv[1]), sys.argv[2]
runs = list(zip(sys.argv[3::2], sys.argv[4::2]))
FPS, W = 15, 300
F = "/System/Library/Fonts/Supplemental/Arial.ttf"
font, small, big = ImageFont.truetype(F, 15), ImageFont.truetype(F, 13), ImageFont.truetype(F, 18)
path = out.with_suffix(".xml"); path.write_text(render_mjcf(load_plant()))
model = mujoco.MjModel.from_xml_path(str(path)); model.vis.global_.offwidth = 960; model.vis.global_.offheight = 960; data = mujoco.MjData(model)
cam = mujoco.MjvCamera(); mujoco.mjv_defaultFreeCamera(model, cam); cam.lookat[:] = (0, 0, 0); cam.distance = 1.75; cam.azimuth = 90; cam.elevation = 0; model.vis.global_.fovy = 40
panels = []
for label, f in runs:
    d = np.load(f); t, q, mode = d["t"], d["q"], d["mode"]; idx = subsample_indices(len(q), 0.002, FPS); frames = []
    with mujoco.Renderer(model, height=W, width=W) as r:
        for i in idx:
            _set_q(mujoco, model, data, q[i]); r.update_scene(data, camera=cam); frames.append(r.render().copy())
    e1 = np.abs(np.degrees(wrap_pi(q[:, 0] - np.pi))); e2 = np.abs(np.degrees(wrap_pi(q[:, 1])))
    reached = (e1 < 10) & (e2 < 30); first = np.argmax(reached) if reached.any() else None
    panels.append((frames, t[idx], q[idx], mode[idx], label, None if first is None else t[first]))
n = min(len(p[0]) for p in panels); gif = []; top = 32; head = 84
for k in range(n):
    canvas = Image.new("RGB", (W * len(panels), W + head + top), (255, 255, 255)); dr = ImageDraw.Draw(canvas)
    dr.text((10, 6), f"{title}   |   t = {panels[0][1][k]:4.1f} s", fill=(0, 0, 0), font=big)
    for j, (frames, tt, qq, mm, label, t_reach) in enumerate(panels):
        canvas.paste(Image.fromarray(frames[k]), (j * W, top + head))
        e1 = abs(np.degrees(wrap_pi(qq[k][0] - np.pi))); e2 = abs(np.degrees(wrap_pi(qq[k][1])))
        dr.text((j * W + 8, top + 2), label, fill=(0, 0, 0), font=font)
        dr.text((j * W + 8, top + 22), f"shoulder {e1:5.1f} deg from upright", fill=(20, 130, 40) if e1 < 10 else (90, 90, 90), font=small)
        dr.text((j * W + 8, top + 40), f"link 2 bent {e2:5.1f} deg", fill=(20, 130, 40) if e2 < 30 else (90, 90, 90), font=small)
        done = t_reach is not None and tt[k] >= t_reach
        dr.text((j * W + 8, top + 58), f"REACHED TOP at {t_reach:.1f} s" if done else ("CATCH (LQR)" if mm[k] else "swing-up"),
                fill=(20, 130, 40) if done else (60, 60, 60), font=small)
        if j: dr.line([(j * W, top), (j * W, W + head + top)], fill=(200, 200, 200), width=2)
    gif.append(canvas.quantize(colors=128))
gif[0].save(out, save_all=True, append_images=gif[1:], duration=int(1000 / FPS), loop=0)
path.unlink(); print("wrote", out, n, "frames")
