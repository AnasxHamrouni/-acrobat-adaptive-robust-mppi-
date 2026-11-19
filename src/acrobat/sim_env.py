"""Simulation wrappers: delay FIFO, encoder, MuJoCo plant, planar twin."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from acrobat.dynamics import AcrobatDynamics
from acrobat.plant import AcrobatPlant, load_plant, sample_plant
from acrobat.plant_mjcf import write_mjcf

Array = np.ndarray


class DelayFIFO:
    """Hold commanded torque for ``n`` steps (n=0 is passthrough)."""

    def __init__(self, steps: int) -> None:
        if steps < 0:
            raise ValueError("delay steps must be >= 0")
        self.steps = int(steps)
        self._buf: deque[float] = deque([0.0] * self.steps, maxlen=self.steps or None)

    def reset(self) -> None:
        self._buf = deque([0.0] * self.steps, maxlen=self.steps or None)

    def push(self, value: float) -> float:
        if self.steps == 0:
            return float(value)
        applied = float(self._buf[0])
        self._buf.append(float(value))
        return applied

    def committed(self) -> np.ndarray:
        """Next applied torques (oldest first). Empty if delay is off."""
        if self.steps == 0:
            return np.zeros(0, dtype=float)
        return np.fromiter(self._buf, dtype=float, count=self.steps)


class EncoderModel:
    """Sample-and-hold, Gaussian count noise, 14-bit-style quantization."""

    def __init__(
        self,
        counts_per_rev: int,
        noise_std_counts: float,
        sample_dt_s: float,
        rng: np.random.Generator,
    ) -> None:
        self.counts_per_rev = int(counts_per_rev)
        self.noise_std_counts = float(noise_std_counts)
        self.sample_dt_s = float(sample_dt_s)
        self.quant = 2.0 * np.pi / float(self.counts_per_rev)
        self.rng = rng
        self._held = np.zeros(2)
        self._last_t = -np.inf

    def reset(self, q: Array, t: float = 0.0) -> Array:
        self._held = self._quantize(np.asarray(q, dtype=float), add_noise=False)
        self._last_t = t
        return self._held.copy()

    def measure(self, q: Array, t: float) -> Array:
        if t + 1e-12 < self._last_t or (t - self._last_t) >= self.sample_dt_s - 1e-12:
            self._held = self._quantize(np.asarray(q, dtype=float), add_noise=True)
            self._last_t = t
        return self._held.copy()

    def _quantize(self, q: Array, *, add_noise: bool) -> Array:
        counts = np.asarray(q, dtype=float) / self.quant
        if add_noise and self.noise_std_counts > 0.0:
            counts = counts + self.rng.normal(0.0, self.noise_std_counts, size=counts.shape)
        return np.round(counts) * self.quant


@dataclass
class StepResult:
    time: float
    q: Array
    qd: Array
    q_meas: Array
    u_cmd: float
    u_applied: float
    qdd: Array | None = None


class PlanarAcrobatEnv:
    """2D twin with the same delay / saturation / encoder pipeline as MuJoCo."""

    def __init__(
        self,
        plant: AcrobatPlant | None = None,
        *,
        delay: bool = True,
        encoder_noise: bool = True,
        seed: int | None = None,
        integrator: str = "semi_implicit",
    ) -> None:
        self.plant = plant if plant is not None else load_plant()
        self.model = AcrobatDynamics.from_plant(self.plant)
        self.dt = self.plant.effects.timestep_s
        self.integrator = integrator
        self.rng = np.random.default_rng(seed)
        delay_steps = self.plant.effects.delay_steps if delay else 0
        self.delay = DelayFIFO(delay_steps)
        enc = self.plant.effects.encoder
        self.encoder = EncoderModel(
            enc.counts_per_rev,
            enc.noise_std_counts if encoder_noise else 0.0,
            enc.sample_dt_s,
            self.rng,
        )
        self.t = 0.0
        self.x = np.zeros(4)

    def reset(self, q: Array | None = None, qd: Array | None = None) -> StepResult:
        q0 = np.zeros(2) if q is None else np.asarray(q, dtype=float)
        qd0 = np.zeros(2) if qd is None else np.asarray(qd, dtype=float)
        self.x = np.concatenate((q0, qd0))
        self.t = 0.0
        self.delay.reset()
        q_meas = self.encoder.reset(q0, self.t)
        return StepResult(
            time=self.t,
            q=q0.copy(),
            qd=qd0.copy(),
            q_meas=q_meas,
            u_cmd=0.0,
            u_applied=0.0,
            qdd=np.zeros(2),
        )

    def step(self, u_cmd: float) -> StepResult:
        delayed = self.delay.push(float(u_cmd))
        applied = float(self.model.apply_input(delayed, self.x[2:]))
        qdd = self.model.accelerations(self.x[:2], self.x[2:], applied)
        self.x = self.model.step(self.x, applied, self.dt, method=self.integrator)
        self.t += self.dt
        q_meas = self.encoder.measure(self.x[:2], self.t)
        return StepResult(
            time=self.t,
            q=self.x[:2].copy(),
            qd=self.x[2:].copy(),
            q_meas=q_meas,
            u_cmd=float(u_cmd),
            u_applied=applied,
            qdd=qdd,
        )


class AcrobatEnv:
    """MuJoCo evaluation plant. Delay / gain / encoder live in Python, not MJCF."""

    def __init__(
        self,
        plant: AcrobatPlant | None = None,
        *,
        delay: bool = True,
        encoder_noise: bool = True,
        sample: bool = False,
        seed: int | None = None,
        xml_path: Path | None = None,
    ) -> None:
        try:
            import mujoco
        except ImportError as exc:
            raise ImportError("MuJoCo is required for AcrobatEnv. pip install -e '.[sim]'") from exc
        self._mujoco = mujoco
        base = plant if plant is not None else load_plant()
        rng = np.random.default_rng(seed)
        self.plant = sample_plant(base, rng) if sample else base
        self.dynamics = AcrobatDynamics.from_plant(self.plant)
        self.dt = self.plant.effects.timestep_s
        self.rng = rng
        path = write_mjcf(self.plant, xml_path)
        self.mj_model = mujoco.MjModel.from_xml_path(str(path))
        self.mj_data = mujoco.MjData(self.mj_model)
        delay_steps = self.plant.effects.delay_steps if delay else 0
        self.delay = DelayFIFO(delay_steps)
        enc = self.plant.effects.encoder
        self.encoder = EncoderModel(
            enc.counts_per_rev,
            enc.noise_std_counts if encoder_noise else 0.0,
            enc.sample_dt_s,
            self.rng,
        )
        self.t = 0.0

    @property
    def q(self) -> Array:
        return np.array(self.mj_data.qpos[:2], dtype=float)

    @property
    def qd(self) -> Array:
        return np.array(self.mj_data.qvel[:2], dtype=float)

    def reset(self, q: Array | None = None, qd: Array | None = None) -> StepResult:
        mujoco = self._mujoco
        mujoco.mj_resetData(self.mj_model, self.mj_data)
        q0 = np.zeros(2) if q is None else np.asarray(q, dtype=float)
        qd0 = np.zeros(2) if qd is None else np.asarray(qd, dtype=float)
        self.mj_data.qpos[:2] = q0
        self.mj_data.qvel[:2] = qd0
        mujoco.mj_forward(self.mj_model, self.mj_data)
        self.t = 0.0
        self.delay.reset()
        q_meas = self.encoder.reset(q0, self.t)
        return StepResult(
            time=self.t,
            q=q0.copy(),
            qd=qd0.copy(),
            q_meas=q_meas,
            u_cmd=0.0,
            u_applied=0.0,
            qdd=np.array(self.mj_data.qacc[:2], dtype=float),
        )

    def step(self, u_cmd: float) -> StepResult:
        delayed = self.delay.push(float(u_cmd))
        applied = float(self.dynamics.apply_input(delayed, self.qd))
        self.mj_data.ctrl[0] = applied
        # MJCF holds the viscous and Coulomb parts (damping / frictionloss); the
        # velocity-strengthening term has no MJCF form, so it is applied as a force.
        self.mj_data.qfrc_applied[:2] = -self.dynamics.stribeck_force(self.qd)
        self._mujoco.mj_step(self.mj_model, self.mj_data)
        self.t += self.dt
        q = self.q
        qd = self.qd
        q_meas = self.encoder.measure(q, self.t)
        return StepResult(
            time=self.t,
            q=q,
            qd=qd,
            q_meas=q_meas,
            u_cmd=float(u_cmd),
            u_applied=applied,
            qdd=np.array(self.mj_data.qacc[:2], dtype=float),
        )

    def forward_qdd(self, q: Array, qd: Array, u_applied: float) -> Array:
        """Set state/ctrl and return MuJoCo qacc (no time advance)."""
        self.mj_data.qpos[:2] = np.asarray(q, dtype=float)
        self.mj_data.qvel[:2] = np.asarray(qd, dtype=float)
        self.mj_data.ctrl[0] = float(u_applied)
        self._mujoco.mj_forward(self.mj_model, self.mj_data)
        return np.array(self.mj_data.qacc[:2], dtype=float)


def match_accelerations(
    plant: AcrobatPlant | None = None,
    *,
    n: int = 24,
    seed: int = 0,
    xml_path: Path | None = None,
) -> dict[str, Any]:
    """Compare 2D qdd to MuJoCo qacc with delay/friction/gain off."""
    base = plant if plant is not None else load_plant()
    from dataclasses import replace

    clean = replace(
        base,
        effects=replace(
            base.effects,
            delay_s=0.0,
            torque_gain=1.0,
            belt_efficiency=1.0,
            damping_shoulder_nms_rad=0.0,
            damping_elbow_nms_rad=0.0,
            coulomb_shoulder_nm=0.0,
            coulomb_elbow_nm=0.0,
            backlash_rad=0.0,
            damping_motor_nms_rad=0.0,
            coulomb_motor_nm=0.0,
            stribeck_elbow_nm=0.0,
            stribeck_motor_nm=0.0,
        ),
        torque_speed_rad_s=(),
        torque_speed_nm=(),
    )
    dyn = AcrobatDynamics.from_plant(clean)
    env = AcrobatEnv(clean, delay=False, encoder_noise=False, xml_path=xml_path, seed=seed)
    rng = np.random.default_rng(seed)
    q = rng.uniform(-0.8, 0.8, size=(n, 2))
    qd = rng.uniform(-1.5, 1.5, size=(n, 2))
    u = rng.uniform(-clean.tau_max_nm, clean.tau_max_nm, size=n)
    err = np.empty((n, 2))
    for i in range(n):
        qdd_2d = dyn.accelerations(q[i], qd[i], u[i])
        qdd_mj = env.forward_qdd(q[i], qd[i], float(u[i]))
        err[i] = qdd_2d - qdd_mj
    rms = float(np.sqrt(np.mean(err**2)))
    return {
        "rms": rms,
        "max_abs": float(np.max(np.abs(err))),
        "err": err,
        "q": q,
        "qd": qd,
        "u": u,
    }
