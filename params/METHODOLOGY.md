# Acrobat plant parameters — methodology

Editable numbers live in [`acrobat_plant.yaml`](acrobat_plant.yaml). After changing CAD or scale masses, run:

```bash
python params/scale_inertia.py --write --mjcf
```

A single notebook with the hanging-frame EOMs, architecture, and recent MPPI logs is [`notebooks/acrobat_reference.ipynb`](../notebooks/acrobat_reference.ipynb).

## Frames

SolidWorks joint coordinate systems (the ones used for mass properties and, by intent, STL export):

| Axis | Meaning |
|---|---|
| **+X** | Along the link, proximal joint toward the distal joint |
| **+Z** | Joint axis (hinge) |
| **+Y** | Completes a right-handed frame (`Z × X`) |

Planar swing is in **XY** of the SolidWorks joint CS. Hinges stay `axis="0 0 1"` in that body frame. In the plant, `q = 0` is hanging: both links along **+X**, down is **+X** (`gravity_world_m_s2`).

MuJoCo’s Simulate GUI is **Z-up** and expects gravity **`(0, 0, −9.81)`**. Putting plant gravity into `<option gravity>` makes the robot hang along world +X, which looks sideways on screen. MJCF therefore uses a welded `shoulder_mount` (`mount_xyaxes`) that maps plant **+X → world −Z** and plant **+Z (hinge) → world +Y**. Mass, CoM, and inertia are unchanged.

Lengths **`l1` / `l2` are joint-to-joint**, not the geometric end of the part:

- `l1 = 0.335 m` — shoulder hinge to elbow hinge
- `l2 = 0.20 m` — elbow hinge to the **empty distal hinge**, not the STL tip

The mesh may stick out past that distal site (motor housing, pulley, end of bar). Collision capsules follow joint-to-joint; visual meshes are the STLs.

## Why CAD mass ≠ scale mass

The SolidWorks assemblies are the same parts you weighed, but assigned densities/materials do not match the physical mass. Link 1: `1.0425 kg` CAD vs `1.317 kg` scale. Link 2: `0.2938 kg` vs `0.500 kg`.

Correction used: **uniform density scale**. Shape and mass distribution from CAD; total mass from the scale.

```text
s      = m_scale / m_cad
r_com  = r_com_cad                 # do not scale (first mass moment / mass)
I_used = s * L_cad                 # L = inertia at CoM, aligned with the joint CS
```

Use the SolidWorks table **“Moments of inertia taken at the center of mass and aligned with the output coordinate system”** (`Lxx … Lzz`). Do **not** use:

- principal moments without checking axis direction
- the table “taken at the output coordinate system” (that is inertia about the joint origin; MuJoCo and this YAML want CoM)

MuJoCo `<inertial>` is at the CoM. It applies the parallel-axis theorem itself. Do not paste the joint-origin `Ixx…` table into MJCF.

## Planar inertia (2D / MPPI)

Rotation is about **Z**, so the 2D scalar is **`Izz` at the CoM** (`Lzz * s`), not `Lyy`.

The hardware sheet listed `Izz1 = 0.0201` and `Izz2 = 0.00289`. Those are `s * Lyy` (`0.0159` and `0.0017`). With Z as the joint axis they are the **out-of-plane** moments. The values to use for a planar model are:

| Link | `Lzz` CAD | `s` | **planar `Izz`** |
|---|---|---|---|
| 1 | 0.0144 | 1.263309 | **0.01819 kg·m²** |
| 2 | 0.0016 | 1.701838 | **0.00272 kg·m²** |

CoM entries on the sheet were already unscaled and are kept.

SolidWorks only printed four decimal places. Link 2 `Lxx = 0.0001` is coarse; paste a higher-precision dump into `inertia_com_cad` when you have one.

## How to edit

1. Change `mass_scale_kg` if you re-weigh.
2. Paste a new SW CoM / `Lxx…Lzz` into `com_cad_m` and `inertia_com_cad`.
3. Run `python params/scale_inertia.py --write --mjcf`.
4. Check `used.i_planar_izz` and `sim/acrobat.xml` `<inertial>` lines.

