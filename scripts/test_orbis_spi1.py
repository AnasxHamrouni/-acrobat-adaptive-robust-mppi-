#!/usr/bin/env python3
"""Orbis BR10 SPI tools (BRD01 read + BRD09 programming) for Pi 4 GPIO bit-bang.

Shared bus: SCK=GPIO21 MOSI=GPIO20 MISO=GPIO19, Vdd=5V, GND.
NCS: elbow=GPIO18 (default), shoulder=GPIO16. Idle CS lines are held high.
Part: BR10SPC14M12CD00 → 14M multiturn frame, SPI Mode 1.
Pi SPI1 hardware cannot do Mode 1 — keep spi1-1cs OFF; bit-bang only.

Examples:
  python3 scripts/test_orbis_spi1.py stream --half-us 8 --ts-us 150
  python3 scripts/test_orbis_spi1.py stream --ncs 16 --csv data/orbis_shoulder.csv --duration-s 30
  python3 scripts/test_orbis_spi1.py degree-wheel --half-us 8 --ts-us 150
  python3 scripts/test_orbis_spi1.py selfcal --ncs 16
  python3 scripts/test_orbis_spi1.py zero-here --ncs 16
  python3 scripts/test_orbis_spi1.py save --ncs 16
"""

from __future__ import annotations

import argparse
import csv
import math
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
# Main SPI (SPI0) chip-selects. The aux block on GPIO18–21 cannot do Mode 1.
SPI0_CE_ELBOW = 8    # physical pin 24, /dev/spidev0.0
SPI0_CE_SHOULDER = 7  # physical pin 26, /dev/spidev0.1
ORBIS_MAX_SCK_HZ = 4_000_000  # BRD01
ORBIS_TS_S = 9e-6             # BRD01, 14-bit, after NCS falls
ORBIS_TP_S = 20e-6            # BRD01, NCS high between frames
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


def continuous_deg(frame: dict) -> float:
    """Unwrapped angle. Extra whole turns cancel in a difference."""
    return (float(frame["multiturn"]) + float(frame["pos"]) / 16384.0) * 360.0


def degree_marks(step_deg: float) -> list[float]:
    """Wheel lines for one turn, plus the return to the same 0° line."""
    if step_deg <= 0.0 or step_deg > 180.0:
        raise SystemExit("degree step must be between 0 and 180")
    marks = []
    mark = 0.0
    while mark < 360.0 - 1e-9:
        marks.append(mark)
        mark += step_deg
    marks.append(360.0)
    return marks


def hold_summary(frames: list[dict]) -> dict[str, float]:
    """Mean unwrapped angle of CRC-good frames with no error bit."""
    good = [continuous_deg(frame) for frame in frames if frame.get("ok") and not frame.get("err")]
    bad = len(frames) - len(good)
    if not good:
        return {"n_ok": 0.0, "n_bad": float(bad), "mean_deg": 0.0, "std_deg": 0.0, "encoder_deg": 0.0}
    mean = sum(good) / len(good)
    var = sum((value - mean) ** 2 for value in good) / len(good)
    return {
        "n_ok": float(len(good)),
        "n_bad": float(bad),
        "mean_deg": mean,
        "std_deg": var**0.5,
        "encoder_deg": mean % 360.0,
    }


def pass_errors(marks: list[float], continuous: list[float]) -> list[float]:
    """Encoder change from this pass's 0° line, minus the wheel mark."""
    zero = continuous[0]
    return [(angle - zero) - mark for angle, mark in zip(continuous, marks)]


def _solve3(ata: list[list[float]], atb: list[float]) -> list[float]:
    matrix = [row + [atb[index]] for index, row in enumerate(ata)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda row: abs(matrix[row][col]))
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        scale = matrix[col][col]
        if abs(scale) < 1e-12:
            return [0.0, 0.0, 0.0]
        for row in range(3):
            if row == col:
                continue
            factor = matrix[row][col] / scale
            for k in range(col, 4):
                matrix[row][k] -= factor * matrix[col][k]
    return [matrix[index][3] / matrix[index][index] for index in range(3)]


