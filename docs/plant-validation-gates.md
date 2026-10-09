# Plant validation gates

The Pi 4 (both Orbis encoders) and the Jetson Xavier NX (motor CAN) are now connected by Ethernet. This page lists the checks that must pass, in order, before the bench data can be trusted for identification and before any closed-loop run. Each gate names the tool, the number it produces, and a starting pass criterion.

The pass criteria are starting values. They come from the 20 ms control period and the 500 Hz–1 kHz encoder target in [bench-wiring.md](bench-wiring.md), not from a measurement. Revise them after the first run and record the reason.

Live runs are operator only. Every tool here defaults to a dry run or is read-only. None of them sends enable `0x88`, motion `0xA8`, or current `0xA1`.

## Who runs what

| Machine | Owns | Runs |
|---|---|---|
| Raspberry Pi 4 | Both Orbis encoders on SPI0 | `scripts/orbis_stream.py`, `scripts/link_bench.py client` |
| Jetson Xavier NX | Motor CAN `can0`, the planner | `scripts/orbis_rx.py`, `scripts/link_bench.py server`, `acrobat-can-rtt`, `acrobat-torque-probe`, `acrobat-backdrive-probe` |
| Mac | The repository | `scripts/align_motor_orbis.py` and other offline analysis |

The scripts in `scripts/` use only the Python standard library, plus `spidev` and `lgpio` for the encoder reader. Copy or pull them on both boards. `acrobat-can-rtt` is part of the package (`pip install -e .` on the Jetson).

## Network and clock setup

### Addresses

A direct cable between the two boards, on its own subnet, keeps SSH and file copies off the robot link. The Mac then reaches each board over Wi-Fi.

| Board | Interface | Robot-link address |
|---|---|---|
| Jetson | `eth0` | `192.168.77.1/24` |
| Pi | `eth0` | `192.168.77.2/24` |

On each board (NetworkManager), replace the address for that board:

```bash
sudo nmcli con add type ethernet ifname eth0 con-name robot-link \
  ipv4.method manual ipv4.addresses 192.168.77.2/24 ipv4.never-default yes ipv6.method disabled
sudo nmcli con up robot-link
```

`ipv4.never-default yes` stops the cable from becoming the default route, so internet and SSH stay on Wi-Fi. If both boards instead sit on a switch with the Mac, use their LAN addresses below and expect gate B to be noisier.

Fill in what is on the bench:

| Item | Value |
|---|---|
| Topology (direct cable or switch) | |
| Jetson robot-link address | |
| Pi robot-link address | |
| `ethtool eth0` speed and duplex, Jetson | |
| `ethtool eth0` speed and duplex, Pi | |
| `ethtool -T eth0` hardware timestamping, Jetson | |
| `ethtool -T eth0` hardware timestamping, Pi | |

### Shared clock (chrony)

Both boards stamp samples with `CLOCK_REALTIME`. Those stamps can only be compared if the clocks agree. The Jetson serves time to the Pi over the robot link. The Jetson may keep its internet NTP sources on Wi-Fi.

Install on both: `sudo apt install -y chrony`. It replaces `systemd-timesyncd`.

Jetson, add to `/etc/chrony/chrony.conf`:

```text
allow 192.168.77.0/24
local stratum 8
```

Pi, in `/etc/chrony/chrony.conf`, comment out the `pool` lines and add:

```text
server 192.168.77.1 iburst minpoll 0 maxpoll 2 prefer
makestep 0.1 3
```

Restart with `sudo systemctl restart chrony` on both. Check on the Pi with `chronyc sources -v` (the Jetson line should start with `^*`) and `chronyc tracking`.

Use `linuxptp` only if `ethtool -T eth0` reports hardware transmit and receive timestamping on both boards. Otherwise chrony with software timestamps is the right tool.

## Gate order

```mermaid
flowchart LR
  A[A_Mechanism] --> E
  B[B_Link] --> C[C_Clock]
  C --> D[D_EncoderStream]
  D --> F
  E[E_MotorCAN] --> F[F_CommandToJoint]
  A --> G[G_Model]
  F --> G
  G --> H[H_RealTimeLoop]
  D --> H
```

A, B, and E do not depend on each other and can run on the same day. F needs B through E. Nothing in G or H is trusted until F has data.

## A. Mechanism, unpowered

E-stop pressed, motor unpowered.