`used` is derived. If it disagrees with CAD × scale, tests fail (`tests/test_plant.py`).

## STLs in `sim/meshes/`

Export settings that match this file:

- Output coordinate system = **`shoulder-joint`** / **`elbow-joint`** (same named CS as the mass report)
- Units **metres**, binary STL, that link only
- Origin at the hinge, **+X along the link**, **+Z along the joint axis**

`link1-shoulder-joint.stl` extends along +X (~0.41 m AABB vs `l1 = 0.335 m`). Extra length past the elbow is expected.

Re-exported STLs (`link1-components`, `link2-components`) are in the joint frames: origin at the hinge mid-plane, +X along the link, +Z along the pin. `visual:` poses are identity. `l1` / `l2` still place the next hinge; mesh AABB may extend past that.

Visual geoms do not collide. Capsules along `l1` / `l2` are the collision geometry until joint-frame meshes are confirmed.

## Actuator numbers (not from CAD)

- `tau_max_nm = 3.5` — MS12025 V3 **nominal** datasheet torque; 1:1 belt ⇒ same limit at the elbow. Not measured with a load cell.
- `delay_robust_s = 0.11`, `delay_mean_s = 0.055` — unmounted `0xA8` command-to-motion. Not a MuJoCo `filter`. Use a command buffer in the controller later.

Joint damping and belt backlash are unmeasured. Nominal XML / 2D damping is 0. Ranges under `uncertainty:` are **engineering bounds for robust-MPPI experiments**, not identified hardware values.

## Effects, delay, and uncertainty

Nominal sim knobs live in `effects:`. Status of each range is `identified` | `datasheet` | `engineering_bound` | `unidentified`.

| Quantity | Nominal | Range | Status |
|---|---|---|---|
| m1, m2 | scale masses | × [0.95, 1.05] | engineering_bound |
| lc1, lc2 | CoM x | ±5 mm | engineering_bound |
| Izz1, Izz2 | used planar Izz | × [0.85, 1.15] / [0.80, 1.20] | engineering_bound |
| viscous b1, b2 | 0 | [0, 0.05] N·m·s/rad | unidentified |
| Coulomb fc1, fc2 | 0 | [0, 0.15] N·m | unidentified |
| delay | 0.055 s | [0.02, 0.11] s | identified (handbook mean / max) |
| τ_max | 3.5 N·m | clip only | datasheet |
| torque gain k_τ | 1.0 | [0.8, 1.0] | unidentified |
| belt η | 1.0 | [0.85, 1.0] | unidentified |
| backlash | 0 | [0, 0.02] rad | unidentified (stored; torque deadzone in v1) |
| encoder | 16384 counts/rev, σ = 1.5 counts | quantization + noise | motor 0x90 |
| timestep | 0.002 s | fixed | MJCF / 2D step |

`sample_plant(plant, rng)` draws a **true plant**. The MPPI rollout model should stay at the unsampled nominal unless a test says otherwise.

Delay is a discrete FIFO of length `round(delay_s / timestep_s)` in Python (`src/acrobat/sim_env.py`). It is **not** a MuJoCo actuator filter (`delay_in_mjcf: false`).

## Planar nonlinear dynamics

State `x = [q1, q2, dq1, dq2]`. `q1` is the shoulder hinge, `q2` the relative elbow (same as MuJoCo). `q = 0` is hanging along plant **+X**. Input `u` is commanded elbow torque (N·m) before delay and gain.

CoM distances for the planar model are the joint-CS **x** components (`lc1`, `lc2`). CoM y/z are dropped (link 2 CAD z = −8 mm along the hinge). Planar inertias are **Izz at CoM**.

Positions (plant XY, q increasing about +Z):

```text
r1 = lc1 [cos q1, sin q1]
p_elbow = l1 [cos q1, sin q1]
r2 = p_elbow + lc2 [cos(q1+q2), sin(q1+q2)]
```