def once_per_turn_amplitude(marks: list[float], errors: list[float]) -> float:
    """Amplitude, in degrees, of a + b sin(mark) + c cos(mark). Skips the 360° closure."""
    ata = [[0.0, 0.0, 0.0] for _ in range(3)]
    atb = [0.0, 0.0, 0.0]
    used = 0
    for mark, error in zip(marks, errors):
        if mark >= 360.0 - 1e-6:
            continue
        row = [1.0, math.sin(math.radians(mark)), math.cos(math.radians(mark))]
        for i in range(3):
            atb[i] += row[i] * error
            for j in range(3):
                ata[i][j] += row[i] * row[j]
        used += 1
    if used < 4:
        return 0.0
    _offset, sine, cosine = _solve3(ata, atb)
    return math.hypot(sine, cosine)


def pair_read_ceiling_hz(
    *,
    nbytes: int = 5,
    sck_hz: int = ORBIS_MAX_SCK_HZ,
    ts_s: float = ORBIS_TS_S,
    tp_s: float = ORBIS_TP_S,
) -> float:
    """Back-to-back rate for both encoders at the Orbis clock and chip-select limits."""
    frame_s = (nbytes * 8) / float(sck_hz)
    return 1.0 / (2.0 * (ts_s + frame_s + tp_s))


def _busy_wait(seconds: float) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        pass


class HardwareOrbis:
    """Mode 1 on Pi SPI0. The peripheral shifts the bits; GPIO only times NCS.

    Kernel chip-select rises too soon for the Orbis tS of 9 µs, so CE0/CE1 are
    driven here and ``no_cs`` is set on the SPI device. Clock stays at 4 MHz.
    """

    def __init__(self, *, sck_hz: int = ORBIS_MAX_SCK_HZ, nbytes: int = 5) -> None:
        if sck_hz <= 0 or sck_hz > ORBIS_MAX_SCK_HZ:
            raise SystemExit(f"Orbis SCK must be 1..{ORBIS_MAX_SCK_HZ} Hz")
        try:
            import spidev
        except ImportError as exc:
            raise SystemExit("Need: sudo apt install -y python3-spidev") from exc
        try:
            import lgpio
        except ImportError as exc:
            raise SystemExit("Need: sudo apt install -y python3-lgpio") from exc
        self._nbytes = nbytes
        self._tx = [0x00] * nbytes
        self._lg = lgpio
        self._h = lgpio.gpiochip_open(0)
        for pin in (SPI0_CE_ELBOW, SPI0_CE_SHOULDER):
            lgpio.gpio_claim_output(self._h, pin, 1)
        self._spi = spidev.SpiDev()
        self._spi.open(0, 0)
        self._spi.mode = 1
        self._spi.max_speed_hz = int(sck_hz)
        self._spi.no_cs = True

    def close(self) -> None:
        for pin in (SPI0_CE_ELBOW, SPI0_CE_SHOULDER):
            self._lg.gpio_write(self._h, pin, 1)
        self._spi.close()
        self._lg.gpiochip_close(self._h)

    def read(self, ncs: int) -> dict:
        lg, h = self._lg, self._h
        lg.gpio_write(h, ncs, 0)
        _busy_wait(ORBIS_TS_S)
        raw = self._spi.xfer2(self._tx)
        lg.gpio_write(h, ncs, 1)
        _busy_wait(ORBIS_TP_S)
        return find_frame(list(raw), multiturn=True)

    def read_pair(self) -> tuple[dict, dict]:
        return self.read(SPI0_CE_ELBOW), self.read(SPI0_CE_SHOULDER)


def cmd_hw_stream(args: argparse.Namespace) -> int:
    bus = HardwareOrbis(sck_hz=args.sck_hz, nbytes=args.nbytes)
    print(
        f"SPI0 Mode 1 at {args.sck_hz} Hz. "
        f"Elbow CE0 GPIO{SPI0_CE_ELBOW}, shoulder CE1 GPIO{SPI0_CE_SHOULDER}."
    )
    print(f"Datasheet pair ceiling at this clock: {pair_read_ceiling_hz(nbytes=args.nbytes, sck_hz=args.sck_hz):.0f} Hz")
    t0 = time.perf_counter()
    n = ok_n = 0
    try:
        while True:
            if args.duration_s is not None and (time.perf_counter() - t0) >= args.duration_s:
                break
            elbow, shoulder = bus.read_pair()
            n += 1
            if elbow["ok"] and shoulder["ok"] and not elbow["err"] and not shoulder["err"]:
                ok_n += 1
            elapsed = time.perf_counter() - t0
            rate = n / elapsed if elapsed else 0.0
            print(
                f"\rt={elapsed:6.2f}  elbow {elbow['deg']:7.2f}°  "
                f"shoulder {shoulder['deg']:7.2f}°  "
                f"crc {100.0 * ok_n / n:5.1f}%  {rate:7.0f} pairs/s   ",
                end="",
                flush=True,
            )
    except KeyboardInterrupt:
        print()
    finally:
        bus.close()
    elapsed = time.perf_counter() - t0
    print(f"\nStopped. pairs={n}  crc_ok={ok_n}  {n / elapsed if elapsed else 0:.0f} Hz")
    return 0 if n and ok_n == n else 1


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


