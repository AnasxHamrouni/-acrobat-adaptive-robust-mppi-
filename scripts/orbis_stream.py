#!/usr/bin/env python3
"""Fixed-rate, time-stamped log of both Orbis encoders on Pi SPI0 (gates D1–D3).

    python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 1800
    python3 scripts/orbis_stream.py --rate-hz 1000 --duration-s 1800 --send 192.168.77.1:5600

Every sample gets a sequence number, CLOCK_MONOTONIC and CLOCK_REALTIME
nanoseconds (the midpoint of the pair read), the raw multiturn count and
14-bit position of each encoder, and its CRC, error, and warning bits. The
REALTIME stamp is only comparable with the Jetson after chrony has locked
(gate C1).

Writes ``data/YYYY-MM-DD/orbis_stream_HHMMSS/`` with ``samples.csv`` and
``summary.json``. ``--send`` also sends each sample as one UDP packet for
``orbis_rx.py`` on the Jetson.

Wiring and SPI settings are in docs/bench-wiring.md. This reads the encoders
only; it never touches the motor.
"""

from __future__ import annotations

import argparse
import csv
import math
import socket
import sys
import time
from array import array
from pathlib import Path
from typing import Any, Callable, Protocol

sys.path.insert(0, str(Path(__file__).resolve().parent))
import benchlib  # noqa: E402
import orbis_wire  # noqa: E402

RATE_HZ_MAX = 5000.0
SPIN_NS = 300_000
LATE_FACTOR = 1.5
DECIMATED_HZ = 50.0

CSV_FIELDS = (
    "seq", "t_real_ns", "t_mono_ns", "read_us", "sched_late_us",
    "elbow_ok", "elbow_err", "elbow_warn", "elbow_mt", "elbow_pos", "elbow_deg",
    "shoulder_ok", "shoulder_err", "shoulder_warn", "shoulder_mt", "shoulder_pos", "shoulder_deg",
)


class PairReader(Protocol):
    def read_pair(self) -> tuple[dict, dict]: ...

    def close(self) -> None: ...


class _JointStats:
    def __init__(self) -> None:
        self.counts = array("d")
        self.crc_fail = 0
        self.error = 0
        self.warn = 0

    def add(self, joint: orbis_wire.Joint) -> None:
        if not joint.crc_ok:
            self.crc_fail += 1
            return
        if joint.error:
            self.error += 1
        if joint.warn:
            self.warn += 1
        if joint.valid:
            self.counts.append(float(joint.counts))


def _noise(counts: array, rate_hz: float) -> dict[str, Any]:
    values = list(counts)
    if len(values) < 3:
        return {"n": len(values), "std_counts": None, "p2p_counts": None,
                "vel_std_dps_full_rate": None, "vel_std_dps_50hz": None}
    deg_per_count = 360.0 / orbis_wire.COUNTS_PER_REV
    vel_full = [(b - a) * deg_per_count * rate_hz for a, b in zip(values, values[1:])]
    step = max(1, int(round(rate_hz / DECIMATED_HZ)))
    dec = values[::step]
    vel_dec = [(b - a) * deg_per_count * (rate_hz / step) for a, b in zip(dec, dec[1:])]
    return {
        "n": len(values),
        "std_counts": benchlib.std(values),
        "p2p_counts": max(values) - min(values),
        "vel_std_dps_full_rate": benchlib.std(vel_full),
        "vel_std_dps_50hz": benchlib.std(vel_dec) if len(vel_dec) >= 2 else None,
        "note": "Only a noise figure if the arm was still for the whole run (gate D2).",
    }


