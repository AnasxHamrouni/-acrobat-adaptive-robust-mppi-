# Platform validation report

Bench checks from 9–10 October 2026. The same text is [platform-validation-report.pdf](platform-validation-report.pdf). The raw log is [plant-validation-gates.md](plant-validation-gates.md).

## What this report is for

The literature review narrows the thesis to one question: on this belt-driven Acrobot, which small model of the command-to-joint channel predicts held-out motion, and does MPPI with that model swing the arm up more reliably than rigid-body MPPI and the energy controller of Xin and Yamasaki (2012).

These checks are the measurement setup that question needs. They do not answer it.

- The rig is the remotely driven layout of that 2012 paper: the motor is on the chassis and a 1:1 belt drives link 2.
- Joint samples and motor commands can share one clock.
- The encoders, the CAN link, and a small current command all answer.
- The planner finishes inside the 20 ms control period on the Jetson GPU.

No mounted step response, no identified delay, friction, or torque scale, and no swing-up trial are in this report. Rows with no saved number are left out of the table.

## How to read the numbers

| Word | Meaning |
|---|---|
| RTT | Round-trip time. A short UDP packet goes Pi to Jetson and back. RTT is the time until the reply returns. It is not the one-way encoder delay. |
| p50 | The middle sample. Half the samples were faster than this. |
| p99 | 99% of samples were faster than this. This is the slow tail, not the typical case. |
| p99.9 | 999 of 1000 samples were faster than this. |
| max | The single slowest sample in the run. |
| Loss 0 | Every packet in that run arrived. The old phrase "tail over the line" meant something else: no packets were lost, but the slowest ones missed a time limit written in advance. The table below says that in words. |
| Chrony | The clock program on the Pi. It steers the Pi clock toward the Jetson over the Ethernet cable. |
| Locked | Chrony has chosen the Jetson as its time source. In `chronyc sources` that line starts with `^*`. The Pi clock is then being corrected from the Jetson, not free-running. |
| RMS | Root-mean-square. Square each error, average those squares, then take the square root. It is a typical size, not the worst sample. Chrony's 35 µs is the RMS it prints itself for recent clock-offset estimates. We did not recompute it from the ping logs. The 0.636° below is the same kind of average, on the angle leftover after the fit. |
| Peak-to-peak | Highest sample minus lowest sample. On the still arm, both encoders gave 0 counts: the reading never moved by one count. One count is 360/16384 ≈ 0.022°. |
| Age | How old an encoder sample is when it arrives: Jetson receive time minus the time the Pi wrote into the packet. The written limit is age p99 under 2 ms, and only after the clocks agree. |
| Stale | The Jetson alarm that encoder packets have stopped. The number is how long that alarm took to fire. The written limit is within 5 ms. That 5 ms limit is the alarm, not the sample age. |
| 2% window | The pass band written before the fit. Each slope must sit between 0.98 and 1.02, that is within 2% of 1. |
| iqControl | The integer current command in the motor frame `0xA1`. On this drive the full-scale integer is ±2048. The probe is capped at ±32. The value 8 is a small command in those units. It is not a torque in N·m. |
| c1, c2 | Slopes in the fit motor angle = c1 × shoulder + c2 × elbow + offset, in degrees. A 1:1 remote drive has both near +1, or both near −1 if a pulley is mirrored. A motor at the elbow would have c1 near 0. |
| Offset | The constant in that fit (−14943.58°). The motor encoder and the two joint encoders were not zeroed at the same pose. The constant absorbs that. It is not a physical error. |
| Time shift | The two logs were slid against each other. −1.0 ms is the slide with the smallest leftover. |
| Residual | Motor angle minus the fitted line. RMS is the typical leftover. Peak-to-peak is the widest leftover (largest minus smallest). |
| Hysteresis | Average leftover while the motor angle is increasing, minus the average leftover while it is decreasing. A large value would mean the belt reads differently in the two directions. |

## The rig

- Raspberry Pi 4 reads two RLS Orbis BR10 encoders on SPI. Each is 14-bit: 16384 counts per turn.
- Jetson Xavier NX (AVerMedia NX215, JetPack 5.1.4) owns the CAN bus and the planner.
- The Ethernet cable in the link tests is the direct cable between those two boards: Jetson `192.168.77.1`, Pi `192.168.77.2`. It is not the CAN cable and not the Pi's Wi-Fi.
- Motor: LK-TECH MS12025 V3, CAN id `0x141`, 1 Mbit/s.
- Layout: motor on the chassis, 1:1 belt to link 2, shoulder passive. The motor angle is the room direction of link 2, which is q1 + q2. In the model the input vector is [1, 1].