def _sample_hold(bus: BitbangOrbis, args: argparse.Namespace, seconds: float, on_sample) -> list[dict]:
    tx = [0x00] * max(3, args.nbytes)
    t0 = time.perf_counter()
    frames: list[dict] = []
    while True:
        elapsed = time.perf_counter() - t0
        if elapsed >= seconds:
            break
        raw = bus.xfer(tx)
        frame = find_frame(raw, multiturn=args.multiturn)
        frame["t"] = elapsed
        frames.append(frame)
        on_sample(elapsed, frame)
        time.sleep(args.period_s)
    return frames


def _print_degree_summary(marks: list[float], by_pass: list[list[float]]) -> None:
    passes = len(by_pass)
    print()
    print("Error = (encoder change from this pass's 0° line) − wheel mark")
    header = "mark".rjust(6) + "".join(f"  pass{index + 1}".rjust(8) for index in range(passes))
    header += "    mean   spread"
    print(header)
    mean_errors: list[float] = []
    body_marks: list[float] = []
    for index, mark in enumerate(marks):
        errors = [pass_errors_row[index] for pass_errors_row in by_pass]
        mean = sum(errors) / len(errors)
        spread = max(errors) - min(errors)
        if mark < 360.0 - 1e-6:
            mean_errors.append(mean)
            body_marks.append(mark)
        cells = "".join(f"{error:+8.2f}" for error in errors)
        label = "360" if mark >= 360.0 - 1e-6 else f"{mark:.0f}"
        print(f"{label:>6}{cells}{mean:+8.2f}{spread:8.2f}")
    peak = max(mean_errors) - min(mean_errors)
    amplitude = once_per_turn_amplitude(body_marks, mean_errors)
    closure = [row[-1] for row in by_pass]
    print()
    print(f"Peak-to-peak of the mean error over the marks: {peak:.2f}°")
    print(f"Once-per-turn wave amplitude: {amplitude:.2f}°  (peak-to-peak {2.0 * amplitude:.2f}°)")
    print(
        "Closure, encoder change minus 360° when the pointer is back on the 0° line: "
        + ", ".join(f"{error:+.2f}°" for error in closure)
    )
    print("A wave that rises and falls once around the circle is leftover shaft bend.")
    print("The closure alone hides that wave. A few tenths of a degree is at the card's resolution.")


