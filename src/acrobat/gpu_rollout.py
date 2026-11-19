"""GPU rollout for MPPI. JetPack's nvcc builds one kernel; each sample owns its horizon.

The Xavier NX (JetPack 5.1.4) is a Volta GPU, compute capability 7.2, 384 CUDA
cores, 6 SMs, sharing memory with the CPU. The kernel is FP32. The time loop
stays inside the thread: the next state depends on the current one, and a
Python launch per substep spends the control period on launch overhead.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

from acrobat.dynamics import AcrobatDynamics

PARAM_NAMES = (
    "m1",
    "m2",
    "l1",
    "lc1",
    "lc2",
    "izz1",
    "izz2",
    "g",
    "b1",
    "b2",
    "fc1",
    "fc2",
    "coulomb_eps",
    "tau_max",
    "transmission_gain",
    "belt_ratio",
    "backlash_rad",
    "rotor_inertia",
    "motor_damping",
    "motor_coulomb",
    "fs2",
    "fsm",
    "stribeck_vs",
    "ts_n",
    *(f"ts_speed_{i}" for i in range(10)),
    *(f"ts_torque_{i}" for i in range(10)),
    "b0",
    "b1_in",
    "c0",
    "c1",
    "task",
    "q2_des",
    "w_q1",
    "w_q2",
    "w_qd",
    "w_u",
    "w_term",
    "w_hang",
    "w_energy",
    "e_max",
    "e_hang",
    "w_qd_hold",
    "w_over",
    "e_up",
    "w_term_energy",
    "stage_scale",
)

PARAM_COUNT = len(PARAM_NAMES)
TASK_CODE = {"regulate": 0.0, "pump": 1.0, "swingup": 2.0}
# Xavier NX Volta. Override with ACROBAT_CUDA_ARCH on another module.
DEFAULT_ARCH = "sm_72"


def nvcc_path() -> Path | None:
    """JetPack puts nvcc in /usr/local/cuda-11.4 when the compiler package is installed."""
    homes = [
        os.environ.get("CUDA_HOME"),
        os.environ.get("CUDA_PATH"),
        "/usr/local/cuda",
        "/usr/local/cuda-11.4",
    ]
    for home in homes:
        if not home:
            continue
        candidate = Path(home) / "bin" / "nvcc"
        if candidate.is_file():
            return candidate
    found = shutil.which("nvcc")
    return Path(found) if found else None


TS_POINTS = 10


def _torque_speed_params(dyn: AcrobatDynamics) -> dict[str, float]:
    """Torque-speed table padded to TS_POINTS (the kernel's fixed size); ts_n = 0 turns it off."""
    n = len(dyn.ts_speed)
    if n > TS_POINTS:
        raise ValueError(f"torque-speed table has {n} points; the kernel takes at most {TS_POINTS}")
    speed = list(dyn.ts_speed) + [dyn.ts_speed[-1] + 1.0 + i for i in range(TS_POINTS - n)] if n else [0.0] * TS_POINTS
    torque = list(dyn.ts_torque) + [0.0] * (TS_POINTS - n) if n else [0.0] * TS_POINTS
    out = {"ts_n": float(n)}
    out.update({f"ts_speed_{i}": float(v) for i, v in enumerate(speed)})
    out.update({f"ts_torque_{i}": float(v) for i, v in enumerate(torque)})
    return out


def pack_cuda_params(
    dyn: AcrobatDynamics,
    task: str,
    costs: dict,
    *,
    stage_scale: float = 1.0,
) -> np.ndarray:
    """Pack the plant and one cost block in PARAM_NAMES order."""
    task = str(task)
    if not float(stage_scale) > 0.0:
        raise ValueError("stage_scale must be > 0")
    if task not in TASK_CODE:
        raise ValueError(f"unknown MPPI task {task!r}")
    block = dict(costs.get(task, costs))
    b = np.asarray(dyn.input_vector, dtype=np.float64)
    c = np.asarray(dyn.motor_shaft_vector, dtype=np.float64)
    e_hang = float(dyn.potential(np.zeros(2)))
    e_up = float(dyn.potential(np.array([np.pi, 0.0])))
    values = {
        "m1": dyn.m1,
        "m2": dyn.m2,
        "l1": dyn.l1,
        "lc1": dyn.lc1,
        "lc2": dyn.lc2,
        "izz1": dyn.izz1,
        "izz2": dyn.izz2,
        "g": dyn.g,
        "b1": dyn.b1,
        "b2": dyn.b2,
        "fc1": dyn.fc1,
        "fc2": dyn.fc2,
        "coulomb_eps": dyn.coulomb_eps,
        "tau_max": dyn.tau_max,
        "transmission_gain": dyn.transmission_gain,
        "belt_ratio": dyn.belt_ratio,
        "backlash_rad": dyn.backlash_rad,
        "rotor_inertia": dyn.rotor_inertia,
        "motor_damping": dyn.motor_damping,
        "motor_coulomb": dyn.motor_coulomb,
        "fs2": dyn.fs2,
        "fsm": dyn.fsm,
        "stribeck_vs": dyn.stribeck_vs,
        **_torque_speed_params(dyn),
        "b0": float(b[0]),
        "b1_in": float(b[1]),
        "c0": float(c[0]),
        "c1": float(c[1]),
        "task": TASK_CODE[task],
        "q2_des": float(block.get("q2_des", 0.25)),
        "w_q1": float(block.get("w_q1", 0.5 if task == "regulate" else 6.0)),
        "w_q2": float(block.get("w_q2", 10.0 if task == "regulate" else 3.0)),
        "w_qd": float(block.get("w_qd", 0.04 if task == "regulate" else 0.002 if task == "pump" else 0.004)),
        "w_u": float(block.get("w_u", 0.003 if task == "regulate" else 0.0004)),
        "w_term": float(block.get("w_term", 6.0 if task == "regulate" else 4.0 if task == "pump" else 40.0)),
        "w_hang": float(block.get("w_hang", 1.0)),
        "w_energy": float(block.get("w_energy", 1.2 if task == "pump" else 0.8)),
        "e_max": float(block.get("e_max", 8.0)),
        "e_hang": e_hang,
        "w_qd_hold": float(block.get("w_qd_hold", 0.45)),
        "w_over": float(block.get("w_over", 0.12)),
        "e_up": e_up,
        "w_term_energy": float(
            block.get("w_term_energy", 2.0 * float(block.get("w_energy", 1.2 if task == "pump" else 0.8)))
        ),
        "stage_scale": float(stage_scale),
    }
    return np.array([values[name] for name in PARAM_NAMES], dtype=np.float32)


class CudaRollout:
    """Compile the fused kernel once, then return one cost per sample."""

    def __init__(self, dyn: AcrobatDynamics, task: str, costs: dict, *, stage_scale: float = 1.0) -> None:
        self.params = pack_cuda_params(dyn, task, costs, stage_scale=stage_scale)
        if self.params.shape != (PARAM_COUNT,):
            raise RuntimeError(f"param block is {self.params.shape}, expected {(PARAM_COUNT,)}")
        self._lib = _load_library()
        self.device_name = _device_name(self._lib)
        self._warmed: tuple[int, int] | None = None

    def warmup(self, n: int, steps: int, dt: float) -> None:
        """Create the CUDA context and the device buffers before a timed run."""
        controls = np.zeros((int(n), int(steps)), dtype=np.float32)
        self.costs(np.zeros(4, dtype=np.float64), controls, dt)
        self._warmed = (int(n), int(steps))

    def costs(self, x0: np.ndarray, controls: np.ndarray, dt: float) -> np.ndarray:
        controls = np.ascontiguousarray(controls, dtype=np.float32)
        if controls.ndim != 2:
            raise ValueError(f"controls must be (N, T), got {controls.shape}")
        n, steps = int(controls.shape[0]), int(controls.shape[1])
        x0_f = np.ascontiguousarray(np.asarray(x0, dtype=np.float64).reshape(4), dtype=np.float32)
        out = np.empty(n, dtype=np.float32)
        err = ctypes.create_string_buffer(512)
        rc = self._lib.acrobat_cuda_rollout_costs(
            x0_f.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            controls.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            n,
            steps,
            ctypes.c_float(float(dt)),
            self.params.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            err,
            len(err),
        )
        if rc != 0:
            detail = err.value.decode(errors="replace") or "cuda rollout failed"
            raise RuntimeError(detail)
        costs = out.astype(np.float64, copy=False)
        costs[~np.isfinite(out)] = np.inf
        return costs


def _cuda_home(nvcc: Path) -> Path:
    return nvcc.parent.parent


def _library_path(nvcc: Path) -> tuple[Path, Path, str]:
    source = Path(__file__).resolve().parent / "cuda" / "rollout.cu"
    arch = os.environ.get("ACROBAT_CUDA_ARCH", DEFAULT_ARCH)
    digest = hashlib.sha256(source.read_bytes() + arch.encode() + str(nvcc).encode() + b"v1").hexdigest()[:16]
    cache = Path.home() / ".cache" / "acrobat-gpu"
    cache.mkdir(parents=True, exist_ok=True)
    return cache / f"rollout_{arch}_{digest}.so", source, arch


def _load_library() -> ctypes.CDLL:
    nvcc = nvcc_path()
    if nvcc is None:
        raise RuntimeError(
            "nvcc was not found. On the Jetson install the JetPack compiler: "
            "sudo apt install cuda-nvcc-11-4 cuda-cudart-dev-11-4. "
            "It lands in /usr/local/cuda-11.4/bin/nvcc."
        )
    so_path, source, arch = _library_path(nvcc)
    if not so_path.is_file():
        _compile(nvcc, source, so_path, arch)
    lib = ctypes.CDLL(str(so_path))
    lib.acrobat_cuda_device_name.argtypes = [ctypes.c_char_p, ctypes.c_int]
    lib.acrobat_cuda_device_name.restype = ctypes.c_int
    lib.acrobat_cuda_rollout_costs.argtypes = [
        ctypes.POINTER(ctypes.c_float),
        ctypes.POINTER(ctypes.c_float),
        ctypes.POINTER(ctypes.c_float),
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_float,
        ctypes.POINTER(ctypes.c_float),
        ctypes.c_char_p,
        ctypes.c_int,
    ]
    lib.acrobat_cuda_rollout_costs.restype = ctypes.c_int
    return lib


def _compile(nvcc: Path, source: Path, so_path: Path, arch: str) -> None:
    libdir = _cuda_home(nvcc) / "lib64"
    cmd = [
        str(nvcc),
        "-shared",
        "-Xcompiler",
        "-fPIC",
        "-O3",
        f"-arch={arch}",
        "-o",
        str(so_path),
        str(source),
        "-Xlinker",
        "-rpath",
        "-Xlinker",
        str(libdir),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not so_path.is_file():
        detail = (proc.stderr or proc.stdout or "nvcc produced no library").strip()
        raise RuntimeError(f"nvcc failed for {arch}:\n{detail}")


def _device_name(lib: ctypes.CDLL) -> str:
    buf = ctypes.create_string_buffer(256)
    rc = lib.acrobat_cuda_device_name(buf, len(buf))
    name = buf.value.decode(errors="replace").strip()
    if rc != 0 or not name or name == "unavailable":
        raise RuntimeError(
            "CUDA did not open a GPU. On the Xavier NX run `sudo nvpmodel -m 0` and `sudo jetson_clocks` first."
        )
    return name
