"""Planar underactuated Acrobat dynamics (plant-frame hanging q=0)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from acrobat.plant import AcrobatPlant

Array = np.ndarray


def _as_batch_state(x: Array) -> tuple[Array, bool]:
    x = np.asarray(x, dtype=float)
    if x.shape == (4,):
        return x[None, :], True
    if x.ndim == 2 and x.shape[-1] == 4:
        return x, False
    raise ValueError(f"expected state shape (4,) or (N, 4), got {x.shape}")


def _as_batch_u(u: Array, n: int) -> Array:
    u = np.asarray(u, dtype=float)
    if u.shape == ():
        return np.full((n,), float(u))
    if u.shape == (1,) and n == 1:
        return u.reshape(n)
    if u.shape == (n,):
        return u
    if u.shape == (n, 1):
        return u[:, 0]
    raise ValueError(f"expected u shape (), (N,) matching N={n}, got {u.shape}")


DRIVES = ("direct", "remote")


@dataclass(frozen=True)
class AcrobatDynamics:
    """2D acrobot: M qdd + C qd + G + F = B u_applied.

    ``u_applied`` is the drive torque referred to the elbow pulley.

    * ``drive="direct"``: motor at the elbow, carried by link 1. B = [0, 1].
    * ``drive="remote"``: motor on the chassis, belt to a pulley fixed to link 2.
      The motor angle is q1 + n·q2 (n = ``belt_ratio``), so B = [1/n, 1].

    The rotor spins at q1 + n·q2 in both cases, so ``rotor_inertia`` adds
    J·a·aᵀ to M with a = [1, n]. Motor drag acts on the motor shaft speed
    relative to its stator: c·q̇ with c = [0, n] (direct) or [1, n] (remote).
    """

    m1: float
    m2: float
    l1: float
    lc1: float
    lc2: float
    izz1: float
    izz2: float
    g: float
    b1: float = 0.0
    b2: float = 0.0
    fc1: float = 0.0
    fc2: float = 0.0
    coulomb_eps: float = 0.05
    tau_max: float = 3.5
    transmission_gain: float = 1.0
    belt_ratio: float = 1.0
    backlash_rad: float = 0.0
    drive: str = "direct"
    rotor_inertia: float = 0.0
    motor_damping: float = 0.0
    motor_coulomb: float = 0.0
    fs2: float = 0.0
    fsm: float = 0.0
    stribeck_vs: float = 1.0
    # Measured torque-speed limit (see AcrobatPlant): |w_m| breakpoints and largest torque along
    # the motion at each (N·m, before transmission gain). Empty = off.
    ts_speed: tuple[float, ...] = ()
    ts_torque: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        if self.drive not in DRIVES:
            raise ValueError(f"drive must be one of {DRIVES}, got {self.drive!r}")
        if self.belt_ratio <= 0.0:
            raise ValueError("belt_ratio must be positive")
        if self.rotor_inertia < 0.0:
            raise ValueError("rotor_inertia must be >= 0")
        if self.stribeck_vs <= 0.0:
            raise ValueError("stribeck_vs must be positive")

    @property
    def input_vector(self) -> Array:
        """B acting on the elbow-referenced drive torque."""
        if self.drive == "remote":
            return np.array([1.0 / self.belt_ratio, 1.0])
        return np.array([0.0, 1.0])

    @property
    def motor_shaft_vector(self) -> Array:
        """c such that motor shaft speed relative to its stator is c·q̇."""
        n = self.belt_ratio
        return np.array([1.0, n]) if self.drive == "remote" else np.array([0.0, n])

    @property
    def rotor_vector(self) -> Array:
        """a such that the rotor's absolute angular speed is a·q̇."""
        return np.array([1.0, self.belt_ratio])

    @classmethod
    def from_plant(cls, plant: AcrobatPlant) -> AcrobatDynamics:
        effects = plant.effects
        return cls(
            m1=plant.m1,
            m2=plant.m2,
            l1=plant.l1_m,
            lc1=plant.lc1,
            lc2=plant.lc2,
            izz1=plant.izz1,
            izz2=plant.izz2,
            g=plant.g,
            b1=effects.damping_shoulder_nms_rad,
            b2=effects.damping_elbow_nms_rad,
            fc1=effects.coulomb_shoulder_nm,
            fc2=effects.coulomb_elbow_nm,
            coulomb_eps=effects.coulomb_tanh_eps_rad_s,
            tau_max=plant.tau_max_nm,
            transmission_gain=effects.transmission_gain,
            belt_ratio=plant.belt_ratio,
            backlash_rad=effects.backlash_rad,
            drive=plant.drive,
            rotor_inertia=plant.rotor_inertia_kgm2,
            motor_damping=effects.damping_motor_nms_rad,
            motor_coulomb=effects.coulomb_motor_nm,
            fs2=effects.stribeck_elbow_nm,
            fsm=effects.stribeck_motor_nm,
            stribeck_vs=effects.stribeck_speed_rad_s,
            ts_speed=tuple(plant.torque_speed_rad_s),
            ts_torque=tuple(plant.torque_speed_nm),
        )

    def mass_matrix(self, q: Array) -> Array:
        """M(q), shape (2, 2) or (N, 2, 2)."""
        q = np.asarray(q, dtype=float)
        squeeze = q.shape == (2,)
        if squeeze:
            q = q[None, :]
        q2 = q[..., 1]
        c2 = np.cos(q2)
        m11 = (
            self.izz1
            + self.izz2
            + self.m1 * self.lc1**2
            + self.m2 * (self.l1**2 + self.lc2**2 + 2.0 * self.l1 * self.lc2 * c2)
        )
        m12 = self.izz2 + self.m2 * (self.lc2**2 + self.l1 * self.lc2 * c2)
        m22 = np.full_like(m11, self.izz2 + self.m2 * self.lc2**2)
        if self.rotor_inertia > 0.0:
            n = self.belt_ratio
            m11 = m11 + self.rotor_inertia
            m12 = m12 + self.rotor_inertia * n
            m22 = m22 + self.rotor_inertia * n * n
        mass = np.stack(
            (
                np.stack((m11, m12), axis=-1),
                np.stack((m12, m22), axis=-1),
            ),
            axis=-2,
        )
        return mass[0] if squeeze else mass

    def coriolis(self, q: Array, qd: Array) -> Array:
        """C(q, qd) qd, shape (2,) or (N, 2)."""
        q = np.asarray(q, dtype=float)
        qd = np.asarray(qd, dtype=float)
        squeeze = q.shape == (2,)
        if squeeze:
            q = q[None, :]
            qd = qd[None, :]
        q2 = q[..., 1]
        dq1 = qd[..., 0]
        dq2 = qd[..., 1]
        h = -self.m2 * self.l1 * self.lc2 * np.sin(q2)
        tau = np.stack((h * (2.0 * dq1 * dq2 + dq2**2), -h * dq1**2), axis=-1)
        return tau[0] if squeeze else tau

    def gravity(self, q: Array) -> Array:
        """G(q), shape (2,) or (N, 2). Zero at hang q=0."""
        q = np.asarray(q, dtype=float)
        squeeze = q.shape == (2,)
        if squeeze:
            q = q[None, :]
        q1 = q[..., 0]
        q12 = q[..., 0] + q[..., 1]
        g1 = self.g * (
            self.m1 * self.lc1 * np.sin(q1)
            + self.m2 * (self.l1 * np.sin(q1) + self.lc2 * np.sin(q12))
        )
        g2 = self.g * self.m2 * self.lc2 * np.sin(q12)
        tau = np.stack((g1, g2), axis=-1)
        return tau[0] if squeeze else tau

    def stribeck(self, v: Array, fs: float) -> Array:
        """Velocity-strengthening term f_s·exp(-(v/v_s)²)·tanh(v/ε), ε = ``coulomb_eps``.

        The same sign smoothing as the Coulomb term keeps the friction passive: with
        fc + f_s > 0 the sum is tanh(v/ε)·(fc + f_s·exp(...)), never against the motion's sign.
        (The identification used tanh(v/0.02) here, which made friction slightly negative
        below ~0.03 rad/s; held-out prediction is identical with ε = 0.05.)
        """
        eps = max(self.coulomb_eps, 1e-9)
        return fs * np.exp(-((v / self.stribeck_vs) ** 2)) * np.tanh(v / eps)

    def stribeck_force(self, qd: Array) -> Array:
        """Generalized force of the velocity-strengthening terms alone (part of ``friction``)."""
        qd = np.asarray(qd, dtype=float)
        out = np.zeros_like(qd)
        if self.fs2 != 0.0:
            out[..., 1] += self.stribeck(qd[..., 1], self.fs2)
        if self.fsm != 0.0:
            c = self.motor_shaft_vector
            out = out + self.stribeck(qd @ c, self.fsm)[..., None] * c
        return out

    def friction(self, qd: Array) -> Array:
        """Joint and motor-shaft viscous + smooth Coulomb (+ velocity-strengthening), shape (2,) or (N, 2)."""
        qd = np.asarray(qd, dtype=float)
        squeeze = qd.shape == (2,)
        if squeeze:
            qd = qd[None, :]
        eps = max(self.coulomb_eps, 1e-9)
        f1 = self.b1 * qd[..., 0] + self.fc1 * np.tanh(qd[..., 0] / eps)
        f2 = self.b2 * qd[..., 1] + self.fc2 * np.tanh(qd[..., 1] / eps)
        if self.fs2 != 0.0:
            f2 = f2 + self.stribeck(qd[..., 1], self.fs2)
        tau = np.stack((f1, f2), axis=-1)
        if self.motor_damping != 0.0 or self.motor_coulomb != 0.0 or self.fsm != 0.0:
            c = self.motor_shaft_vector
            speed = qd @ c
            drag = self.motor_damping * speed + self.motor_coulomb * np.tanh(speed / eps)
            if self.fsm != 0.0:
                drag = drag + self.stribeck(speed, self.fsm)
            tau = tau + drag[..., None] * c
        return tau[0] if squeeze else tau

    def torque_limit_along(self, w_m: Array) -> Array:
        """Largest torque the drive delivers along a motor-shaft speed w_m (N·m, nominal gain)."""
        return np.interp(np.abs(w_m), self.ts_speed, self.ts_torque, right=0.0)

    def apply_input(self, u: Array, qd: Array | None = None) -> Array:
        """Commanded motor torque → elbow-referenced drive torque after gain, backlash deadzone, limits.

        With ``qd`` and a torque-speed table, the torque *along* the motor-shaft motion is limited
        to gain·table(|w_m|) (measured 19 Nov 2026); braking against the motion is limited only by
        ``tau_max``. Without ``qd`` only the ``tau_max`` clip applies.
        """
        u = np.asarray(u, dtype=float)
        applied = self.transmission_gain * self.belt_ratio * u
        if self.backlash_rad > 0.0:
            thresh = 0.05 * self.tau_max * (self.backlash_rad / 0.02)
            applied = np.where(np.abs(applied) < thresh, 0.0, applied)
        if qd is not None and len(self.ts_speed) >= 2:
            w_m = np.asarray(qd, dtype=float) @ self.motor_shaft_vector
            lim = self.transmission_gain * self.belt_ratio * self.torque_limit_along(w_m)
            hi = np.where(w_m >= 0.0, lim, np.inf)
            lo = np.where(w_m <= 0.0, -lim, -np.inf)
            applied = np.minimum(np.maximum(applied, lo), hi)
        return np.clip(applied, -self.tau_max, self.tau_max)

    def accelerations(self, q: Array, qd: Array, u: Array) -> Array:
        """qdd, shape (2,) or (N, 2). ``u`` is already the applied drive torque."""
        q = np.asarray(q, dtype=float)
        qd = np.asarray(qd, dtype=float)
        squeeze = q.shape == (2,)
        if squeeze:
            q = q[None, :]
            qd = qd[None, :]
        n = q.shape[0]
        u_b = _as_batch_u(np.asarray(u, dtype=float), n)
        mass = self.mass_matrix(q)
        rhs = -self.coriolis(q, qd) - self.gravity(q) - self.friction(qd)
        rhs = rhs + u_b[:, None] * self.input_vector
        qdd = np.linalg.solve(mass, rhs[..., None])[..., 0]
        return qdd[0] if squeeze else qdd

    def accelerations_from_command(self, q: Array, qd: Array, u_cmd: Array) -> Array:
        return self.accelerations(q, qd, self.apply_input(u_cmd, qd))

    def potential(self, q: Array) -> Array:
        q = np.asarray(q, dtype=float)
        squeeze = q.shape == (2,)
        if squeeze:
            q = q[None, :]
        q1 = q[..., 0]
        q12 = q[..., 0] + q[..., 1]
        v = -self.g * (
            self.m1 * self.lc1 * np.cos(q1)
            + self.m2 * (self.l1 * np.cos(q1) + self.lc2 * np.cos(q12))
        )
        return v[0] if squeeze else v

    def kinetic(self, q: Array, qd: Array) -> Array:
        q = np.asarray(q, dtype=float)
        qd = np.asarray(qd, dtype=float)
        squeeze = q.shape == (2,)
        if squeeze:
            q = q[None, :]
            qd = qd[None, :]
        mass = self.mass_matrix(q)
        t = 0.5 * np.einsum("ni,nij,nj->n", qd, mass, qd)
        return t[0] if squeeze else t

    def energy(self, q: Array, qd: Array) -> Array:
        return self.kinetic(q, qd) + self.potential(q)

    def energy_from_state(self, x: Array) -> Array:
        x_b, squeeze = _as_batch_state(x)
        e = self.energy(x_b[:, :2], x_b[:, 2:])
        return e[0] if squeeze else e

    def rhs(self, x: Array, u: Array) -> Array:
        """ẋ for [q, qd]. ``u`` is the applied drive torque."""
        x_b, squeeze = _as_batch_state(x)
        qdd = self.accelerations(x_b[:, :2], x_b[:, 2:], u)
        dx = np.concatenate((x_b[:, 2:], qdd), axis=-1)
        return dx[0] if squeeze else dx

    def step_semi_implicit(self, x: Array, u: Array, dt: float) -> Array:
        x_b, squeeze = _as_batch_state(x)
        q = x_b[:, :2]
        qd = x_b[:, 2:]
        qdd = self.accelerations(q, qd, u)
        qd_n = qd + dt * qdd
        q_n = q + dt * qd_n
        out = np.concatenate((q_n, qd_n), axis=-1)
        return out[0] if squeeze else out

    def step_rk4(self, x: Array, u: Array, dt: float) -> Array:
        x_b, squeeze = _as_batch_state(x)
        u_b = _as_batch_u(np.asarray(u, dtype=float), x_b.shape[0])
        k1 = self.rhs(x_b, u_b)
        k2 = self.rhs(x_b + 0.5 * dt * k1, u_b)
        k3 = self.rhs(x_b + 0.5 * dt * k2, u_b)
        k4 = self.rhs(x_b + dt * k3, u_b)
        out = x_b + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        return out[0] if squeeze else out

    def step(self, x: Array, u: Array, dt: float, *, method: str = "semi_implicit") -> Array:
        if method == "semi_implicit":
            return self.step_semi_implicit(x, u, dt)
        if method == "rk4":
            return self.step_rk4(x, u, dt)
        raise ValueError(f"unknown integrator {method!r}")

    def rollout(
        self,
        x0: Array,
        controls: Array,
        dt: float,
        *,
        method: str = "semi_implicit",
        command: bool = False,
    ) -> Array:
        """Integrate a control sequence.

        ``x0``: (4,) or (N, 4). ``controls``: (H,), (N, H), or (H, 1).
        Returns states (H+1, 4) or (N, H+1, 4).
        ``command=True`` applies gain / clip / backlash on each u.
        """
        x0 = np.asarray(x0, dtype=float)
        controls = np.asarray(controls, dtype=float)
        single = x0.shape == (4,)
        if single:
            x0 = x0[None, :]
        n = x0.shape[0]
        if controls.ndim == 1:
            controls = np.broadcast_to(controls[None, :], (n, controls.shape[0])).copy()
        elif controls.ndim == 2 and controls.shape[0] != n:
            raise ValueError(f"controls batch {controls.shape[0]} != state batch {n}")
        horizon = controls.shape[1]
        traj = np.empty((n, horizon + 1, 4), dtype=float)
        traj[:, 0] = x0
        x = x0
        for t in range(horizon):
            u = controls[:, t]
            if command:
                u = self.apply_input(u, x[:, 2:])
            x = self.step(x, u, dt, method=method)
            traj[:, t + 1] = x
        return traj[0] if single else traj
