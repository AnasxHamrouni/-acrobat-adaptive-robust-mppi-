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

The first CUDA run, mode 0 with the desktop up and `jetson_clocks`, was p50 5.36 ms, p99 14.6 ms, max 26.2 ms, `over_20ms` 2 (`data/sim/2026-10-10/mppi_regulate_230517`). A second CUDA run, power mode not pasted, was p50 4.88 ms, p99 15.8 ms, max 20.9 ms, `over_20ms` 1 (`mppi_regulate_232155`). Both fail the written rule. The planner line now also prints the index of each step over 20 ms. With mode 6 and that startup call left out of the timer, `mppi_regulate_233440` passed: p50 4.84 ms, p99 11.7 ms, max 15.2 ms, `over_20ms` 0.

## Headless timing

The display uses the same GPU as the rollout. For the timing run, stop the graphical session and drive the board over SSH. With the desktop stopped, mode 6 is the high clock row: 20 W, 2 CPUs at up to 1900 MHz, GPU at up to 1100 MHz, memory at up to 1866 MHz. The 6-core 20 W row still caps each CPU at 1400 MHz.

On the Jetson, while the screen is still up, print the address the Mac will use:

```bash
hostname -I
systemctl is-active ssh
```

From the Mac, `ssh nvidia@10.100.20.40`. That is the Wi-Fi address seen on 2026-10-10. `192.168.77.1` is the cable to the Pi, and `172.22.0.24` is a local virtual address. The name `tegra-ubuntu` does not resolve from the Mac. DHCP can change the Wi-Fi address; read it again with `hostname -I` if the Mac cannot connect. In that SSH session:

```bash
cd -- ~/Documents/Thesis/-acrobat-adaptive-robust-mppi-
source .venv/bin/activate
sudo nvpmodel -m 6
sudo systemctl isolate multi-user.target
sudo jetson_clocks
sudo nvpmodel -q
acrobat-sim-mppi --task regulate --backend planar --duration-s 4 --n-samples 768 --horizon 40 --device cuda --no-plot
```

`isolate multi-user.target` stops the desktop, and Cursor on the Jetson with it, until the next boot or until you start the desktop again. SSH from the Mac before that command. It does not disable the display at boot. The screen comes back with:

```bash
sudo systemctl isolate graphical.target
```

If the SSH session is gone, use the keyboard on the Jetson: Ctrl+Alt+F2, log in as `nvidia`, and run that same command. Paste `nvpmodel -q` and the planner line.
