#!/usr/bin/env python3
"""Orbis BR10 SPI tools (BRD01 read + BRD09 programming) for Pi 4 GPIO bit-bang.

Shared bus: SCK=GPIO21 MOSI=GPIO20 MISO=GPIO19, Vdd=5V, GND.
NCS: elbow=GPIO18 (default), shoulder=GPIO16. Idle CS lines are held high.
Part: BR10SPC14M12CD00 → 14M multiturn frame, SPI Mode 1.
Pi SPI1 hardware cannot do Mode 1 — keep spi1-1cs OFF; bit-bang only.

Examples:
  python3 scripts/test_orbis_spi1.py stream --half-us 8 --ts-us 150
  python3 scripts/test_orbis_spi1.py stream --ncs 16 --csv data/orbis_shoulder.csv --duration-s 30
  python3 scripts/test_orbis_spi1.py selfcal --ncs 16
  python3 scripts/test_orbis_spi1.py zero-here --ncs 16
  python3 scripts/test_orbis_spi1.py save --ncs 16
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from pathlib import Path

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

MISO, MOSI, SCK = 19, 20, 21
NCS_ELBOW = 18
NCS_SHOULDER = 16
# Always drive both known CS pins high when idle so a floating second Orbis cannot talk.
KNOWN_NCS = (NCS_ELBOW, NCS_SHOULDER)
UNLOCK = (0xCD, 0xEF, 0x89, 0xAB)
PROG_GAP_S = 0.002  # BRD09 ≥ 1 ms between programming bytes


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
        cand = {
            "ok": ok,
            "bit_align": align,
            "pos": pos,
            "deg": deg,
            "err": err,
            "warn": warn,
            "multiturn": mt,
            "word": word,
        }
        if ok:
            return cand
        if align == 0:
            best = cand
    return best


class BitbangOrbis:
    def __init__(
        self,
        *,
        ncs: int,
        hold_ncs_high: tuple[int, ...] = KNOWN_NCS,
        mode1: bool,
        half_clk_s: float,
        ts_s: float,
        tp_s: float,
    ) -> None:
        try:
            import lgpio
        except ImportError as exc:
            raise SystemExit("Need: sudo apt install -y python3-lgpio") from exc
        self._lg = lgpio
        self._h = lgpio.gpiochip_open(0)
        self._ncs = int(ncs)
        self._mode1 = mode1
        self._half = half_clk_s
        self._ts = ts_s
        self._tp = tp_s
        # Claim every known CS as output high first; active CS is still among them.
        claimed: set[int] = set()
        for pin in (*hold_ncs_high, self._ncs):
            if pin in claimed:
                continue
            lgpio.gpio_claim_output(self._h, pin, 1)
            claimed.add(pin)
        self._all_ncs = tuple(sorted(claimed))
        lgpio.gpio_claim_output(self._h, SCK, 0)
        lgpio.gpio_claim_output(self._h, MOSI, 0)
        lgpio.gpio_claim_input(self._h, MISO)

    def select(self, ncs: int) -> None:
        """Choose which claimed chip-select is driven low on the next transfer."""
        pin = int(ncs)
        if pin not in self._all_ncs:
            raise SystemExit(
                f"NCS GPIO{pin} was not claimed (have {list(self._all_ncs)})"
            )
        self._ncs = pin

    def close(self) -> None:
        for pin in self._all_ncs:
            self._lg.gpio_write(self._h, pin, 1)
        self._lg.gpiochip_close(self._h)

    def xfer(self, tx: list[int]) -> list[int]:
        lg, h = self._lg, self._h
        ncs = self._ncs
        lg.gpio_write(h, SCK, 0)
        lg.gpio_write(h, MOSI, 0)
        for pin in self._all_ncs:
            lg.gpio_write(h, pin, 0 if pin == ncs else 1)
        time.sleep(self._ts)
        rx: list[int] = []
        for byte_out in tx:
            byte_in = 0
            for i in range(8):
                lg.gpio_write(h, MOSI, (byte_out >> (7 - i)) & 1)
                lg.gpio_write(h, SCK, 1)
                time.sleep(self._half)
                bit = lg.gpio_read(h, MISO)
                lg.gpio_write(h, SCK, 0)
                time.sleep(self._half)
                if not self._mode1:
                    # Mode0 path already sampled on rising above; kept for flag symmetry
                    pass
                byte_in = (byte_in << 1) | (1 if bit else 0)
            rx.append(byte_in)
        for pin in self._all_ncs:
            lg.gpio_write(h, pin, 1)
        time.sleep(self._tp)
        return rx

    def prog_byte(self, cmd: int, nbytes: int = 6) -> list[int]:
        """One BRD09 programming frame: cmd is first MOSI byte; separate NCS cycle."""
        tx = [cmd & 0xFF] + [0x00] * (max(nbytes, 1) - 1)
        rx = self.xfer(tx)
        time.sleep(PROG_GAP_S)
        return rx

    def unlock(self) -> None:
        for b in UNLOCK:
            self.prog_byte(b)


def open_bus(args: argparse.Namespace) -> BitbangOrbis:
    try:
        os.nice(-10)
    except PermissionError:
        pass
    print(f"NCS=GPIO{args.ncs}  (idle high: {', '.join(f'GPIO{p}' for p in KNOWN_NCS)})")
    return BitbangOrbis(
        ncs=args.ncs,
        hold_ncs_high=KNOWN_NCS,
        mode1=not args.sample_rising,
        half_clk_s=args.half_us * 1e-6,
        ts_s=args.ts_us * 1e-6,
        tp_s=30e-6,
    )


def read_ok(bus: BitbangOrbis, args: argparse.Namespace, tries: int = 20) -> dict:
    tx = [0x00] * max(3, args.nbytes)
    last: dict = {}
    for _ in range(tries):
        raw = bus.xfer(tx)
        fr = find_frame(raw, multiturn=args.multiturn)
        last = fr
        if fr["ok"] and not fr["err"]:
            return fr
        time.sleep(args.period_s)
    raise SystemExit(
        f"No healthy CRC frame in {tries} tries "
        f"(last err={last.get('err')} warn={last.get('warn')} crc={last.get('ok')})"
    )


def cmd_stream(bus: BitbangOrbis, args: argparse.Namespace) -> int:
    tx = [0x00] * max(3, args.nbytes)
    writer = None
    csv_file = None
    if args.csv:
        path = Path(args.csv)
        path.parent.mkdir(parents=True, exist_ok=True)
        csv_file = path.open("w", newline="")
        writer = csv.DictWriter(
            csv_file,
            fieldnames=("t_s", "mt", "pos", "deg", "err", "warn", "crc_ok", "word"),
        )
        writer.writeheader()
        print(f"Logging to {path}")

    print(
        f"stream  multiturn={args.multiturn}  half={args.half_us}us  tS={args.ts_us}us"
    )
    time.sleep(0.2)
    t0 = time.perf_counter()
    ok_n = n = 0
    try:
        while True:
            if args.duration_s is not None and (time.perf_counter() - t0) >= args.duration_s:
                break
            raw = bus.xfer(tx)
            fr = find_frame(raw, multiturn=args.multiturn)
            n += 1
            if fr["ok"]:
                ok_n += 1
            t = time.perf_counter() - t0
            raw_s = ""
            if args.show_raw or not fr["ok"]:
                raw_s = "  raw=" + " ".join(f"{b:02X}" for b in raw)
            print(
                f"t={t:6.2f}  mt={fr['multiturn']:5d}  pos={fr['pos']:5d}  "
                f"{fr['deg']:7.2f}°  err={fr['err']} warn={fr['warn']}  "
                f"crc_ok={fr['ok']}  ok_rate={100.0 * ok_n / n:5.1f}%{raw_s}"
            )
            if writer is not None:
                writer.writerow(
                    {
                        "t_s": f"{t:.4f}",
                        "mt": fr["multiturn"],
                        "pos": fr["pos"],
                        "deg": f"{fr['deg']:.4f}",
                        "err": int(fr["err"]),
                        "warn": int(fr["warn"]),
                        "crc_ok": int(fr["ok"]),
                        "word": f"0x{fr['word']:04X}",
                    }
                )
            time.sleep(args.period_s)
    except KeyboardInterrupt:
        print()
    finally:
        if csv_file is not None:
            csv_file.close()
    print(f"Stopped. crc_ok {ok_n}/{n}")
    return 0


def cmd_selfcal(bus: BitbangOrbis, args: argparse.Namespace) -> int:
    print("Preflight: need green LED and no error bit.")
    fr = read_ok(bus, args)
    print(f"  now: pos={fr['pos']}  {fr['deg']:.2f}°  mt={fr['multiturn']}")
    print()
    print("BRD09 self-cal: unlock + 0x41 ('A').")
    print("Within 10 s after the beep/prompt, turn ≥1 full revolution (≤600 rpm).")
    input("LED green? Press Enter to start self-cal… ")
    bus.unlock()
    bus.prog_byte(0x41)
    print("Self-cal started — rotate now (10 s window)…")
    time.sleep(10.0)
    print("Window done. Watch LED: fast green flash = success (BRD09).")
    ncs = f" --ncs {args.ncs}" if args.ncs != NCS_ELBOW else ""
    print(f"Then run:  python3 scripts/test_orbis_spi1.py save{ncs}")
    print(
        f"Verify with: python3 scripts/test_orbis_spi1.py stream{ncs} --half-us 8 --ts-us 150"
    )
    return 0


def write_pos_offset(bus: BitbangOrbis, counts: int) -> None:
    """BRD09 absolute Pos_offset (0..16383). Replaces the register; it does not add."""
    counts &= 0x3FFF
    bus.unlock()
    bus.prog_byte(0x5A)  # 'Z'
    bus.prog_byte(0x00)
    bus.prog_byte(0x00)
    bus.prog_byte((counts >> 8) & 0xFF)
    bus.prog_byte(counts & 0xFF)
    time.sleep(0.05)


def cmd_zero_here(bus: BitbangOrbis, args: argparse.Namespace) -> int:
    fr = read_ok(bus, args)
    print(f"Current pos={fr['pos']} ({fr['deg']:.2f}°).")
    print("BRD09 Pos_offset replaces the shift register. To make this pose read 0,")
    print("write offset 0, read the raw counts, then write those counts back.")
    input("Hold joint still. Press Enter to zero this pose in RAM… ")
    write_pos_offset(bus, 0)
    raw = read_ok(bus, args)
    print(f"  raw pos={raw['pos']} ({raw['deg']:.2f}°)")
    write_pos_offset(bus, int(raw["pos"]))
    fr2 = read_ok(bus, args)
    print(f"After RAM offset: pos={fr2['pos']}  {fr2['deg']:.2f}°")
    if fr2["pos"] > 2 and fr2["pos"] < 16382:
        print("Warning: result is not near 0°. Do not save. Leave the joint still and retry.")
        return 1
    ncs = f" --ncs {args.ncs}" if args.ncs != NCS_ELBOW else ""
    print(f"Persist with:  python3 scripts/test_orbis_spi1.py save{ncs}")
    return 0


def cmd_save(bus: BitbangOrbis, args: argparse.Namespace) -> int:
    print("BRD09 save config to non-volatile memory (unlock + 0x63 'c').")
    input("Press Enter to save… ")
    bus.unlock()
    bus.prog_byte(0x63)
    print("Save sent; encoder may be busy a few ms. Re-read:")
    time.sleep(0.05)
    fr = read_ok(bus, args)
    print(f"  pos={fr['pos']}  {fr['deg']:.2f}°  mt={fr['multiturn']}  ok")
    return 0


def _common_flags() -> argparse.ArgumentParser:
    """Shared SPI timing flags (valid before or after the subcommand)."""
    c = argparse.ArgumentParser(add_help=False)
    c.add_argument("--period-s", type=float, default=0.05)
    c.add_argument("--sample-rising", action="store_true")
    c.add_argument(
        "--multiturn",
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    c.add_argument("--nbytes", type=int, default=6)
    c.add_argument("--half-us", type=float, default=8.0)
    c.add_argument("--ts-us", type=float, default=150.0)
    c.add_argument(
        "--ncs",
        type=int,
        default=NCS_ELBOW,
        help=f"Chip-select BCM pin (elbow={NCS_ELBOW}, shoulder={NCS_SHOULDER})",
    )
    return c


def build_parser() -> argparse.ArgumentParser:
    common = _common_flags()
    p = argparse.ArgumentParser(description=__doc__, parents=[common])
    sub = p.add_subparsers(dest="cmd", required=False)

    s = sub.add_parser("stream", help="Live read (default)", parents=[common])
    s.add_argument("--csv", type=Path, default=None)
    s.add_argument("--duration-s", type=float, default=None)
    s.add_argument(
        "--show-raw",
        action="store_true",
        help="Always print raw SPI bytes (also printed automatically on CRC fail)",
    )

    sub.add_parser("selfcal", help="BRD09 self-calibration trigger", parents=[common])
    sub.add_parser(
        "zero-here", help="BRD09 set offset to current angle (RAM)", parents=[common]
    )
    sub.add_parser("save", help="BRD09 save config to NVM", parents=[common])
    return p


def main(argv: list[str] | None = None) -> int:
    p = build_parser()
    # Default subcommand = stream for backward-compatible flags
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw or raw[0].startswith("-"):
        raw = ["stream", *raw]
    args = p.parse_args(raw)

    bus = open_bus(args)
    try:
        if args.cmd == "stream":
            return cmd_stream(bus, args)
        if args.cmd == "selfcal":
            return cmd_selfcal(bus, args)
        if args.cmd == "zero-here":
            return cmd_zero_here(bus, args)
        if args.cmd == "save":
            return cmd_save(bus, args)
        p.error(f"unknown command {args.cmd}")
        return 2
    finally:
        bus.close()


if __name__ == "__main__":
    raise SystemExit(main())
