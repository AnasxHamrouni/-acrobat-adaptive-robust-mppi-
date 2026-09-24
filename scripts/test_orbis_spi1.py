#!/usr/bin/env python3
"""Orbis BR10 SPI smoke test per RLS BRD01 (short / multiturn frame).

Wiring (Pi 4): SCK=GPIO21 MOSI=GPIO20 MISO=GPIO19 NCS=GPIO18, Vdd=5V, GND.

BRD01: Mode 1 (sample on falling SCK), tS≥9µs, tP≥20µs,
16-bit (or 32-bit if 14M) position+status + inverted CRC-8 poly 0x97.

Pi SPI1 cannot do Mode 1 — bit-bang only. Keep spi1-1cs overlay OFF.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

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


def crc8(data: bytes) -> int:
    t = data[0]
    for b in data[1:]:
        t = b ^ CRC_TABLE[t]
    return CRC_TABLE[t]


def decode_status_word(word: int) -> tuple[int, float, bool, bool]:
    pos = (word >> 2) & 0x3FFF
    error = (word & 0b10) == 0
    warn = (word & 0b01) == 0
    return pos, pos * 360.0 / 16384.0, error, warn


def bits_from_bytes(raw: list[int]) -> list[int]:
    bits: list[int] = []
    for b in raw:
        for i in range(7, -1, -1):
            bits.append((b >> i) & 1)
    return bits


def bytes_from_bits(bits: list[int]) -> list[int]:
    out: list[int] = []
    for i in range(0, len(bits) - 7, 8):
        v = 0
        for j in range(8):
            v = (v << 1) | bits[i + j]
        out.append(v)
    return out


def find_frame(raw: list[int], multiturn: bool) -> dict:
    """Search bit offsets for a BRD01 frame with valid inverted CRC."""
    bits = bits_from_bytes(raw)
    payload_bits = 32 if multiturn else 16
    frame_bits = payload_bits + 8
    best = {
        "ok": False,
        "bit_align": 0,
        "pos": 0,
        "deg": 0.0,
        "err": True,
        "warn": True,
        "multiturn": 0,
        "word": 0,
    }
    for align in range(0, max(1, len(bits) - frame_bits + 1)):
        chunk = bits[align : align + frame_bits]
        if len(chunk) < frame_bits:
            break
        data = bytes_from_bits(chunk)
        if multiturn:
            if len(data) < 5:
                continue
            mt = (data[0] << 8) | data[1]
            word = (data[2] << 8) | data[3]
            rx_crc = data[4]
            payload = bytes(data[:4])
        else:
            if len(data) < 3:
                continue
            mt = 0
            word = (data[0] << 8) | data[1]
            rx_crc = data[2]
            payload = bytes(data[:2])
        ok = ((rx_crc ^ 0xFF) == crc8(payload))
        pos, deg, err, warn = decode_status_word(word)
        if ok:
            return {
                "ok": True,
                "bit_align": align,
                "pos": pos,
                "deg": deg,
                "err": err,
                "warn": warn,
                "multiturn": mt,
                "word": word,
            }
        if align == 8 and not multiturn:
            # Common case from earlier logs: one leading zero byte.
            best = {
                "ok": False,
                "bit_align": align,
                "pos": pos,
                "deg": deg,
                "err": err,
                "warn": warn,
                "multiturn": mt,
                "word": word,
            }
    return best


class BitbangOrbis:
    def __init__(self, *, mode1: bool, half_clk_s: float, ts_s: float, tp_s: float) -> None:
        try:
            import lgpio
        except ImportError as exc:
            raise SystemExit("Need: sudo apt install -y python3-lgpio") from exc
        self._lg = lgpio
        self._h = lgpio.gpiochip_open(0)
        self._mode1 = mode1
        self._half = half_clk_s
        self._ts = ts_s
        self._tp = tp_s
        lgpio.gpio_claim_output(self._h, NCS, 1)
        lgpio.gpio_claim_output(self._h, SCK, 0)
        lgpio.gpio_claim_output(self._h, MOSI, 0)
        lgpio.gpio_claim_input(self._h, MISO)

    def close(self) -> None:
        self._lg.gpio_write(self._h, NCS, 1)
        self._lg.gpiochip_close(self._h)

    def xfer(self, tx: list[int]) -> list[int]:
        lg, h = self._lg, self._h
        lg.gpio_write(h, SCK, 0)
        lg.gpio_write(h, MOSI, 0)
        lg.gpio_write(h, NCS, 0)
        time.sleep(self._ts)
        rx: list[int] = []
        for byte_out in tx:
            byte_in = 0
            for i in range(8):
                lg.gpio_write(h, MOSI, (byte_out >> (7 - i)) & 1)
                if self._mode1:
                    # Rise: slave updates MISO. Sample while high, then fall.
                    lg.gpio_write(h, SCK, 1)
                    time.sleep(self._half)
                    bit = lg.gpio_read(h, MISO)
                    lg.gpio_write(h, SCK, 0)
                    time.sleep(self._half)
                else:
                    lg.gpio_write(h, SCK, 1)
                    time.sleep(self._half)
                    bit = lg.gpio_read(h, MISO)
                    lg.gpio_write(h, SCK, 0)
                    time.sleep(self._half)
                byte_in = (byte_in << 1) | (1 if bit else 0)
            rx.append(byte_in)
        lg.gpio_write(h, NCS, 1)
        time.sleep(self._tp)
        return rx


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--period-s", type=float, default=0.05)
    p.add_argument("--sample-rising", action="store_true", help="Mode 0-style sample")
    p.add_argument(
        "--multiturn",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="14M multiturn frame (default True for BR10…14M…); use --no-multiturn for 14B",
    )
    p.add_argument("--nbytes", type=int, default=6)
    p.add_argument("--half-us", type=float, default=5.0, help="Half-clock delay (µs)")
    p.add_argument("--ts-us", type=float, default=100.0, help="NCS→first clock (µs)")
    args = p.parse_args()

    try:
        os.nice(-10)
    except PermissionError:
        pass

    bus = BitbangOrbis(
        mode1=not args.sample_rising,
        half_clk_s=args.half_us * 1e-6,
        ts_s=args.ts_us * 1e-6,
        tp_s=30e-6,
    )
    edge = "Mode1/falling-setup" if not args.sample_rising else "Mode0/rising"
    print(
        f"Bit-bang {edge}  tS={args.ts_us:.0f}us  half={args.half_us:.1f}us  "
        f"multiturn={args.multiturn}"
    )
    time.sleep(0.2)
    tx = [0x00] * max(3, args.nbytes)

    ok_n = 0
    n = 0
    try:
        while True:
            raw = bus.xfer(tx)
            fr = find_frame(raw, multiturn=args.multiturn)
            n += 1
            if fr["ok"]:
                ok_n += 1
            hx = " ".join(f"{b:02X}" for b in raw)
            rate = (100.0 * ok_n / n) if n else 0.0
            print(
                f"raw=[{hx}]  bit_align={fr['bit_align']:2d}  "
                f"mt={fr['multiturn']:5d}  word=0x{fr['word']:04X}  "
                f"pos={fr['pos']:5d}  {fr['deg']:7.2f}°  "
                f"err={fr['err']} warn={fr['warn']}  "
                f"crc_ok={fr['ok']}  ok_rate={rate:5.1f}%"
            )
            time.sleep(args.period_s)
    except KeyboardInterrupt:
        print(f"\nStopped. crc_ok {ok_n}/{n}")
    finally:
        bus.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
