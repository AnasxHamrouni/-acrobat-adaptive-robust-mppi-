# Jetson GPU rollout

The nominal planner is 768 samples, horizon 40, control period 20 ms. The NumPy rollout on the Xavier NX measured p50 580 ms (`data/sim/2026-10-10/mppi_regulate_220937`). That loop is one process: a Python pass over about 430 steps of a 2×2 model. Extra CPU cores do not run it, and a higher CPU clock cannot close a gap of that size.

The board in [bench-wiring.md](bench-wiring.md) is a Jetson Xavier NX 8 GB on an AVerMedia NX215 Ver.C, JetPack 5.1.4. The GPU is Volta, compute capability 7.2 (`sm_72`), 384 CUDA cores, 6 SMs. CPU and GPU share the module memory. The running image has the L4T driver and does not have the CUDA compiler: `/usr/local/cuda/bin/nvcc` was absent on 2026-10-10. The compiler package is `cuda-nvcc-11-4` from the JetPack apt repo (CUDA 11.4). It installs `nvcc` at `/usr/local/cuda-11.4/bin/nvcc`. There is no extra Python GPU package.

## How the kernel is mapped

One thread integrates one sample for the whole horizon, then writes that sample's cost. The next state depends on the current state, so the time axis stays inside the thread. 768 threads is 6 blocks of 128, one block for each SM. The host copies the control sequence in, launches once, and copies 768 costs back. Noise and the weighted mean stay on the CPU; they are not the 580 ms.

The step is the same semi-implicit Euler as `AcrobatDynamics`, including the remote-drive input `B = [1, 1]` and the rotor inertia on the motor shaft. Arithmetic is FP32. That is the fast path on this GPU: FP64 and double `sin` are a small fraction of the FP32 rate. A short-horizon test compares the kernel cost with the NumPy cost when `nvcc` and a GPU are both present.

## Clocks

On JetPack 5 every 15 W and 20 W mode caps the GPU at 1100 MHz. The 10 W modes cap it at 800 MHz, and 10 W desktop at 510 MHz. Adding cores inside a watt row lowers the CPU clock: the 2-core rows (mode 0 at 15 W, mode 6 at 20 W) allow 1900 MHz, and the 6-core rows (mode 2, mode 8) cap each CPU at 1400 MHz. The rollout is one GPU kernel, so those extra cores do not run it. Mode 6 is mode 0 with a 20 W budget and a memory cap of 1866 MHz instead of 1600 MHz. The 2026-10-10 power menu had mode 0 selected. `sudo jetson_clocks` locks the current mode for this boot.

```bash
cd -- ~/Documents/Thesis/-acrobat-adaptive-robust-mppi-
git fetch origin
git checkout cursor/note-c2-short-link-701d
git pull --ff-only
source .venv/bin/activate
python -m pip install -e .
sudo apt update
sudo apt install -y cuda-nvcc-11-4 cuda-cudart-dev-11-4
/usr/local/cuda-11.4/bin/nvcc --version
sudo nvpmodel -q
sudo nvpmodel -m 0
sudo jetson_clocks
sudo nvpmodel -q
sudo jetson_clocks --show
acrobat-sim-mppi --task regulate --backend planar --duration-s 4 --n-samples 768 --horizon 40 --device cuda --no-plot
```

Motor supply stays off. This command does not open CAN. The first line of the planner print names the CUDA device. Paste that line with `nvpmodel -q`. If `nvpmodel -m 0` asks for a reboot, reboot, SSH back, run `sudo jetson_clocks` again, then the planner line.

Pass is still p99 under 15 ms and `over_20ms` 0.

The first CUDA run, mode 0 with `jetson_clocks`, was p50 5.36 ms, p99 14.6 ms, max 26.2 ms, `over_20ms` 2 (`data/sim/2026-10-10/mppi_regulate_230517`). The p99 line passed. Two steps of 200 were over 20 ms. Repeat the same command. If those two steps are still there, set mode 8 so the desktop is not sharing the only two cores, run `sudo jetson_clocks`, and run the planner line again. Mode 8 keeps the GPU cap at 1100 MHz.
