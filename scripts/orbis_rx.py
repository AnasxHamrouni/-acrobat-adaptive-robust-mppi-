#!/usr/bin/env python3
"""Receive the Pi encoder stream on the Jetson (gates D4, D5).

    python3 scripts/orbis_rx.py --bind 0.0.0.0:5600 --expect-hz 1000

For every packet from ``orbis_stream.py --send`` it records the Jetson receive
time and the sample age (Jetson CLOCK_REALTIME minus the Pi's sample stamp).
The age is a latency only after chrony has locked (gate C1); before that it
also contains the clock offset.

Sequence gaps count as lost packets. A packet older than the newest one seen
counts as reordered. If no packet arrives for ``--stale-ms`` the receiver
raises a stale flag and records how long after the last packet it noticed.
That is the check for gate D5: pull the cable, or stop the streamer.

Writes ``data/YYYY-MM-DD/orbis_rx_HHMMSS/`` with ``rx.csv`` and ``summary.json``.
Runs until Ctrl-C unless ``--duration-s`` is set.
"""

from __future__ import annotations

import argparse
import csv
import socket
import sys
import time
from array import array
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import benchlib  # noqa: E402
import orbis_wire  # noqa: E402

DEFAULT_STALE_MS = 3.0
D5_DETECT_MS = 5.0
D4_AGE_P99_US = 2000.0
MAX_EVENTS = 1000
RESTART_GAP = 1000

CSV_FIELDS = (
    "seq", "t_sample_real_ns", "t_rx_real_ns", "t_rx_mono_ns", "age_us",
    "elbow_valid", "elbow_deg", "shoulder_valid", "shoulder_deg",
)


class StaleWatch:
    """Raises a flag when the stream goes quiet; records each quiet spell."""

    def __init__(self, stale_ms: float) -> None:
        self.stale_ns = int(stale_ms * 1e6)
        self.last_rx_ns: int | None = None
        self.active: dict[str, Any] | None = None
        self.events: list[dict[str, Any]] = []
        self.count = 0

    @property
    def stale(self) -> bool:
        return self.active is not None

    def on_packet(self, now_ns: int) -> None:
        if self.active is not None:
            self.active["gap_ms"] = (now_ns - self.active["_last_ns"]) / 1e6
            self.active["recovered"] = True
            self.active.pop("_last_ns", None)
            self.active = None
        self.last_rx_ns = now_ns

    def poll(self, now_ns: int) -> bool:
        """Returns True the moment a new stale spell starts."""
        if self.last_rx_ns is None or self.active is not None:
            return False
        quiet = now_ns - self.last_rx_ns
        if quiet < self.stale_ns:
            return False
        self.count += 1
        event = {"detect_ms": quiet / 1e6, "gap_ms": None, "recovered": False, "_last_ns": self.last_rx_ns}
        self.active = event
        if len(self.events) < MAX_EVENTS:
            self.events.append(event)
        return True

    def report(self, now_ns: int) -> dict[str, Any]:
        events = []
        for e in self.events:
            item = {k: v for k, v in e.items() if not k.startswith("_")}
            if not e["recovered"] and "_last_ns" in e:
                item["gap_ms"] = (now_ns - e["_last_ns"]) / 1e6
            events.append(item)
        detect = [e["detect_ms"] for e in events]
        return {
            "threshold_ms": self.stale_ns / 1e6,
            "events": len(events),
            "events_total": self.count,
            "detect_ms": benchlib.describe(detect),
            "max_gap_ms": max((e["gap_ms"] or 0.0 for e in events), default=None),
            "list": events,
        }


