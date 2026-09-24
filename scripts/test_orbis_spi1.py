#!/usr/bin/env python3
"""Orbis BR10 SPI smoke test per RLS BRD01 (short position frame).

Wiring (Pi 4):
  SCK  -> GPIO21 (pin 40)
  MOSI -> GPIO20 (pin 38)
  MISO -> GPIO19 (pin 35)
  NCS  -> GPIO18 (pin 12)
  Vdd  -> 5 V
  GND  -> GND

BRD01 requirements this script enforces:
  - SPI Mode 1 (CPOL=0, CPHA=1): data changes on rising SCK, sample on falling
  - tS ≥ 9 µs (14B) after NCS↓ before first SCK
  - tP ≥ 20 µs with NCS high between frames
  - Null/unknown command → 16-bit (position + status) + 8-bit inverted CRC
  - Position = bits 15:2 (14-bit, left-aligned); status bits active-low
  - CRC-8 poly 0x97 over payload; compare to ~CRC_byte

Pi hardware SPI1 (bcm2835-aux) only supports mode 0/2, so default path is
GPIO bit-bang Mode 1 on the pins above. Optional --hw uses /dev/spidev1.0
(mode 0) for debugging only — it will not match BRD01.
"""

from __future__ import annotations

import argparse
import sys
import time

# Orbis CRC-8 lookup, polynomial 0x97 (BRD01 appendix / CRCD01)
CRC_TABLE = [
    0x00, 0x97, 0xB9, 0x2E, 0xE5, 0x72, 0x5C, 0xCB, 0x5D, 0xCA, 0xE4, 0x73, 0xB8, 0x2F, 0x01, 0x96,
    0xBA, 0x2D, 0x03, 0x94, 0x5F, 0xC8, 0xE6, 0x71, 0xE7, 0x70, 0x5E, 0xC9, 0x02, 0x95, 0xBB, 0x2C,
    0xE3, 0x74, 0x5A, 0xCD, 0x06, 0x91, 0xBF, 0x28, 0xBE, 0x29, 0x07, 0x90, 0x5B, 0xCC, 0xE2, 0x75,
    0x59, 0xCE, 0xE0, 0x77, 0xBC, 0x2B, 0x05, 0x92, 0x04, 0x93, 0xBD, 0x2A, 0xE1, 0x76, 0x58, 0xCF,
    0x51, 0xC6, 0xE8, 0x7F, 0xB4, 0x23, 0x0D, 0x9A, 0x0C, 0x9B, 0xB5, 0x22, 0xE9, 0x7E, 0x50, 0xC7,
    0xEB, 0x7C, 0x52, 0xC5, 0x0E, 0x99, 0xB7, 0x20, 0xB6, 0x21, 0x0F, 0x98, 0x53, 0xC4, 0xEA, 0x7D,
    0xB2, 0x25, 0x0B, 0x9C, 0x57, 0xC0, 0xEE, 0x79, 0xEF, 0x78, 0x56, 0xC1, 0x0A, 0x9D, 0xB3, 0x24,
    0x08, 0x9F, 0xB1, 0x26, 0xED, 0x7A, 0x54, 0xC3, 0x55, 0xC2, 0xEC, 0x7B, 0xB0, 0x27, 0x09, 0x9E,
    0xA2, 0x35, 0x1B, 0x8C, 0x47, 0xD0, 0xFE, 0x69, 0xFF, 0x68, 0x46, 0xD1, 0x1A, 0x8D, 0xA3, 0x34,
    0x18, 0x8F, 0xA1, 0x36, 0xFD, 0x6A, 0x44, 0xD3, 0x45, 0xD2, 0xFC, 0x6B, 0xA0, 0x37, 0x19, 0x8E,
    0x41, 0xD6, 0xF8, 0x6F, 0xA4, 0x33, 0x1D, 0x8A, 0x1C, 0x8B, 0xA5, 0x32, 0xF9, 0x6E, 0x40, 0xD7,
    0xFB, 0x6C, 0x42, 0xD5, 0x1E, 0x89, 0xA7, 0x30, 0xA6, 0x31, 0x1F, 0x88, 0x43, 0xD4, 0xFA, 0x6D,
    0xF3, 0x64, 0x4A, 0xDD, 0x16, 0x81, 0xAF, 0x38, 0xAE, 0x39, 0x17, 0x80, 0x4B, 0xDC, 0xF2, 0x65,
    0x49, 0xDE, 0xF0, 0x67, 0xAC, 0x3B, 0x15, 0x82, 0x14, 0x83, 0xAD, 0x3A, 0xF1, 0x66, 0x48, 0xDF,
    0x10, 0x87, 0xA9, 0x3E, 0xF5, 0x62, 0x4C, 0xDB, 0x4D, 0xDA, 0xF4, 0x63, 0xA8, 0x3F, 0x11, 0x86,
    0xAA, 0x3D, 0x13, 0x84, 0x4F, 0xD8, 0xF6, 0x61, 0xF7, 0x60, 0x4E, 0xD9, 0x12, 0x85, 0xAB, 0x3C,
]

NCS, MISO, MOSI, SCK = 18, 19, 20, 21
TS_S = 12e-6  # ≥ 9 µs (14B)
TP_S = 25e-6  # ≥ 20 µs
HALF_CLK_S = 1e-6  # ~500 kHz bit-bang


def crc8(data: bytes) -> int:
    t = data[0]
    for b in data[1:]:
        t = b ^ CRC_TABLE[t]
    return CRC_TABLE[t]


