"""Uniform-density inertia scaling for Acrobat plant YAML."""

from __future__ import annotations

from pathlib import Path

import pytest

from acrobat.plant import compute_used_block, load_plant
from acrobat.plant_mjcf import render_mjcf

ROOT = Path(__file__).resolve().parents[1]
PLANT = ROOT / "params" / "acrobat_plant.yaml"


def _cad_plant(tmp_path: Path):
    """The plant with the rig-identified link overrides switched off (pure scaled CAD)."""
    text = PLANT.read_text(encoding="utf-8").replace("    apply: true", "    apply: false")
    path = tmp_path / "plant_cad.yaml"
    path.write_text(text, encoding="utf-8")
    return load_plant(path)


def test_load_plant_masses_and_lengths(tmp_path: Path) -> None:
    plant = _cad_plant(tmp_path)
    assert plant.l1_m == 0.335
    assert plant.l2_m == pytest.approx(0.20)
    assert plant.link1.mass_scale_kg == pytest.approx(1.317)
    assert plant.link2.mass_scale_kg == pytest.approx(0.500)
    assert plant.link1.com_m == pytest.approx((0.1504, 0.0, -0.0009))
    assert plant.link2.com_m == pytest.approx((0.0607, 0.0, -0.008))
    assert plant.tau_max_nm == pytest.approx(1024 * 0.0028)  # software cap x measured k
    assert plant.effects.delay_s == pytest.approx(0.004)
    assert plant.effects.encoder.counts_per_rev == 16384
    assert plant.gravity_world_m_s2 == (9.81, 0.0, 0.0)
    assert plant.mujoco_gravity_m_s2 == (0.0, 0.0, -9.81)
    assert plant.mujoco_mount_xyaxes == (0.0, 0.0, -1.0, -1.0, 0.0, 0.0)


def test_scale_factors() -> None:
    plant = load_plant(PLANT)
    assert plant.link1.scale == 1.317 / 1.0425
    assert plant.link2.scale == 0.500 / 0.2938


def test_planar_izz_is_scaled_lzz_not_lyy(tmp_path: Path) -> None:
    plant = _cad_plant(tmp_path)
    assert plant.link1.i_planar_izz == plant.link1.inertia_used.izz
    assert plant.link2.i_planar_izz == plant.link2.inertia_used.izz
    assert plant.link1.inertia_used.izz == 0.0144 * plant.link1.scale
    assert plant.link2.inertia_used.izz == 0.0016 * plant.link2.scale
    # Spreadsheet 0.0201 / 0.00289 were s * Iyy; those are not the planar values.
    assert plant.link1.inertia_used.iyy == 0.0159 * plant.link1.scale
    assert abs(plant.link1.i_planar_izz - 0.0201) > 0.001
    assert abs(plant.link1.i_planar_izz - 0.01819) < 1e-5
    assert abs(plant.link2.i_planar_izz - 0.00272) < 1e-5


def test_yaml_used_block_matches_computed() -> None:
    plant = load_plant(PLANT)
    for link, name in ((plant.link1, "link1"), (plant.link2, "link2")):
        used = compute_used_block(plant.raw[name])
        assert used["scale"] == pytest.approx(link.scale)
        assert used["i_planar_izz"] == pytest.approx(link.i_planar_izz)
        for key, value in link.inertia_used.as_dict().items():
            assert used["inertia_com"][key] == pytest.approx(value)


def test_com_is_not_mass_scaled(tmp_path: Path) -> None:
    plant = _cad_plant(tmp_path)
    assert plant.link1.com_m[0] == plant.raw["link1"]["com_cad_m"][0]
    assert plant.link2.com_m[0] == plant.raw["link2"]["com_cad_m"][0]


def test_identified_link_values_override_cad() -> None:
    plant = load_plant(PLANT)
    assert plant.link2.com_m[0] == pytest.approx(plant.raw["link2"]["identified"]["com_x_m"])
    assert plant.link2.inertia_used.izz == pytest.approx(plant.raw["link2"]["identified"]["izz_com_kgm2"])
    assert plant.link1.inertia_used.izz == pytest.approx(plant.raw["link1"]["identified"]["izz_com_kgm2"])
    assert plant.link1.com_m[0] == plant.raw["link1"]["com_cad_m"][0]
    # the rest of the tensor is rescaled with izz, so the 3D inertia stays physically valid
    t = plant.link2.inertia_used
    assert t.ixx + t.iyy >= t.izz and t.iyy + t.izz >= t.ixx and t.ixx + t.izz >= t.iyy


def test_mjcf_contains_explicit_inertial_and_joint_to_joint() -> None:
    plant = load_plant(PLANT)
    xml = render_mjcf(plant)
    assert 'axis="0 0 1"' in xml
    assert "fullinertia=" in xml
    assert 'pos="0.335 0 0"' in xml
    assert 'fromto="0 0 0 0.335 0 0"' in xml
    assert 'fromto="0 0 0 0.2 0 0"' in xml
    assert f'ctrlrange="-{plant.tau_max_nm} {plant.tau_max_nm}"' in xml
    assert "link1-shoulder-joint.stl" in xml
    assert "link2-elbow-joint.stl" in xml
    assert 'gravity="0.0 0.0 -9.81"' in xml
    assert "shoulder_mount" in xml
    assert 'xyaxes="0 0 -1 -1 0 0"' in xml


def test_q0_hangs_along_world_minus_z() -> None:
    mujoco = pytest.importorskip("mujoco")
    from acrobat.plant_mjcf import write_mjcf

    plant = load_plant(PLANT)
    xml_path = write_mjcf(plant)
    model = mujoco.MjModel.from_xml_path(str(xml_path))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    distal = data.site_xpos[model.site("distal_joint").id]
    assert distal[2] == pytest.approx(-(plant.l1_m + plant.l2_m), abs=1e-6)
    assert distal[0] == pytest.approx(0.0, abs=1e-6)
    assert distal[1] == pytest.approx(0.0, abs=1e-6)
