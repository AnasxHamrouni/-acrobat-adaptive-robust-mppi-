#!/usr/bin/env python3
"""UDP round trip and clock offset between the Jetson and the Pi (gates B2, B3, C2).

Jetson:  python3 scripts/link_bench.py server --bind 192.168.77.1
Pi:      python3 scripts/link_bench.py client --server 192.168.77.1 --rate-hz 1000 --duration-s 600

The client stamps send time t1. The server stamps receive t2 and reply t3. The
client stamps receive t4. All four are CLOCK_REALTIME nanoseconds, so the offset
is only as good as the two clocks it compares.

    rtt    = (t4 - t1) - (t3 - t2)
    offset = ((t2 - t1) + (t3 - t4)) / 2     server clock minus client clock

The client writes ``data/YYYY-MM-DD/link_bench_HHMMSS/`` with ``replies.csv`` and
``summary.json``. The server only echoes and prints a running count.
"""

from __future__ import annotations

import argparse
import csv
import select
import socket
import struct
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import benchlib  # noqa: E402

MAGIC = b"ALB1"
PACKET = struct.Struct("!4sIqqq")  # magic, seq, t1, t2, t3
DEFAULT_PORT = 5601
RATE_HZ_MAX = 5000.0

DEFAULT_RTT_P999_US = 2000.0
DEFAULT_RTT_MAX_US = 5000.0
DEFAULT_OFFSET_P99_US = 500.0
DEFAULT_DRIFT_PPM = 5.0


@dataclass(frozen=True)
class Reply:
    seq: int
    t1_ns: int
    t2_ns: int
    t3_ns: int
    t4_ns: int

    @property
    def rtt_ns(self) -> int:
        return (self.t4_ns - self.t1_ns) - (self.t3_ns - self.t2_ns)

    @property
    def offset_ns(self) -> float:
        return ((self.t2_ns - self.t1_ns) + (self.t3_ns - self.t4_ns)) / 2.0


def run_server(
    sock: socket.socket,
    *,
    duration_s: float | None = None,
    should_stop: Callable[[], bool] = lambda: False,
    clock_ns: Callable[[], int] = time.time_ns,
    report_s: float = 5.0,
    quiet: bool = False,
) -> int:
    """Echo every valid request with t2 and t3. Returns the number of replies."""
    sock.settimeout(0.1)
    start = time.monotonic()
    last_report = start
    n = 0
    while not should_stop():
        if duration_s is not None and time.monotonic() - start >= duration_s:
            break
        try:
            data, addr = sock.recvfrom(256)
        except socket.timeout:
            continue
        t2 = clock_ns()
        if len(data) != PACKET.size:
            continue
        magic, seq, t1, _, _ = PACKET.unpack(data)
        if magic != MAGIC:
            continue
        t3 = clock_ns()
        sock.sendto(PACKET.pack(MAGIC, seq, t1, t2, t3), addr)
        n += 1
        now = time.monotonic()
        if not quiet and now - last_report >= report_s:
            print(f"replies: {n}", flush=True)
            last_report = now
    return n


def run_client(
    sock: socket.socket,
    *,
    rate_hz: float,
    duration_s: float,
    linger_s: float = 0.5,
    clock_ns: Callable[[], int] = time.time_ns,
) -> tuple[list[Reply], int, dict[str, int]]:
    """Send at a fixed rate and collect replies. Returns (replies, sent, counters)."""
    period = 1.0 / rate_hz
    replies: list[Reply] = []
    seen: set[int] = set()
    counters = {"duplicates": 0, "reordered": 0, "bad_packets": 0, "send_errors": 0}
    max_seq = -1
    sent = 0
    start = time.monotonic()
    end_send = start + duration_s
    end_all = end_send + linger_s
    next_send = start
    sock.setblocking(False)

    def drain() -> None:
        nonlocal max_seq
        while True:
            try:
                data = sock.recv(256)
            except (BlockingIOError, InterruptedError):
                return
            except ConnectionRefusedError:
                counters["send_errors"] += 1
                return
            t4 = clock_ns()
            if len(data) != PACKET.size:
                counters["bad_packets"] += 1
                continue
            magic, seq, t1, t2, t3 = PACKET.unpack(data)
            if magic != MAGIC:
                counters["bad_packets"] += 1
                continue
            if seq in seen:
                counters["duplicates"] += 1
                continue
            if seq < max_seq:
                counters["reordered"] += 1
            max_seq = max(max_seq, seq)
            seen.add(seq)
            replies.append(Reply(seq, t1, t2, t3, t4))

    while True:
        now = time.monotonic()
        if now >= end_all:
            break
        if now >= next_send and now < end_send:
            try:
                sock.send(PACKET.pack(MAGIC, sent, clock_ns(), 0, 0))
            except OSError:
                counters["send_errors"] += 1
            sent += 1
            next_send += period
            if next_send < now - period:
                next_send = now + period
            continue
        wake = next_send if now < end_send else end_all
        readable, _, _ = select.select([sock], [], [], max(0.0, wake - now))
        if readable:
            drain()
    drain()
    return replies, sent, counters


