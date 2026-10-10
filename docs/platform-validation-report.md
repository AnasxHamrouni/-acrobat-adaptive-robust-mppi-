# Platform validation report

The same text as a PDF is [platform-validation-report.pdf](platform-validation-report.pdf).

Dates on the bench: 2026-10-09 and 2026-10-10. Figures below are the ones written into [plant-validation-gates.md](plant-validation-gates.md). The control period used for the pass lines is 20 ms. The encoder target is 1 kHz.

## Platform

| Piece | What was validated |
|---|---|
| Mechanism | Remotely driven Acrobot. Motor on the chassis, 1:1 belt to link 2. Shoulder is passive. Motor angle is the room direction of link 2, `q1 + q2`. |
| Encoders | Two RLS Orbis BR10, 14-bit (16384 counts/rev, about 0.022°/count), on the Pi SPI bus. |
| Motor | LK-TECH MS12025 V3, node 1, CAN id `0x141`, 1 Mbit/s, on the Jetson. |
| Computers | Pi 4 streams encoders. Jetson Xavier NX 8 GB, AVerMedia NX215, JetPack 5.1.4, owns CAN and the planner. Cable: Jetson `192.168.77.1`, Pi `192.168.77.2`. |
| Plant file | `transmission.drive: remote`, input `[1, 1]`, rotor inertia `5.5e-4` kg·m². |

The Pi Wi-Fi address is DHCP. A hand-set static address on that interface dropped the Pi off the internet. The cable address does not move.

## Scoreboard

| Gate | Result | One-line reading |
|---|---|---|
| A1 remote layout | Pass | Link 2 kept its room direction while the shoulder swung and the motor pulley was held. |
| A2 belt play | No play felt | Link 2 could not be turned without turning the motor shaft. The 0.5° flag was not raised. |
| A3 cable stops | Recorded | Elbow: no stop. Shoulder: +493° and −436° from the rest pose. |
| A4 e-stop | Pass | Released: 24.30 V, error byte 0. Held: `0x9A` timed out. |
| B1 cable | Pass | 1000 Mb/s full duplex, ping loss 0, about 0.5 ms. |
| B2 link, idle | Loss 0; tail over the line | 10 min: RTT p99 1.0 ms, p99.9 3.8 ms, max 22 ms. |
| B3 link, loaded | Loss 0; tail much worse | Under the NumPy planner: RTT p99.9 12 ms, max 298 ms. |
| C1 chrony | Pass | Pi locked to the Jetson. RMS offset 35 µs. |
| C2 link-bench offset | Over the line | This offset is not the clock. Chrony is. |
| D1 encoder rate | Pass | 30 min at 999.5 Hz, interval p99 1.00 ms, CRC 0. One 138 ms gap. |
| D2 still arm | 0 counts | 60 s, both joints, peak-to-peak 0 counts. |
| D3 reboot | Pass | Five power cycles, spread 0 counts on both joints. |
| D4 sample age | Over the line when loaded | Idle age was invalid until chrony. Loaded age p99 4.9 ms. Cable-pull age p99 2.6 ms. |
| D5 stale detect | Fail | Cable pull was seen. Detect p99 11.3 ms, max 26.3 ms. The line is 5 ms. |
| E1 CAN rate ladder | Not in this log | The run happened. The per-rate table was not copied into the repo. |
| E2 motor vs joints | Accepted | Both joints near 1:1. Shoulder coefficient 2.5% outside the 2% window. |
| E3 torque mode | Pass | `iq_feedback_present` at `iqControl=8`. |
| E4 backdrive | Observed | 272° by hand in zero-current mode. E-stop held felt easier. |
| G1 plant | Pass | Remote drive and the tendon are in the model. |
| H1 planner | Pass | GPU, mode 6: p50 4.84 ms, p99 11.7 ms, max 15.2 ms, 0 steps over 20 ms. |
| H2 full loop budget | Not run | Age + estimate + planner + CAN, summed. |
| F mounted steps | Not run | Command-to-joint delay on the hanging arm. |

## Mechanism and plant

A1 passed. Holding the motor pulley and swinging link 1 left link 2 pointing the same way in the room. That is the remote drive: the motor encoder measures `q1 + q2`, not the elbow angle alone.

A2, belt on, shaft held: no free play felt. Log `orbis_stream_195610` (200 Hz). Two elbow CRC failures in that file. The rate was exact.

A3 cable travel, from rest at 6841.08° (multiturn 19, position 49):

| Joint | Limit |
|---|---|
| Elbow | Wire stayed slack through full turns both ways. |
| Shoulder, one way | 7334.41°, +493° (multiturn 20, position 6117), held 2.9 s. |
| Shoulder, other way | 6405.03°, −436° (multiturn 17, position 12972), held 4.0 s. |

A 0.00° sample in that file is a bad frame, not a pose. Log `orbis_stream_203955`.

E2 fit, 6690 paired samples, logs `can_rtt_000702` and `orbis_stream_000712`:

| Term | Value |
|---|---|
| Shoulder coefficient c1 | +1.0247 |
| Elbow coefficient c2 | +1.0059 |
| Offset c0 | −14943.58° |
| Time shift | −1.0 ms |
| Residual RMS | 0.636° |
| Residual peak-to-peak | 3.769° |
| Hysteresis | 0.142° |

The written remote-drive window is both coefficients within 0.02 of 1. The elbow is inside it. The shoulder is 0.025 off. Direct drive is ruled out. The fit was accepted, and the plant file was switched. `tests/test_remote_drive.py` passed after the switch.

## Link and clocks

B1 passed on the direct cable.

C1 passed after chrony. The Pi source is `192.168.77.1`, stratum 9, RMS offset 35 µs, last offset +20 µs. Before that, the Pi clock was about 43 h behind, and every age number from that period is void.