| ID | Check | How | Pass (starting) | Record |
|---|---|---|---|---|
| A1 | Remote-drive arrangement | Hold the motor pulley still and swing link 1 by hand. | Link 2 keeps pointing the same way relative to the chassis while the elbow angle changes. That means the motor drives link 2's angle relative to the chassis (q1+q2), not the elbow angle. | Pass or fail, and a short video. If it passes, set `transmission.drive: remote` in [params/acrobat_plant.yaml](../params/acrobat_plant.yaml) (see G1). |
| A2 | Belt dead band | Hold the motor shaft and rock link 2 gently both ways while `orbis_stream.py` logs. | Dead band in q1+q2 recorded. Flag it if it exceeds 0.5°. | Dead band in degrees, and the log file. |
| A3 | Cable-wrap limits | Turn each joint slowly until the encoder cable is taut, in both directions. | Soft limits written in Orbis multiturn counts for each joint. | The limits table below. |
| A4 | E-stop path | With 24 V on and the motor not enabled, press the e-stop. | The relay drops the motor supply. `0x9A` stops replying or shows the voltage falling. | Pass or fail. |

| Joint | Negative limit (turns) | Positive limit (turns) | Measured on |
|---|---|---|---|
| Shoulder | | | |
| Elbow | | | |

## B. Pi–Jetson link

| ID | Check | How | Pass (starting) | Record |
|---|---|---|---|---|
| B1 | Link up | `ethtool eth0` on both; `ping -c 100 -i 0.01` both ways. | 1000 Mb/s full duplex on both, 0 % ping loss. | The address table above. |
| B2 | UDP latency at control rate | Jetson: `python3 scripts/link_bench.py server --bind 192.168.77.1`. Pi: `python3 scripts/link_bench.py client --server 192.168.77.1 --rate-hz 1000 --duration-s 600`. | 0 lost, RTT p99.9 < 2 ms, RTT max < 5 ms. | `summary.json` from the client run directory. |
| B3 | Latency under load | Repeat B2 while `orbis_stream.py` runs at 1 kHz on the Pi and `acrobat-sim-mppi` runs on the Jetson. | Same as B2. | `summary.json`. |

## C. Shared clock

| ID | Check | How | Pass (starting) | Record |
|---|---|---|---|---|
| C1 | chrony locked | After the setup above, wait 10 min. Then `chronyc tracking` on the Pi. | Source is the Jetson; "RMS offset" < 100 µs. | `chronyc tracking` output. |
| C2 | Independent offset check | B2 with `--duration-s 1800`. The client estimates the Jetson-minus-Pi offset from four timestamps on every reply. | Offset p99 magnitude < 0.5 ms; drift < 5 ppm. | `offset_s` and `drift_ppm` in `summary.json`. |
| C3 | Optional pulse check | A Jetson GPIO pulse into a Pi GPIO, both edges time-stamped. Needs 3.3 V header pins on both carriers and a shared ground. | Agrees with C2 within 0.2 ms. | Only if C2 is close to its limit. |

## D. Encoder stream

| ID | Check | How | Pass (starting) | Record |
|---|---|---|---|---|
| D1 | Fixed-rate sampling | Pi: `python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 1800`. If 1 kHz fails, repeat at 500 Hz. | Achieved rate within 1 % of target; interval p99 < 1.5 periods; 0 CRC failures; 0 error-bit samples. | `summary.json`. |
| D2 | Static noise | Arm hanging still, `--duration-s 60`. | Count spread and finite-difference velocity noise recorded for both joints. No pass line yet; this sets the velocity filter. | `noise` block in `summary.json`. |
| D3 | Zero repeatability | Put both joints at a marked reference pose (a pin, a block, or a scribed line), log 5 s, power-cycle the Pi and encoders, repeat 5 times. | Spread of the mean reading < 4 counts (about 0.09°) on each joint. | The five means per joint. |
| D4 | Sample age at the Jetson | Pi: `orbis_stream.py --send 192.168.77.1:5600`. Jetson: `python3 scripts/orbis_rx.py --bind 0.0.0.0:5600 --expect-hz 1000`. 30 min. | Age p99 < 2 ms; 0 lost; 0 reordered. | `summary.json` from the receiver. |
| D5 | Stale-data flag | During D4, pull the cable for a few seconds, then stop the streamer. | The receiver flags stale within 5 ms of the last packet, both times. | `stale` block in the receiver summary. |

The age in D4 is only meaningful after C passes. Before that it mixes latency with clock offset.

## E. Motor CAN on the Jetson

Run `sudo bash scripts/bringup_jetson_can0.sh` first. Use `configs/extended_can0.yaml`, never a `virtual` config, for live runs.