def run_stream(
    reader: PairReader,
    *,
    rate_hz: float,
    duration_s: float | None,
    on_sample: Callable[[orbis_wire.Sample, float, float], None],
    should_stop: Callable[[], bool] = lambda: False,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Read pairs on a fixed schedule. ``on_sample(sample, read_us, late_us)`` gets each one."""
    period_ns = int(round(1e9 / rate_hz))
    intervals = array("d")
    late_us = array("d")
    read_us_all = array("d")
    elbow = _JointStats()
    shoulder = _JointStats()
    skipped_slots = 0
    seq = 0
    start_ns = time.monotonic_ns()
    next_ns = start_ns
    end_ns = None if duration_s is None else start_ns + int(duration_s * 1e9)
    last_mono: int | None = None
    last_progress = start_ns
    interrupted = False
    try:
        while not should_stop():
            now = time.monotonic_ns()
            if end_ns is not None and now >= end_ns:
                break
            wait = next_ns - now
            if wait > SPIN_NS:
                time.sleep((wait - SPIN_NS) / 1e9)
                continue
            while time.monotonic_ns() < next_ns:
                pass
            t0_mono = time.monotonic_ns()
            t0_real = time.time_ns()
            e_frame, s_frame = reader.read_pair()
            t1_mono = time.monotonic_ns()
            half = (t1_mono - t0_mono) // 2
            sample = orbis_wire.Sample(
                seq=seq,
                t_real_ns=t0_real + half,
                t_mono_ns=t0_mono + half,
                read_ns=t1_mono - t0_mono,
                elbow=orbis_wire.joint_from_frame(e_frame),
                shoulder=orbis_wire.joint_from_frame(s_frame),
            )
            read_us = (t1_mono - t0_mono) / 1000.0
            late = (t0_mono - next_ns) / 1000.0
            on_sample(sample, read_us, late)
            elbow.add(sample.elbow)
            shoulder.add(sample.shoulder)
            read_us_all.append(read_us)
            late_us.append(late)
            if last_mono is not None:
                intervals.append((sample.t_mono_ns - last_mono) / 1000.0)
            last_mono = sample.t_mono_ns
            seq += 1
            next_ns += period_ns
            after = time.monotonic_ns()
            if after - next_ns > period_ns:
                missed = (after - next_ns) // period_ns
                skipped_slots += int(missed)
                next_ns += int(missed) * period_ns
            if on_progress is not None and after - last_progress >= 1_000_000_000:
                elapsed = (after - start_ns) / 1e9
                on_progress({"elapsed_s": elapsed, "n": seq, "rate_hz": seq / elapsed if elapsed else 0.0,
                             "crc_fail": elbow.crc_fail + shoulder.crc_fail, "skipped_slots": skipped_slots})
                last_progress = after
    except KeyboardInterrupt:
        interrupted = True
    elapsed_s = (time.monotonic_ns() - start_ns) / 1e9
    period_us = period_ns / 1000.0
    interval = benchlib.describe(intervals)
    span_us = math.fsum(intervals)
    achieved = len(intervals) / (span_us / 1e6) if span_us > 0 else None
    late_intervals = sum(1 for v in intervals if v > LATE_FACTOR * period_us)
    crc_fail = elbow.crc_fail + shoulder.crc_fail
    err = elbow.error + shoulder.error
    rate_ok = achieved is not None and abs(achieved - rate_hz) / rate_hz <= 0.01
    interval_ok = interval["p99"] is not None and interval["p99"] < LATE_FACTOR * period_us
    return {
        "target_rate_hz": rate_hz,
        "achieved_rate_hz": achieved,
        "samples": seq,
        "elapsed_s": elapsed_s,
        "interrupted": interrupted,
        "interval_us": interval,
        "late_intervals": late_intervals,
        "late_interval_threshold_us": LATE_FACTOR * period_us,
        "skipped_slots": skipped_slots,
        "sched_late_us": benchlib.describe(late_us),
        "read_us": benchlib.describe(read_us_all),
        "elbow": {"crc_fail": elbow.crc_fail, "error_bit": elbow.error, "warn_bit": elbow.warn},
        "shoulder": {"crc_fail": shoulder.crc_fail, "error_bit": shoulder.error, "warn_bit": shoulder.warn},
        "noise": {"elbow": _noise(elbow.counts, achieved or rate_hz),
                  "shoulder": _noise(shoulder.counts, achieved or rate_hz)},
        "gates": {
            "D1": {
                "pass": bool(seq > 1 and rate_ok and interval_ok and crc_fail == 0 and err == 0),
                "criteria": {"rate_within": 0.01, "interval_p99_below_periods": LATE_FACTOR,
                             "crc_fail": 0, "error_bit": 0},
                "rate_ok": rate_ok,
                "interval_ok": interval_ok,
            },
        },
    }


class _CsvSink:
    def __init__(self, path: Path) -> None:
        self._fh = path.open("w", newline="", encoding="utf-8")
        self._w = csv.writer(self._fh)
        self._w.writerow(CSV_FIELDS)

    def write(self, s: orbis_wire.Sample, read_us: float, late_us: float) -> None:
        e, sh = s.elbow, s.shoulder
        self._w.writerow((
            s.seq, s.t_real_ns, s.t_mono_ns, f"{read_us:.1f}", f"{late_us:.1f}",
            int(e.crc_ok), int(e.error), int(e.warn), e.multiturn, e.pos, f"{e.deg:.5f}",
            int(sh.crc_ok), int(sh.error), int(sh.warn), sh.multiturn, sh.pos, f"{sh.deg:.5f}",
        ))

    def close(self) -> None:
        self._fh.close()


class _UdpSink:
    def __init__(self, target: tuple[str, int]) -> None:
        self.target = target
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        self.sent = 0
        self.errors = 0

    def send(self, sample: orbis_wire.Sample) -> None:
        try:
            self.sock.sendto(orbis_wire.pack(sample), self.target)
            self.sent += 1
        except OSError:
            self.errors += 1

    def close(self) -> None:
        self.sock.close()


def open_reader(sck_hz: int) -> PairReader:
    import test_orbis_spi1 as spi

    return spi.HardwareOrbis(sck_hz=sck_hz, nbytes=5)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rate-hz", type=float, default=1000.0, help="Sample rate (default 1000)")
    parser.add_argument("--duration-s", type=float, default=60.0, help="Run length (default 60; 0 = until Ctrl-C)")
    parser.add_argument("--send", default=None, help="host[:port] to stream UDP to (orbis_rx.py)")
    parser.add_argument("--out", default="data", help="Root for the run directory (default: data)")
    parser.add_argument("--sck-hz", type=int, default=4_000_000, help="SPI clock; the Orbis maximum is 4 MHz")
    parser.add_argument("--rt-priority", type=int, default=None, help="SCHED_FIFO priority (needs sudo)")
    parser.add_argument("--cpu", type=int, default=None, help="Pin to one CPU, for example 3")
    parser.add_argument("--note", default="", help="Free text stored in summary.json, e.g. 'D2 arm still'")
    return parser


def main(argv: list[str] | None = None, *, reader: PairReader | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not (0.0 < args.rate_hz <= RATE_HZ_MAX):
        print(f"--rate-hz must be in (0, {RATE_HZ_MAX:g}]", file=sys.stderr)
        return 2
    if args.duration_s < 0:
        print("--duration-s must be >= 0", file=sys.stderr)
        return 2
    duration = None if args.duration_s == 0 else args.duration_s
    target = benchlib.parse_host_port(args.send, orbis_wire.DEFAULT_PORT) if args.send else None
    if reader is None:
        reader = open_reader(args.sck_hz)
    rt = benchlib.set_realtime(args.rt_priority, args.cpu)
    out = benchlib.run_dir(Path(args.out), "orbis_stream")
    csv_sink = _CsvSink(out / "samples.csv")
    udp = _UdpSink(target) if target else None
    print(f"orbis_stream at {args.rate_hz:g} Hz"
          f"{'' if duration is None else f' for {duration:g} s'}"
          f"{f', UDP to {target[0]}:{target[1]}' if target else ''}  rt={rt}", flush=True)
    print(f"  run dir: {out}", flush=True)

    def on_sample(sample: orbis_wire.Sample, read_us: float, late_us: float) -> None:
        csv_sink.write(sample, read_us, late_us)
        if udp is not None:
            udp.send(sample)

    def on_progress(p: dict[str, Any]) -> None:
        print(f"\r  t={p['elapsed_s']:7.1f}s  n={p['n']}  {p['rate_hz']:7.1f} Hz  "
              f"crc_fail={p['crc_fail']}  skipped={p['skipped_slots']}   ", end="", flush=True)

    started = time.time()
    try:
        summary = run_stream(reader, rate_hz=args.rate_hz, duration_s=duration,
                             on_sample=on_sample, on_progress=on_progress)
    finally:
        reader.close()
        csv_sink.close()
        if udp is not None:
            udp.close()
    print()
    summary.update({
        "started_unix_s": started,
        "note": args.note,
        "sck_hz": args.sck_hz,
        "realtime": rt,
        "udp": None if udp is None else {"target": f"{target[0]}:{target[1]}", "sent": udp.sent, "errors": udp.errors},
        "host": benchlib.host_info(),
        "clock_note": "t_real_ns is CLOCK_REALTIME; compare with the Jetson only after chrony locks (gate C1).",
    })
    benchlib.write_json(out / "summary.json", summary)
    iv = summary["interval_us"]
    print(f"  samples {summary['samples']}  achieved {summary['achieved_rate_hz'] or 0:.1f} Hz  "
          f"interval p99 {iv['p99'] or 0:.0f} us  max {iv['max'] or 0:.0f} us  skipped {summary['skipped_slots']}")
    print(f"  crc_fail elbow {summary['elbow']['crc_fail']} shoulder {summary['shoulder']['crc_fail']}  "
          f"D1 {'pass' if summary['gates']['D1']['pass'] else 'FAIL'}")
    return 0 if summary["gates"]["D1"]["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