The link bench also prints an offset. That number is a userspace estimate. It is not the chrony error. On the 10 min idle run it was 5.41 ppm with an absolute p99 of 3.4 ms, while chrony was already at 35 µs.

UDP loss was zero on every link run.

| Run | Sent | RTT p50 | RTT p99 | RTT p99.9 | RTT max |
|---|---:|---:|---:|---:|---:|
| B2 short, keep this one | — | 0.50 ms | 0.87 ms | 2.4 ms | 4.5 ms |
| B2 short, realtime retry | — | — | — | 6.0 ms | 10 ms |
| B2 / C2, 10 min idle | 599259 | 0.50 ms | 0.99 ms | 3.8 ms | 22 ms |
| B3, 10 min, encoders + NumPy planner | 599313 | 0.46 ms | 4.9 ms | 12 ms | 298 ms |

The realtime retry is worse. Do not use it. The idle link is normally under 1 ms and occasionally tens of milliseconds. Under the NumPy planner the tail reached 298 ms, and the encoder stream on both boards showed one gap of 143 ms (`orbis_stream_212057`, `orbis_rx_212045`). That load was the planner at about 580 ms per step. The same test has not been repeated with the GPU planner.

## Encoders

D1 at 1 kHz passes the written rate rule. The 30 min file `orbis_stream_223041` is 1,799,126 samples, 999.5 Hz, interval p99 1.003 ms, CRC 0 on both joints. It also skipped 875 slots, and one interval was 138 ms.

D2, arm still for 60 s, `orbis_stream_232017`: 60,001 samples, both joints peak-to-peak 0 counts. Elbow multiturn 21 position 15493 (7900.422°). Shoulder multiturn 19 position 46 (6841.011°). First and last samples match.

D3 passed. Five logs after Pi reboots, arm unmoved. Elbow mean 360,352 counts (7917.891°) every time. Shoulder mean 311,342 counts (6841.011°) every time. Spread 0.

D4 and D5, cable unplugged for about 150 s, `orbis_rx_232703`: lost 149,501, reordered 0, age p99 2.6 ms. The stream was marked stale. The detector’s own delay was p50 3.7 ms, p99 11.3 ms, max 26.3 ms. The written D5 line is every notice under 5 ms, so D5 fails. Age during the loaded run was p50 0.19 ms and p99 4.9 ms, which is over the 2 ms age line.

Hand-motion logs (A2, A3, E4) show a handful of CRC failures. The 1 kHz still-arm and 30 min rate runs show CRC 0. A CRC count on a file where the arm was moving by hand is not a rate failure.

## Motor

A4 passed. E-stop released: `0x9A` answered, 24.30 V, error byte 0 (`health_check_201443`). E-stop held: `0x9A` timed out (`health_check_201538`).

E3 passed with the belt off and the rotor free. One current command `iqControl=8`, held 1 s, then stop `0x81`. Verdict `iq_feedback_present` (`torque_probe_120348`). The belt was put back on after this.

E4, belt on, zero-current mode for 20 s (`backdrive_probe_202009`): the arm moved 272.17° by hand, peak `|speed_raw|` 731, peak `|current_raw|` 32. With the e-stop held, so the drive was unpowered, the same motion felt easier and smoother. Zero-current mode still adds drag.

E1, the CAN rate ladder, was run and is not in the table above. The saved log row is empty, so this report does not quote a CAN round-trip number.

## Planner

Nominal problem: 768 samples, horizon 40, control step 20 ms, integration step 2 ms, plus the 55 ms delay prefix. Device is the Xavier GPU. Mode 6 is 20 W, 2 CPUs at up to 1900 MHz, GPU at up to 1100 MHz.

| Run | p50 | p99 | max | Steps over 20 ms | File |
|---|---:|---:|---:|---:|---|
| NumPy, same task | 580 ms | 1080 ms | 1680 ms | 200 of 200 | `mppi_regulate_220937` |
| GPU, mode 0, desktop up | 5.36 ms | 14.6 ms | 26.2 ms | 2 | `mppi_regulate_230517` |
| GPU, mode 6, startup included | 4.87 ms | 16 ms | 25.4 ms | 1, and it was step 0 | `mppi_regulate_233138` |
| GPU, mode 6, startup discarded | 4.84 ms | 11.7 ms | 15.2 ms | 0 | `mppi_regulate_233440` |

H1 passes on the last row. The pass lines are p99 under 15 ms and zero steps over 20 ms. The timed steps start after one discarded command, because that first command was the 25.4 ms sample. The regulate result on the GPU matches the NumPy run: `min_cos_q1` 0.9892, `pd_q2_rms` 0.3231.

The compiler was not on the image. It is JetPack package `cuda-nvcc-11-4`, version 11.4.315, at `/usr/local/cuda-11.4/bin/nvcc`. The kernel is one launch per planner step: one thread per sample, the whole horizon inside the thread, FP32.

## Not done

Mounted current steps on the hanging arm. A second identification day. The Xin and Yamasaki energy swing-up with LQR near upright. Hardware trials of rigid MPPI, model-based MPPI, and that energy law. H2, the sum of age, estimate, planner, and CAN inside 20 ms. A repeat of the loaded link test with the GPU planner instead of the NumPy one. Motor drag in the plant file is still 0.

## One file still worth copying

E1 is the missing table. On the Jetson:

```bash
find ~/Documents/Thesis/-acrobat-adaptive-robust-mppi-/data -path '*can_rtt_224155*' -name summary.json -print -exec echo '---' \; -exec cat {} \;
```

Paste that output to fill the CAN round-trip row. The other gates above already have their numbers.