Gravity is `g` along +X, so potential (minimum at hang) is

```text
V = −g [ m1 lc1 cos q1 + m2 (l1 cos q1 + lc2 cos(q1+q2)) ]
```

Equations of motion:

```text
M(q) q̈ + C(q,q̇) q̇ + G(q) + F(q̇) = B u_applied
B = [0, 1]ᵀ
u_applied = clip(k_τ η n_belt u_delayed, ±τ_max)
```

With `h = −m2 l1 lc2 sin q2`:

```text
M11 = I1 + I2 + m1 lc1² + m2 (l1² + lc2² + 2 l1 lc2 cos q2)
M12 = M21 = I2 + m2 (lc2² + l1 lc2 cos q2)
M22 = I2 + m2 lc2²

C q̇ = [ h (2 q̇1 q̇2 + q̇2²),  −h q̇1² ]

G1 = g [ m1 lc1 sin q1 + m2 (l1 sin q1 + lc2 sin(q1+q2)) ]
G2 = g m2 lc2 sin(q1+q2)

F_i = b_i q̇_i + f_c,i tanh(q̇_i / ε)
```

Positive `q1` from hang **raises** the CoM (x decreases). `G(0) = 0`, so `q = 0` is an equilibrium at `u = 0`.

Assumptions: planar XY; no belt compliance; Coulomb via `tanh`; 3D products of inertia and CoM z-offset exist only in MuJoCo (small 2D↔3D residual). Integrator: semi-implicit Euler at `dt = 0.002` s for rollouts; RK4 for energy checks.

Implementation: [`src/acrobat/dynamics.py`](../src/acrobat/dynamics.py). Theory, architecture, and run analysis: [`notebooks/acrobat_reference.ipynb`](../notebooks/acrobat_reference.ipynb).

## Passive friction log

Motor off or e-stop pressed, arm held off hang, then released. One process logs both Orbis encoders. Fit only `b1`, `b2`, `fc1`, `fc2`. Masses, lengths, centers of mass, and inertias stay at the CAD values. The plant file is not edited unless `--write-plant` is passed. `k_tau` is never written into `torque_gain`.

On the Pi:

```bash
python3 scripts/log_orbis_dual.py --duration-s 20 --csv data/passive_swing.csv
python3 scripts/log_orbis_dual.py --duration-s 20 --csv data/passive_swing_2.csv
```

On the Mac or the Pi:

```bash
PYTHONPATH=src python3 -m acrobat.cli.identify_friction data/passive_swing.csv \
    --holdout data/passive_swing_2.csv
```

The fit writes `data/identification/<stamp>/friction.json` and an unwrapped-angle plot `angles.png`.

## Excitation references

A fit trajectory and a held-out trajectory use different sets of 3–5 sines, both directions. The default peak is 30° and the default rate is 2 deg/s. Raising either cap is an operator choice.

```bash
PYTHONPATH=src python3 -m acrobat.cli.make_excitation --out-dir data/excitation
python3 scripts/log_orbis_dual.py --confirm-motion --play data/excitation/fit.csv \
    --max-travel-deg 30 --csv data/excitation_run.csv
```

Until `k_tau` is known, that log is a dataset. It is not a second inertia estimate.

## Torque scale, after the probe

`0xA1` is an integer current command. Do not play it until `acrobat-torque-probe` on this mounted arm has `support.verdict` equal to `iq_feedback_present`. If the verdict is anything else, the logger refuses and sends no current command.

```bash
PYTHONPATH=src python3 -m acrobat.cli.make_excitation --out-dir data/excitation --iq
python3 scripts/log_orbis_dual.py --confirm-motion \
    --play-iq data/excitation/fit_iq.csv \
    --probe-summary data/<probe-run>/summary.json \
    --csv data/iq_swing.csv
PYTHONPATH=src python3 -m acrobat.cli.identify_friction data/iq_swing.csv
```

The regressor is `M q̈ + C q̇ + G + F = B k_tau iq_cmd`. `k_tau` is newton-metres per integer count and is stored in `friction.json`.
