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

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
D = Path("data/sim/2026-11-19")
PANELS = [(D / "model_k0028_today/N_seed00.npz", 0, "Robot today", "N: MPPI + catch"),
          (D / "Ebest_today/E_seed00.npz", 0, "Robot today", "E: energy + catch"),
          (D / "model_k0028_tip300/N_seed00.npz", 300, "+300 g at the tip of link 2", "N: MPPI + catch"),
          (D / "Ebest_tip300/E_seed00.npz", 300, "+300 g at the tip of link 2", "E: energy + catch")]
FPS, W = 15, 380
font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 17)
small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 14)
panels = []
for f, tip, title, ctl in PANELS:
    xml = render_mjcf(plant_variant(load_plant(), tip_g=tip))
    if tip:
        xml = xml.replace('<site name="distal_joint"', f'<geom name="tip_mass" type="sphere" pos="0.18 0 0" size="{0.016 + tip / 20000:.4f}" rgba="0.85 0.15 0.15 1" contype="0" conaffinity="0"/>\n          <site name="distal_joint"', 1)
    path = OUT / f"m{tip}.xml"; path.write_text(xml)
    model = mujoco.MjModel.from_xml_path(str(path)); model.vis.global_.offwidth = 960; model.vis.global_.offheight = 960
    data = mujoco.MjData(model)
    cam = mujoco.MjvCamera(); mujoco.mjv_defaultFreeCamera(model, cam)
    cam.lookat[:] = (0, 0, 0); cam.distance = 1.75; cam.azimuth = 90; cam.elevation = 0; model.vis.global_.fovy = 40
    d = np.load(f); t, q, mode = d["t"], d["q"], d["mode"]
    idx = subsample_indices(len(q), 0.002, FPS); frames = []
    with mujoco.Renderer(model, height=W, width=W) as r:
        for i in idx:
            _set_q(mujoco, model, data, q[i]); r.update_scene(data, camera=cam); frames.append(r.render().copy())
    panels.append((frames, t[idx], q[idx], mode[idx], title, ctl))
n = min(len(p[0]) for p in panels); gif = []
H = W + 72
for k in range(n):
    canvas = Image.new("RGB", (W * 2, H * 2), (255, 255, 255)); dr = ImageDraw.Draw(canvas)
    for j, (frames, tt, qq, mm, title, ctl) in enumerate(panels):
        ox, oy = (j % 2) * W, (j // 2) * H
        canvas.paste(Image.fromarray(frames[k]), (ox, oy + 72))
        e1 = abs(np.degrees(wrap_pi(qq[k][0] - np.pi)))
        dr.text((ox + 10, oy + 6), title, fill=(0, 0, 0), font=font)
        dr.text((ox + 10, oy + 31), f"{ctl}  |  t = {tt[k]:4.1f} s  |  {'CATCH (LQR)' if mm[k] else 'swing-up'}", fill=(60, 60, 60), font=small)
        dr.text((ox + 10, oy + 50), f"shoulder {e1:5.1f} deg from upright", fill=(20, 130, 40) if e1 < 10 else (90, 90, 90), font=small)
    dr.line([(W, 0), (W, 2 * H)], fill=(200, 200, 200), width=2); dr.line([(0, H), (2 * W, H)], fill=(200, 200, 200), width=2)
    gif.append(canvas.quantize(colors=128))
gif[0].save(OUT / "mujoco_N_E_today_vs_300g.gif", save_all=True, append_images=gif[1:], duration=int(1000 / FPS), loop=0)
gif[min(int(12 * FPS), n - 1)].convert("RGB").save(OUT / "frame_12s.png")
print("ok", n)
