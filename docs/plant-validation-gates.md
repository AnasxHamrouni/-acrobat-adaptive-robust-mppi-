# Plant validation gates

Run one session, write down the result, then start the next. A short run has to pass before the matching long run. Stop at the first failure.

The Pi 4 owns both Orbis encoders. The Jetson Xavier NX owns motor CAN. They are joined by a direct Ethernet cable. The Mac reaches each board over Wi-Fi.

Live runs are operator only. The commands in sessions 0–9 do not power the motor and do not send enable `0x88`, motion `0xA8`, or current `0xA1`. Session 10 is the first command that talks to the motor, and it only reads.

Pass lines are starting values from the 20 ms control period and the 500 Hz–1 kHz encoder target in [bench-wiring.md](bench-wiring.md). Revise a line after the first real run and record the reason in the log at the bottom.

Repo on both boards: `~/projects/acrobat-adaptive-robust-mppi`.

| Machine | Address on the cable | Runs |
|---|---|---|
| Jetson Xavier NX | `192.168.77.1` | link server, encoder receiver, CAN reads |
| Raspberry Pi 4 | `192.168.77.2` | link client, encoder stream |
| Mac | Wi-Fi only | offline fit after session 11 |

`ipv4.never-default` keeps SSH and internet on Wi-Fi. If the cable interface is not `eth0`, use the name from `ip -br link`.

## Session 0 — put `main` on both boards

The tools are on `main` at the pull-request #2 merge. Each board needs that checkout.

### Jetson

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
git fetch origin
git checkout main
git pull --ff-only
python3 -m pip install -e .
acrobat-can-rtt --help
```

`acrobat-can-rtt --help` should print and exit. If `pip` is not the environment that already runs the other `acrobat-*` commands, install into that environment instead.

### Pi

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
git fetch origin
git checkout main
git pull --ff-only
python3 scripts/link_bench.py --help
python3 scripts/orbis_stream.py --help
```

Both `--help` lines should print. The Pi does not need `pip install`.

## Session 1 — mechanism, power off (A1, A3)

E-stop pressed. Motor supply off.

Hold the motor pulley so the shaft cannot turn, and swing link 1.

Link 2 should keep pointing the same way relative to the chassis while the elbow angle changes. That is the remotely driven layout: the motor turns `q1 + q2`. Write **A1 pass** or **A1 fail**. The plant file was switched to `remote` after this check and the accepted E2 fit.

Then turn each joint slowly, both ways, until its encoder cable is taut. Write the stop as a short note (which joint, which direction). The count values are filled in during session 4, while the streamer is printing.

## Session 2 — cable addresses (B1)

SSH stays on Wi-Fi. Run the Jetson block on the Jetson and the Pi block on the Pi.

### Jetson

```bash
sudo nmcli con add type ethernet ifname eth0 con-name robot-link \
  ipv4.method manual ipv4.addresses 192.168.77.1/24 \
  ipv4.never-default yes ipv6.method disabled
sudo nmcli con up robot-link
ip -br addr show eth0
ethtool eth0
ping -c 20 -i 0.2 192.168.77.2
```

If NetworkManager says `robot-link` already exists, skip `con add` and run:

```bash
sudo nmcli con modify robot-link ipv4.method manual ipv4.addresses 192.168.77.1/24 ipv4.never-default yes ipv6.method disabled
sudo nmcli con up robot-link
```

### Pi

```bash
sudo nmcli con add type ethernet ifname eth0 con-name robot-link \
  ipv4.method manual ipv4.addresses 192.168.77.2/24 \
  ipv4.never-default yes ipv6.method disabled
sudo nmcli con up robot-link
ip -br addr show eth0
ethtool eth0
ping -c 20 -i 0.2 192.168.77.1
```

Same rule if `robot-link` already exists, with `192.168.77.2/24`.

Go on when both pings show `0% packet loss` and both `ethtool` lines say `1000Mb/s` and `Full`. Write those two lines into the log.

## Session 3 — ten-second link (short B2)

Ignore the `C2` line. The clocks are not synced yet, so that check is allowed to fail.