def cmd_degree_wheel(bus: BitbangOrbis, args: argparse.Namespace) -> int:
    marks = degree_marks(args.step_deg)
    path = Path(args.csv)
    path.parent.mkdir(parents=True, exist_ok=True)
    csv_file = path.open("w", newline="")
    writer = csv.DictWriter(
        csv_file,
        fieldnames=(
            "pass",
            "mark_deg",
            "encoder_deg",
            "continuous_deg",
            "std_deg",
            "n_ok",
            "n_bad",
            "delta_from_zero_deg",
            "error_deg",
        ),
    )
    writer.writeheader()
    csv_file.flush()
    print("Elbow degree-wheel check. This does not zero or recalibrate the encoder.")
    print("E-stop pressed. Turn the elbow one way only, toward higher marks.")
    print("Watch the cable. Orange or red on the encoder means the gap left the valid range.")
    print(f"Each mark is held for {args.hold_s:.0f}s. Passes: {args.passes}. Log: {path}")
    print("Enter = pointer is on the line and still.  r = restart this pass.  q = stop and save.")
    by_pass: list[list[float]] = []
    try:
        for pass_index in range(1, args.passes + 1):
            print()
            print(f"===== Pass {pass_index}/{args.passes} =====")
            continuous_zero: float | None = None
            errors: list[float] = []
            mark_index = 0
            while mark_index < len(marks):
                mark = marks[mark_index]
                label = "the 0° line again (one full turn)" if mark >= 360.0 - 1e-6 else f"{mark:.0f}°"
                print()
                print(f"Pass {pass_index}/{args.passes}  —  put the pointer on {label}.")
                answer = input("Enter when still on the mark, r to restart this pass, q to stop: ").strip().lower()
                if answer == "q":
                    print("Stopped. Partial log kept.")
                    if by_pass:
                        _print_degree_summary(marks, by_pass)
                    return 0
                if answer == "r":
                    print("Restarting this pass. Go back to the 0° line.")
                    continuous_zero = None
                    errors = []
                    mark_index = 0
                    continue
                accepted: dict[str, float] | None = None
                while accepted is None:
                    print(f"Hold still on {label} for {args.hold_s:.0f}s.")

                    def _show(elapsed: float, frame: dict, _mark: float = mark) -> None:
                        if not frame.get("ok") or frame.get("err"):
                            text = f"HOLD  mark {_mark:6.0f}°   no valid frame   {elapsed:4.1f}/{args.hold_s:.0f}s"
                        else:
                            encoder = continuous_deg(frame) % 360.0
                            text = f"HOLD  mark {_mark:6.0f}°   encoder {encoder:7.2f}°   {elapsed:4.1f}/{args.hold_s:.0f}s"
                            if continuous_zero is not None:
                                change = continuous_deg(frame) - continuous_zero
                                text += f"   change {change:+7.2f}°   error {change - _mark:+6.2f}°"
                        print("\r" + text + "   ", end="", flush=True)

                    frames = _sample_hold(bus, args, args.hold_s, _show)
                    print()
                    summary = hold_summary(frames)
                    if summary["n_ok"] < 5:
                        print("Too few valid frames. Settle and the mark will be sampled again.")
                        continue
                    if summary["std_deg"] > args.still_deg:
                        print(
                            f"Hold spread is {summary['std_deg']:.2f}°. The link was moving."
                        )
                        keep = input("Enter = sample again, k = keep this sample: ").strip().lower()
                        if keep != "k":
                            continue
                    accepted = summary
                assert accepted is not None
                if continuous_zero is None:
                    continuous_zero = accepted["mean_deg"]
                delta = accepted["mean_deg"] - continuous_zero
                error = delta - mark
                if mark_index == 1 and delta < -5.0:
                    print("Encoder moved toward lower marks. Turn toward higher marks. Restarting this pass.")
                    continuous_zero = None
                    errors = []
                    mark_index = 0
                    continue
                errors.append(error)
                print(
                    f"locked  mark {mark:6.0f}°   encoder {accepted['encoder_deg']:7.2f}°"
                    f"   spread {accepted['std_deg']:.3f}°   change {delta:+7.2f}°   error {error:+6.2f}°"
                )
                writer.writerow(
                    {
                        "pass": pass_index,
                        "mark_deg": f"{mark:.1f}",
                        "encoder_deg": f"{accepted['encoder_deg']:.4f}",
                        "continuous_deg": f"{accepted['mean_deg']:.4f}",
                        "std_deg": f"{accepted['std_deg']:.4f}",
                        "n_ok": int(accepted["n_ok"]),
                        "n_bad": int(accepted["n_bad"]),
                        "delta_from_zero_deg": f"{delta:.4f}",
                        "error_deg": f"{error:.4f}",
                    }
                )
                csv_file.flush()
                mark_index += 1
            by_pass.append(errors)
    except KeyboardInterrupt:
        print("\nStopped. Partial log kept.")
    finally:
        csv_file.close()
    if by_pass:
        _print_degree_summary(marks, by_pass)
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

    wheel = sub.add_parser(
        "degree-wheel",
        help="Guided elbow check against a 30° degree wheel",
        parents=[common],
    )
    wheel.add_argument("--csv", type=Path, default=Path("data/elbow_degree_wheel.csv"))
    wheel.add_argument("--passes", type=int, default=3)
    wheel.add_argument("--hold-s", type=float, default=3.0)
    wheel.add_argument("--step-deg", type=float, default=30.0)
    wheel.add_argument(
        "--still-deg",
        type=float,
        default=0.25,
        help="Hold standard deviation above this asks for another sample",
    )

    hw = sub.add_parser(
        "hw-stream",
        help="Both encoders on Pi SPI0, hardware Mode 1 (not bit-bang)",
        parents=[common],
    )
    hw.add_argument("--sck-hz", type=int, default=ORBIS_MAX_SCK_HZ)
    hw.add_argument("--duration-s", type=float, default=None)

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

    if args.cmd == "hw-stream":
        return cmd_hw_stream(args)

    bus = open_bus(args)
    try:
        if args.cmd == "stream":
            return cmd_stream(bus, args)
        if args.cmd == "degree-wheel":
            return cmd_degree_wheel(bus, args)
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