def decode_short(raw: list[int]) -> tuple[int, float, bool, bool, bool]:
    """BRD01 short frame: 2 bytes position+status + 1 inverted CRC."""
    if len(raw) < 3:
        raise ValueError("need ≥3 bytes")
    word = (raw[0] << 8) | raw[1]
    pos = (word >> 2) & 0x3FFF
    error = (word & 0b10) == 0  # active-low
    warn = (word & 0b01) == 0
    crc_ok = ((raw[2] ^ 0xFF) == crc8(bytes(raw[:2])))
    deg = pos * 360.0 / 16384.0
    return pos, deg, error, warn, crc_ok


class BitbangOrbis:
    """GPIO SPI Mode 1 master with BRD01 tS / tP (uses lgpio)."""

    def __init__(self) -> None:
        try:
            import lgpio
        except ImportError as exc:
            raise SystemExit(
                "Need lgpio: sudo apt install -y python3-lgpio"
            ) from exc
        self._lg = lgpio
        self._h = lgpio.gpiochip_open(0)
        lgpio.gpio_claim_output(self._h, NCS, 1)
        lgpio.gpio_claim_output(self._h, SCK, 0)  # idle low (CPOL=0)
        lgpio.gpio_claim_output(self._h, MOSI, 0)
        lgpio.gpio_claim_input(self._h, MISO)

    def close(self) -> None:
        self._lg.gpio_write(self._h, NCS, 1)
        self._lg.gpiochip_close(self._h)

    def xfer(self, tx: list[int]) -> list[int]:
        lg, h = self._lg, self._h
        lg.gpio_write(h, NCS, 0)
        time.sleep(TS_S)
        rx: list[int] = []
        for byte_out in tx:
            byte_in = 0
            for i in range(8):
                # Mode 1: change data, rising edge (slave shifts), falling (master samples)
                lg.gpio_write(h, MOSI, (byte_out >> (7 - i)) & 1)
                lg.gpio_write(h, SCK, 1)
                time.sleep(HALF_CLK_S)
                lg.gpio_write(h, SCK, 0)
                bit = lg.gpio_read(h, MISO)
                byte_in = (byte_in << 1) | (1 if bit else 0)
                time.sleep(HALF_CLK_S)
            rx.append(byte_in)
        lg.gpio_write(h, NCS, 1)
        time.sleep(TP_S)
        return rx


class HwSpidevOrbis:
    """Hardware spidev — Pi SPI1 cannot do Mode 1; debug only."""

    def __init__(self, bus: int, device: int, hz: int, mode: int) -> None:
        import spidev

        self._spi = spidev.SpiDev()
        self._spi.open(bus, device)
        self._spi.bits_per_word = 8
        self._spi.max_speed_hz = hz
        self._spi.mode = mode

    def close(self) -> None:
        self._spi.close()

    def xfer(self, tx: list[int]) -> list[int]:
        return list(self._spi.xfer2(tx))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--hw",
        action="store_true",
        help="Use /dev/spidev (Mode 0/2 only on SPI1; not BRD01-compliant)",
    )
    p.add_argument("--bus", type=int, default=1)
    p.add_argument("--device", type=int, default=0)
    p.add_argument("--hz", type=int, default=500_000)
    p.add_argument("--mode", type=int, default=0, choices=(0, 2))
    p.add_argument("--period-s", type=float, default=0.05)
    p.add_argument(
        "--cmd",
        default="00",
        help="MOSI command byte hex (00=short position; 64=detailed status+pos)",
    )
    args = p.parse_args()
    cmd = int(args.cmd, 16) & 0xFF

    # Short frame: 1 command clocked while first data byte returns, then 2 more bytes.
    # For cmd 0x00 / unknown: total 3 bytes on wire (pos+status + CRC).
    # For 0x64 detailed status: BRD01 adds 1 status byte → 4 bytes after aligning
    # with command overlap → transfer 4 zeros after cmd in same CS frame: 1+3 or 4 total.
    if cmd == 0x64:
        tx = [cmd, 0x00, 0x00, 0x00]  # pos+status (2) + detail (1) + CRC; first byte is cmd on MOSI
        # Actually BRD01: always first 16 bits pos+status, then requested data, then CRC.
        # Command is the first MOSI byte overlapping the first MISO byte of the frame.
        # So for detailed status (8 bits extra): 16+8+8 = 32 bits = 4 bytes total MISO.
        tx = [cmd, 0x00, 0x00, 0x00]
    else:
        tx = [cmd, 0x00, 0x00]

    if args.hw:
        bus = HwSpidevOrbis(args.bus, args.device, args.hz, args.mode)
        print(
            f"HW spidev{args.bus}.{args.device} mode={args.mode} "
            f"(not Mode 1 — expect bad CRC on SPI1)"
        )
    else:
        bus = BitbangOrbis()
        print("Bit-bang SPI Mode 1 on GPIO18/19/20/21 (BRD01 tS/tP)")

    time.sleep(0.2)
    try:
        while True:
            raw = bus.xfer(tx)
            if cmd == 0x64 and len(raw) >= 4:
                # pos+status in raw[0:2], detail raw[2], CRC raw[3]
                pos, deg, err, warn, _ = decode_short([raw[0], raw[1], 0])
                crc_ok = ((raw[3] ^ 0xFF) == crc8(bytes(raw[:3])))
                detail = raw[2]
                hx = " ".join(f"{b:02X}" for b in raw)
                print(
                    f"raw=[{hx}]  pos={pos:5d}  {deg:7.2f}°  "
                    f"err={err} warn={warn} detail=0x{detail:02X} crc_ok={crc_ok}"
                )
            else:
                pos, deg, err, warn, crc_ok = decode_short(raw)
                hx = " ".join(f"{b:02X}" for b in raw)
                print(
                    f"raw=[{hx}]  pos={pos:5d}  {deg:7.2f}°  "
                    f"err={err} warn={warn} crc_ok={crc_ok}"
                )
            time.sleep(args.period_s)
    except KeyboardInterrupt:
        print()
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