### Jetson

Leave this running.

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/link_bench.py server --bind 192.168.77.1
```

### Pi

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/link_bench.py client --server 192.168.77.1 --rate-hz 1000 --duration-s 10
```

Go on when the Pi prints `lost 0` and `B2 pass`. Stop the Jetson server with Ctrl-C.

If `B2` fails on the round-trip tail, repeat once with realtime scheduling. Jetson:

```bash
sudo python3 scripts/link_bench.py server --bind 192.168.77.1 --rt-priority 20
```

Pi:

```bash
sudo python3 scripts/link_bench.py client --server 192.168.77.1 --rate-hz 1000 --duration-s 10 --rt-priority 20
```

## Session 4 — ten-second encoders (short D1)

Motor still off. Both encoder LEDs should be green while this runs. Leave the arm still. This run checks rate and CRC only. Moving the joints is the cable-limit note later in this session, and the motor-angle fit in session 11.

### Pi

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 10 --note "D1 smoke"
```

Go on when the last lines show about `1000 Hz`, `crc_fail` 0 on both joints, and `D1 pass`. If the achieved rate is far below 1000 Hz, repeat at 500 Hz and use `--rate-hz 500` in every later encoder command:

```bash
python3 scripts/orbis_stream.py --rate-hz 500 --duration-s 10 --note "D1 smoke 500"
```

To fill the A3 cable limits, start a live log, move one joint to each taut stop, and Ctrl-C. Read `elbow_mt` and `shoulder_mt` from the last rows of `samples.csv` in the printed run directory.

```bash
python3 scripts/orbis_stream.py --rate-hz 50 --duration-s 0 --note "A3 cable limits"
```

## Session 5 — ten-second stream across the cable (short D4)

Judge `lost` only. `D4 FAIL` on age is expected until session 6, because the two clocks do not agree yet.

Start the Jetson receiver first, then the Pi sender.

### Jetson

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/orbis_rx.py --bind 0.0.0.0:5600 --expect-hz 1000 --duration-s 20 --note "D4 smoke"
```

### Pi

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 10 --send 192.168.77.1:5600 --note "D4 smoke"
```

Go on when the Jetson prints `lost 0`. `D5 not exercised` is the right line for this run. Do not pull the cable yet.

## Stop and write four lines

Copy this into the log table before session 6.

| Item | What to copy from the terminal |
|---|---|
| A1 | pass or fail |
| B1 | ping loss, and `ethtool` speed on both boards |
| B2 | `lost`, RTT p99.9, RTT max, from the Pi |
| D1 | achieved Hz, both `crc_fail` counts |
| D4 | `lost` and `reordered` from the Jetson. Leave age blank. |

## Session 6 — shared clock (C1)

Do not skip this session. The short link run on 2026-10-09 found the Pi clock about 43 hours behind the Jetson. C1 passed later that day: `chronyc sources` showed `^* 192.168.77.1` and the RMS offset was 35 µs. Sample age and the motor-versus-joint fit are valid only for logs taken after that.

The 10-minute `link_bench` run still printed `C2 FAIL`. Its offset is a userspace packet stamp, about 0.9 ms typical and 3.4 ms at the 99th percentile, not the chrony error. Pi log folders from before C1 are dated 2026-10-08 because of the old offset.

### Jetson

```bash
sudo apt install -y chrony
CONF=/etc/chrony/chrony.conf
[ -f "$CONF" ] || CONF=/etc/chrony.conf
grep -q 'allow 192.168.77.0/24' "$CONF" || printf '\nallow 192.168.77.0/24\nlocal stratum 8\n' | sudo tee -a "$CONF"
sudo systemctl restart chrony
chronyc tracking
```

### Pi

```bash
sudo apt install -y chrony
CONF=/etc/chrony/chrony.conf
[ -f "$CONF" ] || CONF=/etc/chrony.conf
sudo sed -i 's/^pool /# pool /' "$CONF"
sudo sed -i 's/^server /# server /' "$CONF"
grep -q '192.168.77.1 iburst' "$CONF" || printf '\nserver 192.168.77.1 iburst minpoll 0 maxpoll 2 prefer\nmakestep 0.1 3\n' | sudo tee -a "$CONF"
sudo systemctl restart chrony
```

Wait 10 minutes. Then on the Pi:

```bash
chronyc sources -v
chronyc tracking
```

Go on when the Jetson line in `sources` starts with `^*` and `chronyc tracking` shows RMS offset under 100 µs. Paste both outputs into the log.

`linuxptp` is the next step only if `ethtool -T eth0` on both boards reports hardware transmit and receive timestamping. Otherwise chrony with software timestamps is the tool for this cable.

## Session 7 — ten-minute link and clock check (B2, C2)

### Jetson

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/link_bench.py server --bind 192.168.77.1
```