Rotor inertia `5.5e-4` kg·m² was not identified on this bench.

- Source: the MS12025 V3 datasheet, 5500 g·cm², which is 5.5×10⁻⁴ kg·m².
- It is the spinning rotor only. The pulleys are not included.
- It was typed into the plant file when the model was switched to the remote drive, because the rotor turns with q1 + q2.
- Friction, belt efficiency, backlash, and torque scale are still marked unidentified. An older 55 ms delay in that file is a logger bound from before the motor was mounted, not a result of these tests.

## Results

| Check | Result | What was seen |
|---|---|---|
| A1 Remote drive | Pass | Motor shaft held still, shoulder swung, link 2 kept the same facing in the room. This is the drive layout, not a slack check. |
| A2 Belt slack | None felt | Link 2 turned only when the motor shaft turned. |
| A3 Cable limits | Recorded | Elbow: no stop. Shoulder: +1.37 turns and −1.21 turns from rest. |
| A4 E-stop | Pass | Supply on: 24.30 V, error byte 0. E-stop held: the drive stopped answering. |
| B1 Ethernet cable | Pass | Direct Jetson–Pi Ethernet: 1000 Mb/s, full duplex, no lost pings, about 0.5 ms. |
| B2 Link, idle | No loss; a few late | 10 min, 599259 packets, none lost. Middle reply 0.50 ms. Slowest 22 ms. The limit was 5 ms. |
| B3 Link, CPU planner | No loss; many late | Same test while the slow planner ran. Slowest reply 298 ms. |
| C1 Pi clock | Pass | Chrony locked to the Jetson. RMS offset 35 µs. The limit was 100 µs. |
| D1 Encoder rate | Pass, one gap | 30 min at 999.5 Hz. Interval p99 1.00 ms. No bad checksums. One gap of 138 ms. |
| D2 Arm still | Flat | 60 s, both joints. Peak-to-peak 0 counts. |
| D3 Reboot | Pass | Five power cycles, arm unmoved. Same count both joints, spread 0. |
| D4 Sample age | Over the 2 ms limit | After clock sync. Cable-pull run: age p99 2.6 ms. Under the slow planner: age p99 4.9 ms. |
| D5 Stale alarm | Seen, late | The unplug was noticed. Alarm p99 11.3 ms, slowest 26.3 ms. The limit was 5 ms. |
| E2 Motor vs joints | Remote drive | Both slopes near 1. Shoulder 1.025 is just outside 0.98–1.02. Elbow 1.006 is inside. |
| E3 Current command | Pass | `iqControl=8` for 1 s, belt off. The drive's reported current moved. |
| E4 Backdrive | Drag remains | 272° by hand with the current command at 0. Easier with the power cut. |
| G1 Plant file | Updated | Simulator uses the remote drive, input [1, 1]. Rotor inertia is the datasheet value above. |
| H1 Planner | Pass | GPU, 20 W profile: p50 4.84 ms, p99 11.7 ms, max 15.2 ms. No step over 20 ms. |

## Notes

### Drive layout and cable limits

- A1 and A2 are different checks. A1 asks which angle the motor measures. A2 asks whether the belt has free play.
- A1 passed: motor pulley held, shoulder swinging, link 2 kept the same facing in the room. The motor measures q1 + q2, not the elbow alone.
- A2: no free play was felt, and the 0.5° flag was not raised. Two elbow checksum failures in that hand-moved file. The rate itself was exact.
- A3 limits are where the encoder cable went tight, not metal end stops. The controller does not use them yet.
- Rest pose that day: shoulder 6841°.
- Elbow: the wire stayed slack through full turns both ways. No rotation limit.
- Shoulder, one way: +493°, which is +1.37 turns, held 2.9 s.
- Shoulder, the other way: −436°, which is −1.21 turns, held 4.0 s.
- A 0.00° sample in that file is a bad frame, not a pose.

### Ethernet, clocks, and packet times