| ID | Check | How | Pass (starting) | Record |
|---|---|---|---|---|
| E1 | Query round trip | `acrobat-can-rtt --config configs/extended_can0.yaml --rates-hz 50,100,250,500,1000 --step-s 60 --confirm-live`. Read-only: `0x92` every sample, `0x9A` at the start and end of each step. | At the rate chosen for control: 0 missed replies, 0 bus errors, RTT p99 < 1 ms. | `summary.json`, one block per rate. |
| E2 | Motor angle against the joints | Send stop first so the shaft coasts: `acrobat-estop --config configs/extended_can0.yaml`. Then run `acrobat-can-rtt --rates-hz 200 --step-s 60 --confirm-live` on the Jetson and `orbis_stream.py` on the Pi together. Move the joints independently by hand: swing link 1 while holding link 2 pointing one way, then turn link 2 while holding link 1, slowly and in both directions. On the Mac: `python3 scripts/align_motor_orbis.py --motor <can_rtt raw.csv> --orbis <orbis_stream samples.csv>`. | Fit `motor = c1·shoulder + c2·elbow + c0`. Remote drive passes with \|c1\| and \|c2\| within 0.02 of 1. Direct drive would show c1 near 0. The residual is the belt hysteresis. | The fit, the residual RMS and peak-to-peak, and the verdict. |
| E3 | Torque mode exists | `acrobat-torque-probe`, per [torque-probe.md](torque-probe.md). That doc requires a free rotor, so take the belt off first. | Verdict `iq_feedback_present`. | `summary.json`. Nothing in F runs without this verdict. |
| E4 | Zero-torque backdrive, mounted | `acrobat-backdrive-probe`, per [backdrive-probe.md](backdrive-probe.md), belt back on, while `orbis_stream.py` logs. | `backdrive_observed`. Record how much slower a released swing decays than with the motor unpowered. | Both logs. |
| E5 | Stop behaviour | Observe `0x81` coast, then a relay cut, with `0x9A` polled. | No motion after `0x81` except coasting; the relay cut ends replies. | Notes. |

## F. Command to joint (needs B–E)

This gate needs a torque-step tool that is not written yet. It waits for the E3 verdict. All steps are small, start from the hanging rest, and use the synced clock from C.

| ID | Check | How | Pass (starting) |
|---|---|---|---|
| F1 | Delay | Small current steps. Delay is the time from CAN transmit on the Jetson to the first joint acceleration seen by the Orbis encoders. | Distribution reported. Compare with the 20 ms period. |
| F2 | Lumped torque scale | Initial angular acceleration at rest against the command, using the remote-drive input `B = [1, 1]`. Several amplitudes, both signs. | Scale and sign asymmetry reported, with linearity across amplitudes. |
| F3 | Lag | Small multisine. Fit a first-order lag on top of the delay. | Lag time constant reported, or shown negligible. |
| F4 | Reversals | Direction changes at small amplitude. | Backlash signature in q1+q2 compared with A2 and E2. |
| F5 | Repeatability | Repeat F1–F3 on another day. | Parameters within their own confidence intervals. |

## G. Model, offline

| ID | Check | How | Pass (starting) |
|---|---|---|---|
| G1 | Remote-drive model | After A1 passes, set `transmission.drive: remote` and `actuator.rotor_inertia_kgm2: 5.5e-4` (datasheet rotor; pulleys not included) in [params/acrobat_plant.yaml](../params/acrobat_plant.yaml), then regenerate the MJCF with `python params/scale_inertia.py --mjcf`. The model then uses `B = [1, 1]`; rotor inertia and motor drag act on q1+q2; MuJoCo drives a fixed tendon. | `tests/test_remote_drive.py` passes, including the 2D-versus-MuJoCo acceleration match and the energy-equals-input-work check. MPPI and the friction fit pick the drive up from the YAML. |
| G2 | Passive friction, re-fit | Refit on the 26 September releases plus new 1 kHz releases from D1, with motor drag on q1+q2. | Held-out replay RMS no worse than 2.2–2.4° at the shoulder and 3.4–5.8° at the elbow. |
| G3 | Model ladder | Fixed delay; delay plus torque scale; plus friction; plus lag; backlash only if residuals ask for it. Held-out multi-step prediction. | Thesis Phase 1. |

## H. Real-time loop on the Jetson

| ID | Check | How | Pass (starting) |
|---|---|---|---|
| H1 | Planner time | MPPI 768 × 40 on the Jetson CPU, remote-drive model, 10 000 steps. | Step time p99 < 15 ms; 0 steps over 20 ms. |
| H2 | End-to-end budget | Sample age (D4) + estimator + planner (H1) + CAN round trip (E1). | p99 sum < 20 ms. |
| H3 | Fault handling | Inject stream loss, a missed CAN reply, and a planner overrun. Each must lead to a stop. First on virtual CAN, then with the motor not enabled. | Every fault ends in a stop. |

## Recording results

Each tool writes `data/YYYY-MM-DD/<tool>_HHMMSS/` with `summary.json`. Copy the summary into a dated note under `reports/` (for example `reports/gates_2026-10-10/`) with the gate ID, the pass or fail, and any threshold you changed. A gate is closed only when its artifact exists.

| Gate | Status | Date | Artifact |
|---|---|---|---|
| A1–A4 | open | | |
| B1–B3 | open | | |
| C1–C3 | open | | |
| D1–D5 | open | | |
| E1–E5 | open | | |
| F1–F5 | open (tool not written) | | |
| G1–G3 | open | | |
| H1–H3 | open | | |