### Pi

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/link_bench.py client --server 192.168.77.1 --rate-hz 1000 --duration-s 600
```

Go on when the Pi prints `lost 0`, `B2 pass`, and `C2 pass`. Stop the Jetson server with Ctrl-C. The summary is `data/<date>/link_bench_<time>/summary.json` on the Pi.

B3, the same run while the encoders stream and `acrobat-sim-mppi` runs, waits until session 9 has passed. Repeat this client command then, with the session 9 processes already running, and use `--duration-s 600`.

## Session 8 — encoder hour and still-arm noise (D1, D2)

Motor off. Use `--rate-hz 500` instead of `1000` if session 4 kept 500 Hz.

### Pi

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 1800 --note "D1"
```

`D1 pass` closes the rate check. Then, with the arm hanging still:

```bash
python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 60 --note "D2 arm still"
```

There is no pass line for D2. Copy the `noise` block from `summary.json`. That block sets the velocity filter later.

## Session 9 — half-hour stream, then a cable pull (D4, D5)

Age is a real latency only after session 6. Start the receiver first.

### Jetson

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/orbis_rx.py --bind 0.0.0.0:5600 --expect-hz 1000 --duration-s 1800 --note "D4 D5"
```

### Pi

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 1800 --send 192.168.77.1:5600 --note "D4 D5"
```

About a minute before the Pi command ends, unplug the Ethernet cable for a few seconds and plug it back. The Jetson should print `STALE`. When the run ends, `lost 0` apart from that gap, age p99 under 2000 µs, and `D5 pass` close this session.

## Session 10 — motor bus, read only (A4, E1)

24 V available. E-stop in reach. Do not enable the motor.

Press the e-stop and confirm the relay drops the motor supply. Release it so the bus can answer. That is A4.

### Jetson

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
sudo bash scripts/bringup_jetson_can0.sh
acrobat-can-rtt --config configs/extended_can0.yaml --rates-hz 50,100,250,500,1000 --step-s 60 --confirm-live
```

This sends `0x92` at each rate and `0x9A` at the start and end of each 60 s step. It does not send `0x81`, `0x88`, `0xA8`, or `0xA1`. The run is about 5 minutes. Go on when the rate you want for control has 0 missed replies, 0 bus errors, and RTT p99 under 1000 µs. The summary path is printed at the end.

## Session 11 — motor angle against the joints (E2)

E-stop released, 24 V on, motor not enabled. The shaft should coast while you move the links by hand. Start both logs, then move the arm: swing link 1 while holding link 2 in one orientation, then turn link 2 while holding link 1, slowly, both directions. About one minute.

### Jetson

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
acrobat-estop --config configs/extended_can0.yaml
acrobat-can-rtt --config configs/extended_can0.yaml --rates-hz 200 --step-s 70 --confirm-live
```

### Pi

```bash
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/orbis_stream.py --rate-hz 200 --duration-s 70 --note "E2 hand moves"
```

### Mac

Copy the two CSVs. Replace the date and time with the run directories printed on each board.

