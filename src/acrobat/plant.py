"""Load Acrobat plant YAML and apply uniform-density inertia scaling."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import yaml

TENSOR_KEYS = ("ixx", "iyy", "izz", "ixy", "ixz", "iyz")
STATUS_TAGS = frozenset({"identified", "datasheet", "engineering_bound", "unidentified"})

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PLANT_PATH = REPO_ROOT / "params" / "acrobat_plant.yaml"


class PlantError(ValueError):
    """Invalid plant YAML or CAD / scale masses."""


@dataclass(frozen=True)
class InertiaTensor:
    ixx: float
    iyy: float
    izz: float
    ixy: float
    ixz: float
    iyz: float

    def as_dict(self) -> dict[str, float]:
        return {key: float(getattr(self, key)) for key in TENSOR_KEYS}

    def scaled(self, scale: float) -> InertiaTensor:
        return InertiaTensor(**{key: scale * getattr(self, key) for key in TENSOR_KEYS})

    def mujoco_fullinertia(self) -> str:
        """MuJoCo fullinertia attribute: Ixx Iyy Izz Ixy Ixz Iyz."""
        return (
            f"{self.ixx:.12g} {self.iyy:.12g} {self.izz:.12g} "
            f"{self.ixy:.12g} {self.ixz:.12g} {self.iyz:.12g}"
        )


@dataclass(frozen=True)
class LinkInertial:
    name: str
    frame: str
    mass_scale_kg: float
    mass_cad_kg: float
    scale: float
    com_m: tuple[float, float, float]
    inertia_cad: InertiaTensor
    inertia_used: InertiaTensor

    @property
    def i_planar_izz(self) -> float:
        return self.inertia_used.izz

    @property
    def lc_m(self) -> float:
        """Planar CoM distance along +X (joint CS)."""
        return float(self.com_m[0])


@dataclass(frozen=True)
class EncoderEffects:
    counts_per_rev: int
    noise_std_counts: float
    sample_dt_s: float

    @property
    def quant_rad(self) -> float:
        return 2.0 * np.pi / float(self.counts_per_rev)

    @property
    def noise_std_rad(self) -> float:
        return self.noise_std_counts * self.quant_rad


@dataclass(frozen=True)
class PlantEffects:
    timestep_s: float
    delay_s: float
    torque_gain: float
    belt_efficiency: float
    damping_shoulder_nms_rad: float
    damping_elbow_nms_rad: float
    coulomb_shoulder_nm: float
    coulomb_elbow_nm: float
    coulomb_tanh_eps_rad_s: float
    backlash_rad: float
    encoder: EncoderEffects
    damping_motor_nms_rad: float = 0.0
    coulomb_motor_nm: float = 0.0
    # Velocity-strengthening term f_s * exp(-(v/v_s)^2) * tanh(v/eps) added to the elbow and
    # motor-shaft friction (eps = coulomb_tanh_eps_rad_s) (f_s < 0: friction lower at low speed than the Coulomb level).
    stribeck_elbow_nm: float = 0.0
    stribeck_motor_nm: float = 0.0
    stribeck_speed_rad_s: float = 1.0

    @property
    def delay_steps(self) -> int:
        return int(round(self.delay_s / self.timestep_s))

    @property
    def transmission_gain(self) -> float:
        return self.torque_gain * self.belt_efficiency


@dataclass(frozen=True)
class Bound:
    low: float
    high: float
    status: str

    def sample(self, rng: np.random.Generator) -> float:
        if self.high < self.low:
            raise PlantError(f"uncertainty bound high < low: {self}")
        return float(rng.uniform(self.low, self.high))


@dataclass(frozen=True)
class PlantUncertainty:
    mass_rel: Bound
    lc_abs_m: Bound
    izz1_rel: Bound
    izz2_rel: Bound
    damping_nms_rad: Bound
    coulomb_nm: Bound
    delay_s: Bound
    torque_gain: Bound
    belt_efficiency: Bound
    backlash_rad: Bound
    # Optional per-joint friction ranges (absolute values). When present they replace the
    # shared ``damping_nms_rad`` / ``coulomb_nm`` ranges in ``sample_plant``; the shared
    # ranges stay as the search bounds of the passive friction fit.
    per_joint: dict[str, Bound] = field(default_factory=dict)


@dataclass(frozen=True)
class AcrobatPlant:
    raw: dict[str, Any]
    l1_m: float
    l2_m: float
    link1: LinkInertial
    link2: LinkInertial
    tau_max_nm: float
    delay_mean_s: float
    delay_robust_s: float
    gravity_world_m_s2: tuple[float, float, float]
    mujoco_gravity_m_s2: tuple[float, float, float]
    mujoco_mount_xyaxes: tuple[float, float, float, float, float, float]
    belt_ratio: float
    effects: PlantEffects
    uncertainty: PlantUncertainty
    drive: str = "direct"
    rotor_inertia_kgm2: float = 0.0
    # Measured torque-speed limit of the drive: largest motor torque (N·m) the drive delivers
    # *along* the motor-shaft motion at |w_m| = torque_speed_rad_s[i] (linear in between, 0 beyond
    # the last point). Braking against the motion is limited only by tau_max_nm. Empty = off.
    torque_speed_rad_s: tuple[float, ...] = ()
    torque_speed_nm: tuple[float, ...] = ()

    @property
    def g(self) -> float:
        return float(self.gravity_world_m_s2[0])

    @property
    def m1(self) -> float:
        return self.link1.mass_scale_kg

    @property
    def m2(self) -> float:
        return self.link2.mass_scale_kg

    @property
    def lc1(self) -> float:
        return self.link1.lc_m

    @property
    def lc2(self) -> float:
        return self.link2.lc_m

    @property
    def izz1(self) -> float:
        return self.link1.i_planar_izz

    @property
    def izz2(self) -> float:
        return self.link2.i_planar_izz


def load_plant(path: Path | None = None) -> AcrobatPlant:
    plant_path = Path(path) if path is not None else DEFAULT_PLANT_PATH
    with plant_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise PlantError(f"plant file is not a mapping: {plant_path}")
    geometry = _mapping(raw, "geometry")
    actuator = _mapping(raw, "actuator")
    frames = _mapping(raw, "frames")
    transmission = _mapping(raw, "transmission")
    gravity = _vec3(frames["gravity_world_m_s2"])
    mujoco = _mapping(frames, "mujoco")
    mount = mujoco["mount_xyaxes"]
    if not isinstance(mount, (list, tuple)) or len(mount) != 6:
        raise PlantError("frames.mujoco.mount_xyaxes must have 6 components")
    drive = str(transmission.get("drive", "direct"))
    if drive not in ("direct", "remote"):
        raise PlantError(f"transmission.drive must be 'direct' or 'remote', got {drive!r}")
    rotor_inertia = float(actuator.get("rotor_inertia_kgm2", 0.0))
    if rotor_inertia < 0.0:
        raise PlantError("actuator.rotor_inertia_kgm2 must be >= 0")
    ts_speed: tuple[float, ...] = ()
    ts_torque: tuple[float, ...] = ()
    tsl = actuator.get("torque_speed_limit")
    if tsl:
        k = float(actuator["torque_per_count_nm"])
        ts_speed = tuple(float(v) for v in tsl["speed_rad_s"])
        ts_torque = tuple(k * float(v) for v in tsl["current_counts"])
        if len(ts_speed) != len(ts_torque) or len(ts_speed) < 2:
            raise PlantError("actuator.torque_speed_limit needs matching speed_rad_s and current_counts (>= 2 points)")
        if ts_speed[0] != 0.0 or any(b <= a for a, b in zip(ts_speed, ts_speed[1:])):
            raise PlantError("actuator.torque_speed_limit.speed_rad_s must start at 0 and increase")
        if any(t < 0.0 for t in ts_torque):
            raise PlantError("actuator.torque_speed_limit.current_counts must be >= 0")
    return AcrobatPlant(
        raw=raw,
        l1_m=float(geometry["l1_m"]),
        l2_m=float(geometry["l2_m"]),
        link1=_link_inertial(_mapping(raw, "link1")),
        link2=_link_inertial(_mapping(raw, "link2")),
        tau_max_nm=float(actuator["tau_max_nm"]),
        delay_mean_s=float(actuator["delay_mean_s"]),
        delay_robust_s=float(actuator["delay_robust_s"]),
        gravity_world_m_s2=gravity,
        mujoco_gravity_m_s2=_vec3(mujoco["gravity_m_s2"]),
        mujoco_mount_xyaxes=tuple(float(v) for v in mount),
        belt_ratio=float(transmission["belt_ratio"]),
        effects=_effects(_mapping(raw, "effects")),
        uncertainty=_uncertainty(_mapping(raw, "uncertainty")),
        drive=drive,
        rotor_inertia_kgm2=rotor_inertia,
        torque_speed_rad_s=ts_speed,
        torque_speed_nm=ts_torque,
    )


def sample_plant(
    plant: AcrobatPlant,
    rng: np.random.Generator | None = None,
    *,
    seed: int | None = None,
) -> AcrobatPlant:
    """Draw a true-plant instance from ``uncertainty`` (evaluation plant)."""
    if rng is None:
        rng = np.random.default_rng(seed)
    u = plant.uncertainty
    m1 = plant.m1 * u.mass_rel.sample(rng)
    m2 = plant.m2 * u.mass_rel.sample(rng)
    com1 = (plant.lc1 + u.lc_abs_m.sample(rng), plant.link1.com_m[1], plant.link1.com_m[2])
    com2 = (plant.lc2 + u.lc_abs_m.sample(rng), plant.link2.com_m[1], plant.link2.com_m[2])
    i1 = plant.link1.inertia_used.scaled(u.izz1_rel.sample(rng))
    i2 = plant.link2.inertia_used.scaled(u.izz2_rel.sample(rng))
    def draw(key: str, shared: Bound) -> float:
        return u.per_joint.get(key, shared).sample(rng)

    damp1 = draw("damping_shoulder_nms_rad", u.damping_nms_rad)
    damp2 = draw("damping_elbow_nms_rad", u.damping_nms_rad)
    fc1 = draw("coulomb_shoulder_nm", u.coulomb_nm)
    fc2 = draw("coulomb_elbow_nm", u.coulomb_nm)
    eff = plant.effects
    dm = u.per_joint["damping_motor_nms_rad"].sample(rng) if "damping_motor_nms_rad" in u.per_joint else eff.damping_motor_nms_rad
    fm = u.per_joint["coulomb_motor_nm"].sample(rng) if "coulomb_motor_nm" in u.per_joint else eff.coulomb_motor_nm

    def _scaled(fs: float, fc_new: float, fc_nom: float) -> float:
        # keep the friction shape: the velocity-strengthening term scales with the Coulomb level,
        # so the low-speed friction fc + fs never turns negative
        return fs * fc_new / fc_nom if fc_nom > 0.0 else 0.0
    effects = replace(
        plant.effects,
        delay_s=u.delay_s.sample(rng),
        torque_gain=u.torque_gain.sample(rng),
        belt_efficiency=u.belt_efficiency.sample(rng),
        damping_shoulder_nms_rad=damp1,
        damping_elbow_nms_rad=damp2,
        coulomb_shoulder_nm=fc1,
        coulomb_elbow_nm=fc2,
        damping_motor_nms_rad=dm,
        coulomb_motor_nm=fm,
        stribeck_elbow_nm=_scaled(eff.stribeck_elbow_nm, fc2, eff.coulomb_elbow_nm),
        stribeck_motor_nm=_scaled(eff.stribeck_motor_nm, fm, eff.coulomb_motor_nm),
        backlash_rad=u.backlash_rad.sample(rng),
    )
    return replace(
        plant,
        link1=replace(plant.link1, mass_scale_kg=m1, com_m=com1, inertia_used=i1),
        link2=replace(plant.link2, mass_scale_kg=m2, com_m=com2, inertia_used=i2),
        effects=effects,
    )


def compute_used_block(link: Mapping[str, Any]) -> dict[str, Any]:
    inertial = _link_inertial(link)
    com = inertial.com_m
    return {
        "mass_kg": inertial.mass_scale_kg,
        "scale": inertial.scale,
        "com_m": [com[0], com[1], com[2]],
        "inertia_com": inertial.inertia_used.as_dict(),
        "i_planar_izz": inertial.i_planar_izz,
    }


def apply_used_blocks(raw: dict[str, Any]) -> dict[str, Any]:
    updated = dict(raw)
    for name in ("link1", "link2"):
        link = dict(_mapping(raw, name))
        link["used"] = compute_used_block(link)
        updated[name] = link
    return updated


def _effects(raw: Mapping[str, Any]) -> PlantEffects:
    encoder = _mapping(raw, "encoder")
    timestep = float(raw["timestep_s"])
    if timestep <= 0.0:
        raise PlantError("effects.timestep_s must be > 0")
    return PlantEffects(
        timestep_s=timestep,
        delay_s=float(raw["delay_s"]),
        torque_gain=float(raw["torque_gain"]),
        belt_efficiency=float(raw["belt_efficiency"]),
        damping_shoulder_nms_rad=float(raw["damping_shoulder_nms_rad"]),
        damping_elbow_nms_rad=float(raw["damping_elbow_nms_rad"]),
        coulomb_shoulder_nm=float(raw["coulomb_shoulder_nm"]),
        coulomb_elbow_nm=float(raw["coulomb_elbow_nm"]),
        coulomb_tanh_eps_rad_s=float(raw["coulomb_tanh_eps_rad_s"]),
        backlash_rad=float(raw["backlash_rad"]),
        damping_motor_nms_rad=float(raw.get("damping_motor_nms_rad", 0.0)),
        coulomb_motor_nm=float(raw.get("coulomb_motor_nm", 0.0)),
        stribeck_elbow_nm=float(raw.get("stribeck_elbow_nm", 0.0)),
        stribeck_motor_nm=float(raw.get("stribeck_motor_nm", 0.0)),
        stribeck_speed_rad_s=float(raw.get("stribeck_speed_rad_s", 1.0)),
        encoder=EncoderEffects(
            counts_per_rev=int(encoder["counts_per_rev"]),
            noise_std_counts=float(encoder["noise_std_counts"]),
            sample_dt_s=float(encoder["sample_dt_s"]),
        ),
    )


def _uncertainty(raw: Mapping[str, Any]) -> PlantUncertainty:
    return PlantUncertainty(
        mass_rel=_bound(raw, "mass_rel"),
        lc_abs_m=_bound(raw, "lc_abs_m"),
        izz1_rel=_bound(raw, "izz1_rel"),
        izz2_rel=_bound(raw, "izz2_rel"),
        damping_nms_rad=_bound(raw, "damping_nms_rad"),
        coulomb_nm=_bound(raw, "coulomb_nm"),
        delay_s=_bound(raw, "delay_s"),
        torque_gain=_bound(raw, "torque_gain"),
        belt_efficiency=_bound(raw, "belt_efficiency"),
        backlash_rad=_bound(raw, "backlash_rad"),
        per_joint={key: _bound(raw, key) for key in PER_JOINT_FRICTION_KEYS if key in raw},
    )


PER_JOINT_FRICTION_KEYS = (
    "damping_shoulder_nms_rad",
    "damping_elbow_nms_rad",
    "coulomb_shoulder_nm",
    "coulomb_elbow_nm",
    "damping_motor_nms_rad",
    "coulomb_motor_nm",
)


def _bound(raw: Mapping[str, Any], key: str) -> Bound:
    item = _mapping(raw, key)
    status = str(item["status"])
    if status not in STATUS_TAGS:
        raise PlantError(f"uncertainty.{key}.status must be one of {sorted(STATUS_TAGS)}")
    return Bound(low=float(item["low"]), high=float(item["high"]), status=status)


def _keep_triangle_inequality(t: InertiaTensor, margin: float = 1e-6) -> InertiaTensor:
    """A flat link sits exactly on I_a <= I_b + I_c (e.g. iyy = ixx + izz); rounding can break it
    and MuJoCo then refuses the model. Pull the largest diagonal term just inside the limit."""
    vals = {"ixx": t.ixx, "iyy": t.iyy, "izz": t.izz}
    for name in vals:
        others = sum(v for n, v in vals.items() if n != name)
        if vals[name] >= others * (1.0 - margin):
            vals[name] = others * (1.0 - margin)
    return replace(t, **vals) if vals != {"ixx": t.ixx, "iyy": t.iyy, "izz": t.izz} else t


def _link_inertial(link: Mapping[str, Any]) -> LinkInertial:
    mass_scale = float(link["mass_scale_kg"])
    mass_cad = float(link["mass_cad_kg"])
    if mass_cad <= 0.0:
        raise PlantError(f"{link.get('name', 'link')}: mass_cad_kg must be > 0")
    if mass_scale <= 0.0:
        raise PlantError(f"{link.get('name', 'link')}: mass_scale_kg must be > 0")
    scale = mass_scale / mass_cad
    com = _vec3(link["com_cad_m"])
    inertia_cad = _tensor(link["inertia_com_cad"])
    inertia_used = inertia_cad.scaled(scale)
    ident = link.get("identified")
    if isinstance(ident, Mapping) and ident.get("apply", True):
        # Identified on the rig: overrides the CAD centre-of-mass distance along the link and the
        # planar inertia about the CoM. The whole tensor is rescaled so its izz matches (2D model).
        if "com_x_m" in ident:
            com = (float(ident["com_x_m"]), com[1], com[2])
        if "izz_com_kgm2" in ident:
            target = float(ident["izz_com_kgm2"])
            if target <= 0.0:
                raise PlantError(f"{link.get('name', 'link')}: identified izz_com_kgm2 must be > 0")
            inertia_used = inertia_used.scaled(target / inertia_used.izz)
    inertia_used = _keep_triangle_inequality(inertia_used)
    return LinkInertial(
        name=str(link.get("name", "")),
        frame=str(link.get("frame", "")),
        mass_scale_kg=mass_scale,
        mass_cad_kg=mass_cad,
        scale=scale,
        com_m=com,
        inertia_cad=inertia_cad,
        inertia_used=inertia_used,
    )


def _mapping(raw: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = raw.get(key)
    if not isinstance(value, Mapping):
        raise PlantError(f"missing mapping '{key}'")
    return value


def _vec3(value: Any) -> tuple[float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise PlantError("expected a 3-vector")
    return (float(value[0]), float(value[1]), float(value[2]))


def _tensor(value: Any) -> InertiaTensor:
    if not isinstance(value, Mapping):
        raise PlantError("inertia tensor must be a mapping")
    missing = [key for key in TENSOR_KEYS if key not in value]
    if missing:
        raise PlantError(f"inertia tensor missing {missing}")
    return InertiaTensor(**{key: float(value[key]) for key in TENSOR_KEYS})
