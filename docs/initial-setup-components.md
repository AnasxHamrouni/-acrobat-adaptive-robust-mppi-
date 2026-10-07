# Electronics components mounted on the robot

- **AC/DC power supply — Mean Well LRS-350-24**
  - Brand: Mean Well
  - Model: LRS-350-24
  - Input: AC mains, 100–240 VAC class supply
  - Output: 24 V DC, 14.6 A
  - Rated power: 350 W

- **DC/DC buck converter — adjustable high-current step-down module**
  - Brand/model: Unknown
  - Input: 24 V DC from Mean Well supply
  - Output: Adjustable DC output, likely 5 V DC
  - Controls: `V-ADJ` voltage adjustment, `I-ADJ` current-limit adjustment
  - Status: Output voltage should be measured

- **Single-channel relay module — HL-51 V1.0**
  - Brand: BESTEP
  - Model/PCB: HL-51 V1.0
  - Contacts: `NC`, `COM`, `NO`
  - Control terminals: `VCC`, `IN1`, `GND`

- **Emergency-stop pushbutton**
  - Brand/model: Unknown
  - Type: Panel-mounted mushroom E-stop
  - Connection: Signal wire to relay `IN1`; ground wire shared with relay, buck `OUT−`, and Raspberry Pi ground

- **Single-board computer — Raspberry Pi 4 Model B**
  - Brand: Raspberry Pi
  - Model: Raspberry Pi 4 Model B
  - Supply: 5 V through USB-C
  - Interfaces used: GPIO header for the two Orbis encoders on SPI0. The CAN HAT is removed
  - Current map: `docs/bench-wiring.md`

- **Motor CAN — AVerMedia NX215 on the Jetson Xavier NX**
  - The Waveshare HAT is no longer on the Pi
  - Native controller `mttcan`, interface `can0`, classical 1 Mbit/s
  - Elbow motor wires: green = CANH (terminal A9), purple = CANL (terminal A8), plus GND on A2

- **Shoulder integrated actuator assembly**
  - Brand/model: To verify
  - Supply: 24 V DC
  - Communication: CAN0
  - Internal electronics: likely integrated motor driver and encoder electronics

- **Elbow integrated actuator assembly — LK-TECH MS12025 V3**
  - Brand: LK-TECH / Lingkong / LKMTECH
  - Model: MS12025 V3
  - Type: Flat integrated BLDC servo with integrated driver and encoder
  - Supply: 24 V DC
  - Nominal current: 1.5 A
  - Nominal torque: 3.5 N·m
  - Stall torque: 5.0 N·m
  - Nominal speed: 40 rpm
  - Max speed: 96 rpm
  - Outer diameter: 120 mm
  - Length: 46 mm
  - Mass: 1145 g
  - Pole pairs: 21
  - Encoder: listed 15-bit, 0.022°; observed 14-bit, 16384 counts/rev on the bench
  - CAN bitrate: 1 Mbit/s
  - Driver input range: 8–30 V
  - Driver current: 4 A nominal, 7 A burst

- **24 V power distribution junction / split point**
  - Brand/model: Unknown
  - Input: One 24 V positive line and one relay-switched 24 V negative line
  - Outputs: Two 24 V pairs, one to each actuator

- **IEC AC inlet with rocker switch**
  - Brand/model: Unknown
  - Function: AC mains connection and enclosure power switch