```bash
scp acrobat@pi:~/projects/acrobat-adaptive-robust-mppi/data/YYYY-MM-DD/orbis_stream_HHMMSS/samples.csv /tmp/orbis_e2.csv
scp nvidia@tegra-ubuntu:~/projects/acrobat-adaptive-robust-mppi/data/YYYY-MM-DD/can_rtt_HHMMSS/raw.csv /tmp/motor_e2.csv
cd ~/projects/acrobat-adaptive-robust-mppi
python3 scripts/align_motor_orbis.py --motor /tmp/motor_e2.csv --orbis /tmp/orbis_e2.csv --search-ms 20
```

Remote drive passes when the fit is `motor = c1·shoulder + c2·elbow + c0` with `|c1|` and `|c2|` within 0.02 of 1. The residual is the belt hysteresis. If `c1` is near 0, the motor is measuring the elbow angle and the plant stays `direct`.

If the hostnames differ, use the SSH names that already work from the Mac. The Jetson run directory name follows the campaign logger; if `raw.csv` is not under `can_rtt_HHMMSS`, use the path the command printed.

## After session 11

These stay closed until the sessions above have artifacts.

| Next | When | What |
|---|---|---|
| A2 dead band | After D1 smoke passes | Hold the motor shaft, rock link 2 both ways during `orbis_stream.py --rate-hz 200 --duration-s 30 --note "A2"`. Record the dead band in `q1+q2`. Flag it above 0.5°. |
| D3 zero repeatability | After D1 | Mark a pose, log 5 s, power-cycle the Pi and the encoders, repeat 5 times. Spread of the mean under 4 counts (about 0.09°) on each joint. |
| G1 plant switch | After A1 and E2 both say remote | In `params/acrobat_plant.yaml` set `transmission.drive: remote` and `actuator.rotor_inertia_kgm2: 5.5e-4`. Then `python params/scale_inertia.py --mjcf`. `tests/test_remote_drive.py` is the check. |
| E3 torque mode | Belt off, free rotor | `acrobat-torque-probe`, following [torque-probe.md](torque-probe.md). Nothing in F runs without verdict `iq_feedback_present`. |
| E4 backdrive | Belt back on | `acrobat-backdrive-probe`, following [backdrive-probe.md](backdrive-probe.md), while `orbis_stream.py` logs. |
| F command to joint | After E3 | Small current steps from the hanging rest. The torque-step tool is not written yet. |
| H planner time | After G1 | On the Jetson, after the GPU block below, `acrobat-sim-mppi --device cuda` at 768 × 40. Pass: p99 under 15 ms and `over_20ms 0`. The NumPy run was p50 580 ms, p99 1080 ms, max 1680 ms, over_20ms 200. |

### Jetson, H1 on the GPU

Motor supply stays off. This command does not open CAN. The kernel, the Xavier NX clocks, and the full command are in [jetson-gpu-mppi.md](jetson-gpu-mppi.md).