def summarize(
    replies: list[Reply],
    sent: int,
    counters: dict[str, int],
    *,
    rate_hz: float,
    duration_s: float,
    rtt_p999_us: float = DEFAULT_RTT_P999_US,
    rtt_max_us: float = DEFAULT_RTT_MAX_US,
    offset_p99_us: float = DEFAULT_OFFSET_P99_US,
    drift_ppm_max: float = DEFAULT_DRIFT_PPM,
) -> dict[str, Any]:
    rtt_us = [r.rtt_ns / 1000.0 for r in replies]
    offset_us = [r.offset_ns / 1000.0 for r in replies]
    rtt = benchlib.describe(rtt_us)
    offset = benchlib.describe(offset_us)
    abs_offset = benchlib.describe(abs(v) for v in offset_us)
    drift_ppm = None
    if len(replies) >= 2:
        t0 = replies[0].t4_ns
        fit = benchlib.linear_fit(
            [(r.t4_ns - t0) / 1e9 for r in replies],
            [r.offset_ns / 1e9 for r in replies],
        )
        if fit is not None:
            drift_ppm = fit[0] * 1e6
    lost = sent - len(replies)
    b2_pass = (
        sent > 0
        and lost == 0
        and rtt["p999"] is not None
        and rtt["p999"] < rtt_p999_us
        and rtt["max"] < rtt_max_us
    )
    c2_pass = (
        abs_offset["p99"] is not None
        and abs_offset["p99"] < offset_p99_us
        and drift_ppm is not None
        and abs(drift_ppm) < drift_ppm_max
    )
    return {
        "rate_hz": rate_hz,
        "duration_s": duration_s,
        "sent": sent,
        "received": len(replies),
        "lost": lost,
        "loss_rate": (lost / sent) if sent else None,
        **counters,
        "rtt_us": rtt,
        "offset_us": offset,
        "offset_abs_us": abs_offset,
        "offset_label": "server (Jetson) clock minus client (Pi) clock, CLOCK_REALTIME",
        "drift_ppm": drift_ppm,
        "gates": {
            "B2": {
                "pass": bool(b2_pass),
                "criteria": {"lost": 0, "rtt_p999_us_below": rtt_p999_us, "rtt_max_us_below": rtt_max_us},
            },
            "C2": {
                "pass": bool(c2_pass),
                "criteria": {"offset_abs_p99_us_below": offset_p99_us, "drift_ppm_abs_below": drift_ppm_max},
                "note": "Only meaningful after chrony (gate C1) has locked; run at least 30 min for C2.",
            },
        },
    }


def write_replies_csv(path: Path, replies: list[Reply]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["seq", "t1_ns", "t2_ns", "t3_ns", "t4_ns", "rtt_us", "offset_us"])
        for r in replies:
            writer.writerow([r.seq, r.t1_ns, r.t2_ns, r.t3_ns, r.t4_ns,
                             f"{r.rtt_ns / 1000.0:.3f}", f"{r.offset_ns / 1000.0:.3f}"])


def _cmd_server(args: argparse.Namespace) -> int:
    host, port = benchlib.parse_host_port(args.bind, DEFAULT_PORT)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    rt = benchlib.set_realtime(args.rt_priority, args.cpu)
    print(f"link_bench server on {host}:{port}  (Ctrl-C to stop)  rt={rt}", flush=True)
    try:
        n = run_server(sock, duration_s=args.duration_s)
    except KeyboardInterrupt:
        n = -1
    finally:
        sock.close()
    if n >= 0:
        print(f"replies: {n}")
    return 0