class SeqTracker:
    def __init__(self) -> None:
        self.max_seq: int | None = None
        self.received = 0
        self.lost = 0
        self.gaps = 0
        self.reordered = 0
        self.restarts = 0
        self._recent: set[int] = set()

    def add(self, seq: int) -> str:
        """Classify one sequence number: ok, gap, reordered, duplicate, or restart."""
        self.received += 1
        if self.max_seq is None:
            self.max_seq = seq
            self._recent = {seq}
            return "ok"
        if seq < self.max_seq - RESTART_GAP:
            self.restarts += 1
            self.max_seq = seq
            self._recent = {seq}
            return "restart"
        if seq in self._recent:
            self.received -= 1
            return "duplicate"
        kind = "ok"
        if seq > self.max_seq + 1:
            self.lost += seq - self.max_seq - 1
            self.gaps += 1
            kind = "gap"
        elif seq < self.max_seq:
            self.reordered += 1
            self.lost = max(0, self.lost - 1)
            kind = "reordered"
        self.max_seq = max(self.max_seq, seq)
        self._recent.add(seq)
        if len(self._recent) > 4 * RESTART_GAP:
            floor = self.max_seq - RESTART_GAP
            self._recent = {s for s in self._recent if s >= floor}
        return kind


def run_receiver(
    sock: socket.socket,
    *,
    duration_s: float | None,
    stale_ms: float = DEFAULT_STALE_MS,
    expect_hz: float | None = None,
    on_packet: Callable[[orbis_wire.Sample, int, int, float], None] | None = None,
    on_stale: Callable[[dict[str, Any]], None] | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    should_stop: Callable[[], bool] = lambda: False,
    age_p99_us: float = D4_AGE_P99_US,
    detect_ms_max: float = D5_DETECT_MS,
) -> dict[str, Any]:
    sock.settimeout(max(0.0005, stale_ms / 4000.0))
    watch = StaleWatch(stale_ms)
    seqs = SeqTracker()
    ages = array("d")
    arrivals = array("d")
    bad = 0
    start = time.monotonic_ns()
    end = None if duration_s is None else start + int(duration_s * 1e9)
    last_rx: int | None = None
    last_progress = start
    interrupted = False
    try:
        while not should_stop():
            now = time.monotonic_ns()
            if end is not None and now >= end:
                break
            try:
                data = sock.recv(256)
            except socket.timeout:
                now = time.monotonic_ns()
                if watch.poll(now) and on_stale is not None:
                    on_stale(watch.events[-1] if watch.events else {})
                continue
            rx_mono = time.monotonic_ns()
            rx_real = time.time_ns()
            sample = orbis_wire.unpack(data)
            if sample is None:
                bad += 1
                continue
            watch.poll(rx_mono)
            watch.on_packet(rx_mono)
            kind = seqs.add(sample.seq)
            if kind == "duplicate":
                continue
            age_us = (rx_real - sample.t_real_ns) / 1000.0
            ages.append(age_us)
            if last_rx is not None:
                arrivals.append((rx_mono - last_rx) / 1000.0)
            last_rx = rx_mono
            if on_packet is not None:
                on_packet(sample, rx_real, rx_mono, age_us)
            if on_progress is not None and rx_mono - last_progress >= 1_000_000_000:
                on_progress({"received": seqs.received, "lost": seqs.lost, "stale_events": watch.count,
                             "age_p50_us": benchlib.describe(ages[-1000:])["p50"]})
                last_progress = rx_mono
    except KeyboardInterrupt:
        interrupted = True
    now = time.monotonic_ns()
    elapsed = (now - start) / 1e9
    age = benchlib.describe(ages)
    stale = watch.report(now)
    d4_pass = (
        seqs.received > 0 and seqs.lost == 0 and seqs.reordered == 0
        and age["p99"] is not None and age["p99"] < age_p99_us
    )
    d5_exercised = stale["events"] > 0
    d5_pass = d5_exercised and all(e["detect_ms"] < detect_ms_max for e in stale["list"])
    rate = None
    if len(arrivals) > 0:
        span = sum(arrivals)
        rate = len(arrivals) / (span / 1e6) if span > 0 else None
    return {
        "elapsed_s": elapsed,
        "interrupted": interrupted,
        "received": seqs.received,
        "lost": seqs.lost,
        "gap_events": seqs.gaps,
        "reordered": seqs.reordered,
        "restarts": seqs.restarts,
        "bad_packets": bad,
        "expect_hz": expect_hz,
        "arrival_rate_hz": rate,
        "arrival_interval_us": benchlib.describe(arrivals),
        "age_us": age,
        "age_note": "Jetson CLOCK_REALTIME at receive minus the Pi sample stamp. A latency only after chrony locks (gate C1).",
        "stale": stale,
        "gates": {
            "D4": {"pass": bool(d4_pass),
                   "criteria": {"lost": 0, "reordered": 0, "age_p99_us_below": age_p99_us}},
            "D5": {"pass": bool(d5_pass), "exercised": d5_exercised,
                   "criteria": {"detect_ms_below": detect_ms_max},
                   "note": "Pull the cable or stop the streamer during the run to exercise D5."},
        },
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bind", default=f"0.0.0.0:{orbis_wire.DEFAULT_PORT}", help="host[:port]")
    parser.add_argument("--expect-hz", type=float, default=None, help="Stream rate, stored for the report")
    parser.add_argument("--stale-ms", type=float, default=DEFAULT_STALE_MS,
                        help=f"Quiet time that raises the stale flag (default {DEFAULT_STALE_MS:g})")
    parser.add_argument("--duration-s", type=float, default=0.0, help="Run length (default 0 = until Ctrl-C)")
    parser.add_argument("--out", default="data", help="Root for the run directory (default: data)")
    parser.add_argument("--rt-priority", type=int, default=None, help="SCHED_FIFO priority (needs sudo)")
    parser.add_argument("--cpu", type=int, default=None, help="Pin to one CPU")
    parser.add_argument("--note", default="", help="Free text stored in summary.json")
    return parser


def main(argv: list[str] | None = None, *, sock: socket.socket | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.stale_ms <= 0:
        print("--stale-ms must be positive", file=sys.stderr)
        return 2
    if sock is None:
        host, port = benchlib.parse_host_port(args.bind, orbis_wire.DEFAULT_PORT)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
        sock.bind((host, port))
    bound = sock.getsockname()
    rt = benchlib.set_realtime(args.rt_priority, args.cpu)
    out = benchlib.run_dir(Path(args.out), "orbis_rx")
    duration = None if args.duration_s <= 0 else args.duration_s
    print(f"orbis_rx on {bound[0]}:{bound[1]}  stale after {args.stale_ms:g} ms  rt={rt}", flush=True)
    print(f"  run dir: {out}", flush=True)

    fh = (out / "rx.csv").open("w", newline="", encoding="utf-8")
    writer = csv.writer(fh)
    writer.writerow(CSV_FIELDS)

    def on_packet(s: orbis_wire.Sample, rx_real: int, rx_mono: int, age_us: float) -> None:
        writer.writerow((s.seq, s.t_real_ns, rx_real, rx_mono, f"{age_us:.1f}",
                         int(s.elbow.valid), f"{s.elbow.deg:.5f}",
                         int(s.shoulder.valid), f"{s.shoulder.deg:.5f}"))

    def on_stale(event: dict[str, Any]) -> None:
        print(f"\n  STALE: no packet for {event.get('detect_ms', 0.0):.2f} ms", flush=True)

    def on_progress(p: dict[str, Any]) -> None:
        print(f"\r  received {p['received']}  lost {p['lost']}  stale {p['stale_events']}  "
              f"age p50 {p['age_p50_us'] or 0:.0f} us   ", end="", flush=True)

    started = time.time()
    try:
        summary = run_receiver(sock, duration_s=duration, stale_ms=args.stale_ms, expect_hz=args.expect_hz,
                               on_packet=on_packet, on_stale=on_stale, on_progress=on_progress)
    finally:
        fh.close()
        sock.close()
    print()
    summary.update({"started_unix_s": started, "bind": f"{bound[0]}:{bound[1]}", "note": args.note,
                    "realtime": rt, "host": benchlib.host_info()})
    benchlib.write_json(out / "summary.json", summary)
    age = summary["age_us"]
    print(f"  received {summary['received']}  lost {summary['lost']}  reordered {summary['reordered']}  "
          f"stale events {summary['stale']['events']}")
    if age["n"]:
        print(f"  age us  p50 {age['p50']:.0f}  p99 {age['p99']:.0f}  max {age['max']:.0f}")
    print(f"  D4 {'pass' if summary['gates']['D4']['pass'] else 'FAIL'}  "
          f"D5 {'pass' if summary['gates']['D5']['pass'] else ('FAIL' if summary['gates']['D5']['exercised'] else 'not exercised')}")
    return 0 if summary["gates"]["D4"]["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