The NumPy rollout is one Python loop over the horizon. The GPU path is one kernel: one thread per sample, the whole horizon inside that thread, FP32, compiled with JetPack's `nvcc` for `sm_72`. Mode 0 (15 W, 2 CPUs at up to 1900 MHz) and mode 6 (20 W, same CPU clocks, memory cap 1866 MHz) both keep the GPU at up to 1100 MHz. The 6-core rows cap each CPU at 1400 MHz and leave the GPU cap at 1100 MHz. The 10 W modes cap the GPU at 800 MHz or 510 MHz. `jetson_clocks` locks the current mode and does not survive a reboot.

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
sudo nvpmodel -m 0
sudo jetson_clocks
sudo nvpmodel -q
acrobat-sim-mppi --task regulate --backend planar --duration-s 4 --n-samples 768 --horizon 40 --device cuda --no-plot
```

If `nvpmodel -m 0` says a reboot is required, reboot, SSH back, run `sudo jetson_clocks` again, then the planner line. Paste `nvpmodel -q` and the `planner device cuda` line together.

## Pass lines

| ID | Pass |
|---|---|
| A1 | Link 2 keeps its orientation relative to the chassis while link 1 swings and the motor pulley is held. |
| A2 | Dead band in `q1+q2` recorded. Flag above 0.5°. |
| A3 | Soft limits written in Orbis multiturn counts, both directions, both joints. |
| A4 | E-stop drops the motor supply. `0x9A` stops or shows the voltage falling. |
| B1 | 1000 Mb/s full duplex both ends, 0% ping loss. |
| B2 | 0 lost, RTT p99.9 under 2 ms, RTT max under 5 ms. |
| B3 | Same as B2 while the encoder stream and `acrobat-sim-mppi` are running. |
| C1 | Pi source is the Jetson (`^*`). RMS offset under 100 µs. |
| C2 | Offset p99 magnitude under 0.5 ms. Drift under 5 ppm. |
| D1 | Achieved rate within 1% of target. Interval p99 under 1.5 periods. 0 CRC failures. 0 error-bit samples. |
| D2 | Count spread and velocity noise recorded. No pass line yet. |
| D3 | Five means, spread under 4 counts per joint. |
| D4 | Age p99 under 2 ms. 0 lost. 0 reordered. Age counts only after C1. |
| D5 | Stale flag within 5 ms of the last packet, on a cable pull and on streamer stop. |
| E1 | At the control rate: 0 missed replies, 0 bus errors, RTT p99 under 1 ms. |
| E2 | `\|c1\|` and `\|c2\|` within 0.02 of 1 for remote drive. Residual is the belt hysteresis. |
| E3 | `iq_feedback_present`. |
| E4 | `backdrive_observed`, plus the decay comparison against the motor unpowered. |
| G1 | `tests/test_remote_drive.py` passes after the YAML switch. |
| H1 | Planner step p99 under 15 ms. 0 steps over 20 ms. |
| H2 | Sample age + estimator + planner + CAN round trip, p99 sum under 20 ms. |

Each tool writes `data/YYYY-MM-DD/<tool>_HHMMSS/summary.json` on the machine that ran it. Copy that file, or the four lines from the terminal, into the log below. A gate is closed only when its artifact exists.

## Log

| Gate | Status | Date | What the terminal showed |
|---|---|---|---|
| A1 | pass | 2026-10-09 | Link 2 kept its orientation relative to the chassis while link 1 swung with the motor pulley held. |
| A2 | no free play felt | 2026-10-10 | Motor shaft held, belt on. Link 2 could not be turned without turning the shaft. Pi `data/2026-10-10/orbis_stream_195610`: 6001 samples, 200.0 Hz, interval p99 5016 µs, max 5081 µs, skipped 0, crc_fail elbow 2 shoulder 0. The 0.5° flag is not raised from the hand check. |
| A3 | elbow has no cable stop; shoulder stops recorded | 2026-10-10 | Elbow wire stayed slack through full turns both ways. Shoulder stops in `data/2026-10-10/orbis_stream_203955`, 1782 valid samples: 2.9 s at mt 20 pos 6117 (7334.41°), 493° above the rest pose; 4.0 s at mt 17 pos 12972 (6405.03°), 436° below it. A 1.2 s hold at mt 19 pos 49 (6841.08°) is the rest pose. A 0.00° sample is not a stop. crc_fail elbow 15 shoulder 14. |
| B1 | pass | 2026-10-09 | Direct cable. Jetson `192.168.77.1/24`, Pi `192.168.77.2/24`. Ping 0% loss both ways, about 0.5 ms. Pi `ethtool`: 1000Mb/s full duplex. |
| B2 short | 0 lost; p99.9 over the 2 ms starting line | 2026-10-09 | Keep the non-realtime run: lost 0, RTT p50 502 µs, p99 866 µs, p99.9 2400 µs, max 4496 µs. Pi file `data/2026-10-08/link_bench_011229` (Pi clock). The realtime retry was worse (p99.9 6035 µs, max 10160 µs, `link_bench_011548`) and is not the result to keep. |
| D1 short | pass | 2026-10-09 | 1000.0 Hz, interval p99 1003 µs, max 1063 µs, skipped 0, crc_fail 0 on both joints. Pi file `data/2026-10-08/orbis_stream_012607` (Pi clock still behind). |
| D4 short | lost 0; age not valid yet | 2026-10-09 | Jetson received 10001, lost 0, reordered 0. `D4 FAIL` because age was still the 43 h clock (about 154236 s). `D5 FAIL` is 13 quiet gaps over 3 ms while the Pi interval max was 1.05 ms, not the cable-pull test. Jetson file `data/2026-10-09/orbis_rx_201918`. Pi file `data/2026-10-08/orbis_stream_012849`. |
| C2 before chrony | fail, superseded by C1 | 2026-10-09 | Short link run, before session 6. Offset about 154236 s (Pi about 43 h behind), drift about −14 ppm. |
| C1 | pass | 2026-10-09 | Pi `chronyc`: `^* 192.168.77.1`, stratum 9, RMS offset 35 µs, last offset +20 µs, system time 5 ns slow. Ref time 19:12:09 UTC. |
| B2 / C2 10 min | lost 0; both printed FAIL on the starting tails | 2026-10-09 | 599259 sent and received. RTT p50 500 µs, p99 993 µs, p99.9 3844 µs, max 21633 µs. Tool offset p50 916 µs, abs p99 3418 µs, drift 5.41 ppm. Chrony, not this offset, is the clock result. Pi file `data/2026-10-09/link_bench_221614`. |
| B3 | lost 0; B2 and C2 printed FAIL on the tails | 2026-10-10 | Link while encoders streamed and `acrobat-sim-mppi` was started. Pi `data/2026-10-10/link_bench_212146`: 599313 sent and received, RTT p50 460 µs, p99 4909 µs, p99.9 11849 µs, max 297659 µs. Offset p50 −159 µs, abs p99 2024 µs, drift 0.18 ppm. Pi `data/2026-10-10/orbis_stream_212057`: 999.0 Hz, crc 0, D1 pass, skipped 731, interval max 142939 µs. Jetson `data/2026-10-10/orbis_rx_212045`: received 686835, lost 0, reordered 0, age p50 192 µs, p99 4863 µs, max 142839 µs, stale events capped at 1000. D4 FAIL, D5 FAIL. |
| D1 30 min | pass on the written rule; one 138 ms gap | 2026-10-09 | 1799126 samples, 999.5 Hz, interval p99 1003 µs, crc_fail 0 both joints, D1 pass. Also skipped 875 slots and interval max 138179 µs. Pi file `data/2026-10-09/orbis_stream_223041`. |
| D2 | below 1 count, arm still | 2026-10-09 | 60001 samples, both joints p2p 0 counts. Elbow multiturn 21 pos 15493 (7900.422°). Shoulder multiturn 19 pos 46 (6841.011°). First and last samples match. Pi file `data/2026-10-09/orbis_stream_232017`. |
| D3 | pass | 2026-10-10 | Five logs after Pi reboots, arm unmoved. Elbow mean 360352 counts (7917.891°) on every repeat. Shoulder mean 311342 counts (6841.011°) on every repeat. Spread 0 counts on both joints. Pi files `orbis_stream_200145`, `orbis_stream_200302`, `orbis_stream_200354`, `orbis_stream_200452`, `orbis_stream_200547`. |
| D4 / D5 30 min | cable pull seen; both printed FAIL | 2026-10-09 | Jetson `data/2026-10-09/orbis_rx_232703`: lost 149501 (about 150 s at 1 kHz, the unplug), reordered 0, age p99 2564 µs. Stale notices: 1000 stored, detect p50 3.7 ms, p99 11.3 ms, max 26.3 ms. D5 needs every notice under 5 ms. Pi `data/2026-10-09/orbis_stream_232711`: 999.5 Hz, crc_fail elbow 3 shoulder 1, skipped 861, interval max 135 ms, so this streaming run fails the written D1 rule. |
| A4 | pass | 2026-10-10 | E-stop released: `0x9A` answered, 24.30 V, error byte 0. Jetson `data/2026-10-10/health_check_201443`. E-stop held: `0x9A` timed out, so the drive stopped answering. Jetson `data/2026-10-10/health_check_201538`. |
| E1 | open | | |
| E2 | remote in substance; written verdict unclear | 2026-10-09 | 6690 paired samples. c1 (shoulder) +1.0247, c2 (elbow) +1.0059, c0 −14943.58°. Shift −1.0 ms. Residual RMS 0.636°, peak-to-peak 3.769°, hysteresis 0.142°. `remote_drive` needs both |c| within 0.02 of 1; the shoulder is 0.025 off. Direct drive is ruled out. Motor `data/2026-10-10/can_rtt_000702`, Orbis `data/2026-10-10/orbis_stream_000712`. |
| E3 | pass | 2026-10-10 | `iq_feedback_present`. One `0xA1` at `iqControl=8`, hold 1 s at 10 Hz, then `0x81`. `current_raw` moved. Jetson `data/2026-10-10/torque_probe_120348`. |
| E4 | `backdrive_observed`; unpowered motion easier | 2026-10-10 | Zero-current `0xA1` for 20 s. Motor angle range 272.17°, peak \|speed_raw\| 731, peak \|current_raw\| 32. Jetson `data/2026-10-10/backdrive_probe_202009`. Pi powered `data/2026-10-10/orbis_stream_201947`: 8001 samples, 200.0 Hz, crc_fail elbow 0 shoulder 1. Pi unpowered, e-stop held, `data/2026-10-10/orbis_stream_202337`: 8001 samples, 200.0 Hz, crc_fail elbow 1 shoulder 0. With the e-stop held the arm felt easier and smoother. |
| G1 | pass | 2026-10-10 | Accepted E2 fit. `transmission.drive: remote` and `actuator.rotor_inertia_kgm2: 5.5e-4`. `python params/scale_inertia.py --mjcf` rewrote `sim/acrobat.xml` with the drive tendon. `tests/test_remote_drive.py` passed. |
| H1 | mode 6; p99 15.8 ms; one step over 20 ms | 2026-10-10 | `nvpmodel -q` without sudo: `MODE_20W_2CORE`, id 6. The following `NVPM ERROR` lines are permission denied on the power-limit files. CUDA run in `data/sim/2026-10-10/mppi_regulate_232818`: device Xavier, steps 200, p50 4.81 ms, p99 15.8 ms, max 25.3 ms, over_20ms 1, H1 FAIL. No `late` index, so that binary predates the late-step print. Earlier: `mppi_regulate_232155` p50 4.88 p99 15.8 max 20.9 over_20ms 1; mode 0 desktop `mppi_regulate_230517` p50 5.36 p99 14.6 max 26.2 over_20ms 2. NumPy p50 580 ms, `mppi_regulate_220937`. |

## Thesis experiments after these gates

The literature review's claim is that a small command-to-joint model predicts held-out motion better than the rigid-body model, and that using it inside MPPI changes hardware swing-up compared with the rigid model and with the energy-based controller of Xin and Yamasaki.

Ready for that work: remote-drive plant, synchronized clocks, encoder and CAN logs, torque mode confirmed, cable stops, and the nominal MPPI simulator.

Still required before a controller comparison:

| Experiment | Why it is still open |
|---|---|
| H1 on the Jetson | Mode 6 is confirmed. `mppi_regulate_232818` is p50 4.81 ms, p99 15.8 ms, max 25.3 ms, `over_20ms` 1. The next paste is after `git pull` and with the desktop stopped, so the `late` index is in the line. See [jetson-gpu-mppi.md](jetson-gpu-mppi.md). |
| Mounted current steps (F) | The first mounted command-to-joint delay is not measured. `scripts/log_orbis_dual.py --play-iq` can play a current file only with a torque-probe summary, and the motor bus is on the Jetson, not the Pi. |
| Model ladder | Fit fixed delay, delay plus one torque scale, then friction, then a lag, on one day, and repeat on another day. Backlash only if the residual needs it. |
| Energy-based baseline | The Xin and Yamasaki swing-up law, plus LQR near upright, is not implemented. |
| Hardware trials | MPPI with the rigid model, MPPI with the selected model, and the energy baseline, at least 20 trials each, same torque and cable limits, every failure kept. |