def _cmd_client(args: argparse.Namespace) -> int:
    if not (0.0 < args.rate_hz <= RATE_HZ_MAX):
        print(f"--rate-hz must be in (0, {RATE_HZ_MAX:g}]", file=sys.stderr)
        return 2
    if args.duration_s <= 0.0:
        print("--duration-s must be positive", file=sys.stderr)
        return 2
    host, port = benchlib.parse_host_port(args.server, DEFAULT_PORT)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.connect((host, port))
    rt = benchlib.set_realtime(args.rt_priority, args.cpu)
    out = benchlib.run_dir(Path(args.out), "link_bench")
    print(f"link_bench client -> {host}:{port} at {args.rate_hz:g} Hz for {args.duration_s:g} s", flush=True)
    print(f"  run dir: {out}", flush=True)
    started = time.time()
    replies, sent, counters = run_client(sock, rate_hz=args.rate_hz, duration_s=args.duration_s)
    sock.close()
    summary = summarize(
        replies, sent, counters,
        rate_hz=args.rate_hz, duration_s=args.duration_s,
        rtt_p999_us=args.rtt_p999_us, rtt_max_us=args.rtt_max_us,
        offset_p99_us=args.offset_p99_us, drift_ppm_max=args.drift_ppm,
    )
    summary.update({"server": f"{host}:{port}", "started_unix_s": started,
                    "realtime": rt, "host": benchlib.host_info()})
    write_replies_csv(out / "replies.csv", replies)
    benchlib.write_json(out / "summary.json", summary)
    rtt = summary["rtt_us"]
    off = summary["offset_us"]
    print(f"  sent {sent}  received {len(replies)}  lost {summary['lost']}")
    if rtt["n"]:
        print(f"  rtt us  p50 {rtt['p50']:.0f}  p99 {rtt['p99']:.0f}  p99.9 {rtt['p999']:.0f}  max {rtt['max']:.0f}")
        print(f"  offset us  p50 {off['p50']:.0f}  |p99| {summary['offset_abs_us']['p99']:.0f}  "
              f"drift {summary['drift_ppm'] if summary['drift_ppm'] is not None else float('nan'):.2f} ppm")
    print(f"  B2 {'pass' if summary['gates']['B2']['pass'] else 'FAIL'}  "
          f"C2 {'pass' if summary['gates']['C2']['pass'] else 'FAIL'}")
    return 0 if summary["gates"]["B2"]["pass"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    rt_help = "SCHED_FIFO priority (needs sudo); omit to keep the default scheduler"

    server = sub.add_parser("server", help="Echo requests (run on the Jetson)")
    server.add_argument("--bind", default=f"0.0.0.0:{DEFAULT_PORT}", help="host[:port]")
    server.add_argument("--duration-s", type=float, default=None, help="Stop after this long (default: run until Ctrl-C)")
    server.add_argument("--rt-priority", type=int, default=None, help=rt_help)
    server.add_argument("--cpu", type=int, default=None, help="Pin to one CPU")
    server.set_defaults(func=_cmd_server)

    client = sub.add_parser("client", help="Send at a fixed rate and measure (run on the Pi)")
    client.add_argument("--server", required=True, help="host[:port] of the server")
    client.add_argument("--rate-hz", type=float, default=1000.0)
    client.add_argument("--duration-s", type=float, default=600.0)
    client.add_argument("--out", default="data", help="Root for the run directory (default: data)")
    client.add_argument("--rt-priority", type=int, default=None, help=rt_help)
    client.add_argument("--cpu", type=int, default=None, help="Pin to one CPU")
    client.add_argument("--rtt-p999-us", type=float, default=DEFAULT_RTT_P999_US)
    client.add_argument("--rtt-max-us", type=float, default=DEFAULT_RTT_MAX_US)
    client.add_argument("--offset-p99-us", type=float, default=DEFAULT_OFFSET_P99_US)
    client.add_argument("--drift-ppm", type=float, default=DEFAULT_DRIFT_PPM)
    client.set_defaults(func=_cmd_client)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
