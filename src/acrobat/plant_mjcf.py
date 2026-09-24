"""Render Acrobat MJCF from plant parameters. Meshes are visual; inertials are explicit."""

from __future__ import annotations

from pathlib import Path

from acrobat.plant import AcrobatPlant, DEFAULT_PLANT_PATH, REPO_ROOT, load_plant

SIM_DIR = REPO_ROOT / "sim"
DEFAULT_XML_PATH = SIM_DIR / "acrobat.xml"
MESH_DIR = SIM_DIR / "meshes"


def render_mjcf(plant: AcrobatPlant | None = None) -> str:
    if plant is None:
        plant = load_plant(DEFAULT_PLANT_PATH)
    l1 = plant.link1
    l2 = plant.link2
    i1 = l1.inertia_used
    i2 = l2.inertia_used
    g = plant.mujoco_gravity_m_s2
    mount = plant.mujoco_mount_xyaxes
    tau = plant.tau_max_nm
    effects = plant.effects
    reach = plant.l1_m + plant.l2_m
    # Far enough that hang (−Z) and upright (+Z), including mesh overhang, fit.
    cam_y = -max(4.0, 7.5 * reach)
    mount_xyaxes = " ".join(f"{v:.12g}" for v in mount)
    meshdir = str(MESH_DIR.resolve())
    dt = effects.timestep_s
    b1 = effects.damping_shoulder_nms_rad
    b2 = effects.damping_elbow_nms_rad
    fc1 = effects.coulomb_shoulder_nm
    fc2 = effects.coulomb_elbow_nm
    # Body frames stay SolidWorks ( +X along the link, +Z hinge ).
    # World is MuJoCo Z-up: the mount maps plant +X to world −Z so q=0 hangs down.
    return f"""<!-- Generated from params/acrobat_plant.yaml. Do not edit numbers here;
     change the YAML and run: python params/scale_inertia.py --mjcf -->
<mujoco model="acrobat">
  <compiler angle="radian" meshdir="{meshdir}" autolimits="true"/>
  <option gravity="{g[0]} {g[1]} {g[2]}" timestep="{dt}"/>
  <statistic center="0 0 0" extent="{1.6 * reach:.12g}"/>
  <visual>
    <global azimuth="90" elevation="0" fovy="40" offwidth="960" offheight="960"/>
    <headlight diffuse="0.7 0.7 0.7" ambient="0.3 0.3 0.3"/>
  </visual>

  <asset>
    <mesh name="link1" file="link1-shoulder-joint.stl"/>
    <mesh name="link2" file="link2-elbow-joint.stl"/>
  </asset>

  <worldbody>
    <light pos="0 -0.4 1.2" dir="0 0.2 -1" diffuse="0.8 0.8 0.8"/>
    <camera name="side" pos="0 {cam_y:.12g} 0" xyaxes="1 0 0 0 0 1"/>
    <geom name="world_origin" type="sphere" size="0.008" group="3" rgba="1 1 1 0" contype="0" conaffinity="0"/>

    <body name="shoulder_mount" pos="0 0 0" xyaxes="{mount_xyaxes}">
      <body name="link1" pos="0 0 0">
        <inertial pos="{l1.com_m[0]} {l1.com_m[1]} {l1.com_m[2]}"
                  mass="{l1.mass_scale_kg}"
                  fullinertia="{i1.mujoco_fullinertia()}"/>
        <joint name="shoulder" type="hinge" axis="0 0 1" limited="true"
               range="-3.1416 3.1416" damping="{b1:.12g}" frictionloss="{fc1:.12g}"/>
        <geom name="link1_visual" type="mesh" mesh="link1"
              rgba="0.55 0.58 0.62 1" contype="0" conaffinity="0"/>
        <geom name="link1_collision" type="capsule" fromto="0 0 0 {plant.l1_m} 0 0" size="0.02"
              group="3" rgba="0.2 0.4 0.8 0"/>

        <body name="link2" pos="{plant.l1_m} 0 0">
          <inertial pos="{l2.com_m[0]} {l2.com_m[1]} {l2.com_m[2]}"
                    mass="{l2.mass_scale_kg}"
                    fullinertia="{i2.mujoco_fullinertia()}"/>
          <joint name="elbow" type="hinge" axis="0 0 1"
                 damping="{b2:.12g}" frictionloss="{fc2:.12g}"/>
          <geom name="link2_visual" type="mesh" mesh="link2"
                rgba="0.75 0.55 0.35 1" contype="0" conaffinity="0"/>
          <geom name="link2_collision" type="capsule" fromto="0 0 0 {plant.l2_m} 0 0" size="0.015"
                group="3" rgba="0.8 0.4 0.2 0"/>
          <site name="distal_joint" pos="{plant.l2_m} 0 0" size="0.008" group="3" rgba="0.1 0.8 0.2 0"/>
        </body>
      </body>
    </body>
  </worldbody>

  <actuator>
    <motor name="elbow_motor" joint="elbow" gear="{plant.belt_ratio}" ctrlrange="-{tau} {tau}" ctrllimited="true"/>
  </actuator>
</mujoco>
"""


def write_mjcf(plant: AcrobatPlant | None = None, path: Path | None = None) -> Path:
    dest = path if path is not None else DEFAULT_XML_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(render_mjcf(plant), encoding="utf-8")
    return dest