- B1 is the Ethernet cable between the Jetson and the Pi only.
- The idle link is usually about 0.5 ms. The written idle limit was p99.9 under 2 ms and max under 5 ms. The 10 min run missed that: p99.9 was 3.8 ms and the slowest packet was 22 ms. None were lost.
- A short idle run did meet a 5 ms max (slowest 4.5 ms). A retry with realtime priority was worse (slowest 10 ms) and is not used.
- Under the NumPy planner, about 580 ms per step, the slowest reply was 298 ms, and both encoder logs showed one gap of about 143 ms. This load test has not been repeated with the GPU planner.
- Before chrony, the Pi clock was about 43 h behind the Jetson. Every sample-age number from that period is void.
- After chrony: source `192.168.77.1`, stratum 9, RMS offset 35 µs, last offset +20 µs.
- The ping program also prints an offset. That number is a userspace estimate from the packet timestamps. It is not the clock error. On the 10 min run its p99 was 3.4 ms, while chrony was already at 35 µs. The clock result is the chrony one.

### Encoders

- D1 file: 1,799,126 samples, 999.5 Hz, checksum failures 0. It also skipped 875 slots, and one interval was 138 ms. The percentile rule passed. The gap is real.
- D2: 60,001 samples, arm still. Both joints, highest count minus lowest count = 0.
- D3: elbow 7917.891° and shoulder 6841.011° on all five reboots.
- D4 and D5 used one cable pull of about 150 s. Lost packets were counted, none arrived out of order, age p99 was 2.6 ms. The stream was marked stale. The alarm itself was p50 3.7 ms, p99 11.3 ms, max 26.3 ms, so it missed the 5 ms limit.
- Checksum failures show up in some hand-moved files. The 1 kHz still-arm run and the 30 min rate run have zero. A checksum count while the arm is being moved by hand is not a rate failure.

### Motor

- E3 was run with the belt off and the rotor free. One current command, integer 8, held 1 s at 10 Hz, then a stop command. The drive's current field moved, which is the pass. The belt was put back on afterwards. This does not give a torque in N·m.
- E4, belt on, current command held at 0 for 20 s: the arm moved 272° by hand. With the e-stop held, so the drive was unpowered, the same motion felt easier. A zero current command still adds drag.

### Motor angle against the two joints

6690 paired samples. The fit is motor = 1.0247 × shoulder + 1.0059 × elbow − 14943.58°, after a −1.0 ms slide.

- Shoulder slope 1.0247 is 2.5% above 1. The allowed band stops at 2%, so it sits just outside. Elbow slope 1.0059 is 0.6% above 1, inside the band.
- Direct drive is ruled out: that case would need the shoulder slope near 0.
- Leftover after the fit: RMS 0.636°, peak-to-peak 3.769°.
- Hysteresis 0.142°. Direction-dependent play is small next to the 3.8° widest leftover.
- The fit was accepted and the plant file was switched to the remote drive. The model test `tests/test_remote_drive.py` passed after that switch.

### Planner

The timed problem is 768 samples, a horizon of 40, a control step of 20 ms, and an integration step of 2 ms. The pass line is p99 under 15 ms and no step over 20 ms. Mode 6 is the 20 W profile: 2 CPUs up to 1900 MHz, GPU up to 1100 MHz.

| Run | p50 | p99 | max | Over 20 ms |
|---|---:|---:|---:|---:|
| NumPy, same task | 580 ms | 1080 ms | 1680 ms | 200 of 200 |
| GPU, 15 W, desktop up | 5.36 ms | 14.6 ms | 26.2 ms | 2 |
| GPU, 20 W, first call included | 4.87 ms | 16 ms | 25.4 ms | 1, and it was the first call |
| GPU, 20 W, first call discarded | 4.84 ms | 11.7 ms | 15.2 ms | 0 |

- H1 passes on the last row. The first call is discarded because it pays a one-time setup cost (25.4 ms on the previous run) and is not a control step.
- The compiler was not on the image. It is the JetPack package `cuda-nvcc-11-4`, at `/usr/local/cuda-11.4/bin/nvcc`.
- One GPU launch per planner step: one thread per sample, the whole horizon inside that thread.

## Not measured yet

These are the remaining pieces of the literature-review plan. No number from them is in the table above.

- CAN round-trip at each control rate. A ladder was run; the per-rate table was not saved here, so it is not quoted.
- Mounted current steps on the hanging arm, and the command-to-joint delay.
- A second day of the same excitation, which is what the identifiability question needs.
- The sum of sample age, state estimate, planner, and CAN reply inside 20 ms.
- A repeat of the loaded Ethernet test with the GPU planner instead of the NumPy one.
- The energy swing-up of Xin and Yamasaki, with a linear balance law near upright.
- Hardware trials of rigid-body MPPI, MPPI with the selected channel model, and that energy law.
