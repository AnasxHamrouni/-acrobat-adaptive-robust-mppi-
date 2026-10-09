# Current bench wiring (2026-10-07)

This is the wiring a new session should use. Older pages that mention a Waveshare CAN HAT on the Pi, or Orbis bit-bang on GPIO18–21, describe the bench before this date.

Two computers share the robot:

| Computer | What it owns | How you use it |
|---|---|---|
| Raspberry Pi 4 | Both Orbis encoders, on the main SPI | SSH from the Mac: `ssh pi` (user `acrobat`, repo `~/projects/acrobat-adaptive-robust-mppi`) |
| Jetson Xavier NX 8 GB on an AVerMedia NX215 Ver.C | Elbow motor CAN | Keyboard on the Jetson. User `nvidia`, hostname `tegra-ubuntu`. JetPack 5.1.4 |
| Mac | This repository | Edit here, then copy a changed script to the Pi with `scp` |

The Pi no longer has a CAN interface. The Jetson does not read the encoders. A log that contains both joint angles and the motor encoder needs one process on each machine. Since 2026-10-09 the two boards are joined by Ethernet; see [Robot link (Ethernet)](#robot-link-ethernet) below. `scripts/log_orbis_dual.py` still bit-bangs the old pins and will not see the encoders on this wiring.

## Encoders (Pi SPI0)

Two RLS Orbis `BR10SPC14M12CD00`. SPI Mode 1, 14-bit plus 16-bit multiturn. Supply 5 V from Pi pin 2 or 4. Never 24 V.

The Dupont colours are the ones that plug into the Pi. The colours on the encoder cable are a different set and were already spliced onto these.

| Dupont colour | Signal | Pi pin | BCM |
|---|---|---|---|
| orange | SCK | 23 | GPIO11 |
| green | MOSI | 19 | GPIO10 |
| yellow | MISO | 21 | GPIO9 |
| blue, elbow | NCS | 24 | GPIO8 |
| blue, shoulder | NCS | 26 | GPIO7 |
| red | Vdd 5 V | 2 or 4 | — |
| black | GND | 6, 20, or 25 | — |

`/boot/firmware/config.txt` on the Pi contains:

```text
dtoverlay=spi0-2cs,cs0_pin=5,cs1_pin=6
```

GPIO5 and GPIO6 are header pins 29 and 31. Nothing is wired to them. The line exists so the kernel does not take GPIO8 and GPIO7, which the reader uses as the two chip-selects. Do not put `dtparam=spi=on` back: that claims those two pins and `hw-stream` fails with `GPIO busy`. Do not put back `dtoverlay=mcp2515-*` or `dtoverlay=spi-bcm2835-overlay`. The CAN HAT is off the Pi.

Read both encoders on the Pi:

```bash
python3 scripts/test_orbis_spi1.py hw-stream
```

The SPI block shifts the bits at 4 MHz, the Orbis maximum (`BRD01`). Chip-select still waits 9 µs before the clock and 20 µs between frames, because the Pi's own chip-select is too short for this sensor. The `crc` figure is the share of pairs, since the process started, where both frames match the checksum and neither encoder has its error bit set. Restart the process after a bad wire; the average does not forget earlier failures.

A solid green LED means that encoder is being read and its position is valid. Blinking green means valid and idle. Red means the magnetic ring is outside the gap (a loose wire did this on the elbow during bring-up; reseating it cleared the light).

## Motor CAN (Jetson)

One working LK-TECH MS12025 V3, node 1, command and reply ID `0x141`, classical CAN, 1 Mbit/s, DLC 8. The shoulder motor is unused. `configs/default.yaml` still says `channel: can0` and `bitrate: 1000000`; those values are right, and the process that opens the bus must run on the Jetson.

The green block on the carrier is J18, a 2×10 spring terminal with no screws and no pin header. Dupont plugs do not fit. The plastic housing is cut off and the bare conductor is pushed into the square hole. Use the table **NX215+NX/NX215B** in the carrier manual. The Orin tables are a different module.

Count from the end marked A1 along row A (the row next to that label):

| Count from A1 | Name | Wire |
|---|---|---|
| 1 | A1, 5 V | leave open |
| 2 | A2, GND | CAN ground |
| 8 | A8, CANL0 | purple, CANL |
| 9 | A9, CANH0 | green, CANH |

A8/A9 are native `can0` (`mttcan`) on both the original Xavier pinout and the later one-CAN revision. A6/A7 are the second CAN, or empty after that revision. Do not use them.

On the Jetson, with 24 V available for a motor reply:

```bash
sudo bash scripts/bringup_jetson_can0.sh
```

That is classical 1 Mbit/s. The carrier manual's example (500 kbit/s, CAN FD on) does not speak to this motor.

Checked on 2026-10-07: `can0` is `UP`, `mttcan`, bitrate `1000000`, MTU 16, state `ERROR-ACTIVE`, error counters 0. `candump` shows the host query echoed first (`9A 00 00 00 00 00 00 00`) and then the motor reply `9A C9 00 F3 00 00 00 00`, which is state 1 at 24.3 V with error byte 0. The `C9` byte is the unused temperature field.

A status read does not enable the motor:

```bash
cansend can0 141#9A00000000000000
```

Do not send `88` or `A8` from a wiring check.

## Robot link (Ethernet)

The Pi and the Jetson are connected by Ethernet. The Pi streams time-stamped encoder samples to the Jetson over UDP, and the Jetson serves time to the Pi with chrony. Address plan, chrony settings, and the checks that the link and clock must pass are in [plant-validation-gates.md](plant-validation-gates.md), gates B and C.

| Tool | Runs on | Purpose |
|---|---|---|
| `scripts/link_bench.py server` / `client` | Jetson / Pi | UDP round trip and clock offset at the control rate |
| `scripts/orbis_stream.py` | Pi | Fixed-rate Orbis log with per-sample timestamps; optional UDP send |
| `scripts/orbis_rx.py` | Jetson | Receives the stream; reports sample age, loss, and stale gaps |

`hw-stream` remains the quick wiring check. It prints rate and CRC only and writes no samples.

## Reading rates

These are different clocks. A benchmark has to name which one it measures.

| Clock | Value | What it is |
|---|---|---|
| Orbis SCK | 4 MHz | SPI clock. Do not lower it to hide a bad frame. |
| Orbis pair ceiling | about 12.8 kHz | Datasheet limit for both encoders back to back: a 5-byte frame at 4 MHz is 10 µs, plus 9 µs and 20 µs of chip-select time, times two. `hw-stream` prints the pair rate the Pi actually achieves. That printed number is the one to cite. 12.8 kHz has not been measured on this bench. |
| Orbis log to keep | 500 Hz–1 kHz | Sensor rate to aim at for later control. The planner does not need 12.8 kHz. `scripts/orbis_stream.py --rate-hz` sets it; gate D1 checks it. |
| Retired bit-bang | about 27 Hz | GPIO18–21 with `--period-s 0.02`. Left behind with the CAN HAT. |
| Motor CAN bit rate | 1 Mbit/s | One classical 8-byte frame is on the order of 0.1 ms on the wire. This is not the sample rate. |
| Motor encoder poll | 20 Hz in `configs/default.yaml` | `experiments.encoder_noise.interval_s` is 0.05 s. `0x90` and `0x92` return one sample each time the host asks. The YAML interval is the current script choice, not the bus limit. `acrobat-can-rtt` measures the rate the motor actually answers at (gate E1). |
| Drive-internal loops | 32 kHz / 4 kHz / 2 kHz | Vendor claims for torque, speed, and position inside the MS12025. The host does not sample at those rates. |
| Planner step | 50 Hz | `mppi_dt` 0.02 s where the simulator config sets it. Not the encoder rate and not the CAN bit rate. |

`acrobat-encoder-noise` and `acrobat-angle-read` query the motor encoder over CAN (`0x90`, `0x92`). They do not read the Orbis. Run them on the Jetson after `can0` is up. `hw-stream` is the Orbis rate check, and it runs on the Pi.
