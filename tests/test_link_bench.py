"""UDP link benchmark: timestamp math, summary gates, and a loopback run."""

from __future__ import annotations

import importlib.util
import json
import socket
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


lb = _load("link_bench")


def test_rtt_and_offset_from_four_timestamps() -> None:
    # Server clock runs 300 ns ahead; 100 ns each way; 50 ns turnaround.
    t1 = 1_000
    t2 = t1 + 100 + 300
    t3 = t2 + 50
    t4 = (t3 - 300) + 100
    reply = lb.Reply(seq=0, t1_ns=t1, t2_ns=t2, t3_ns=t3, t4_ns=t4)
    assert reply.rtt_ns == 200
    assert reply.offset_ns == pytest.approx(300.0)


def _replies(n: int, *, offset_ns: float = 0.0, drift_ppm: float = 0.0, rtt_ns: int = 200_000) -> list:
    out = []
    for i in range(n):
        t1 = 1_000_000_000 + i * 1_000_000
        off = offset_ns + drift_ppm * 1e-6 * (i * 1_000_000)
        t2 = int(t1 + rtt_ns / 2 + off)
        t3 = t2 + 10_000
        t4 = int(t3 - off + rtt_ns / 2)
        out.append(lb.Reply(i, t1, t2, t3, t4))
    return out


def test_summary_passes_clean_link() -> None:
    replies = _replies(1000, offset_ns=50_000)
    s = lb.summarize(replies, 1000, {"duplicates": 0, "reordered": 0, "bad_packets": 0, "send_errors": 0},
                     rate_hz=1000.0, duration_s=1.0)
    assert s["lost"] == 0
    assert s["rtt_us"]["p50"] == pytest.approx(200.0, abs=1.0)
    assert s["offset_us"]["p50"] == pytest.approx(50.0, abs=1.0)
    assert s["drift_ppm"] == pytest.approx(0.0, abs=0.5)
    assert s["gates"]["B2"]["pass"] is True
    assert s["gates"]["C2"]["pass"] is True


def test_summary_flags_loss_slow_rtt_and_drift() -> None:
    replies = _replies(990, rtt_ns=3_000_000, drift_ppm=20.0)
    s = lb.summarize(replies, 1000, {"duplicates": 0, "reordered": 0, "bad_packets": 0, "send_errors": 0},
                     rate_hz=1000.0, duration_s=1.0)
    assert s["lost"] == 10
    assert s["loss_rate"] == pytest.approx(0.01)
    assert s["drift_ppm"] == pytest.approx(20.0, rel=0.05)
    assert s["gates"]["B2"]["pass"] is False
    assert s["gates"]["C2"]["pass"] is False


def test_summary_with_no_replies() -> None:
    s = lb.summarize([], 5, {"duplicates": 0, "reordered": 0, "bad_packets": 0, "send_errors": 5},
                     rate_hz=100.0, duration_s=0.05)
    assert s["lost"] == 5
    assert s["rtt_us"]["n"] == 0
    assert s["drift_ppm"] is None
    assert s["gates"]["B2"]["pass"] is False
    assert s["gates"]["C2"]["pass"] is False


def _start_server():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    stop = threading.Event()
    thread = threading.Thread(
        target=lb.run_server, args=(sock,), kwargs={"should_stop": stop.is_set, "quiet": True}, daemon=True
    )
    thread.start()
    return sock, stop, thread


def test_loopback_round_trip() -> None:
    server, stop, thread = _start_server()
    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        client.connect(server.getsockname())
        replies, sent, counters = lb.run_client(client, rate_hz=200.0, duration_s=0.3, linger_s=0.2)
        client.close()
    finally:
        stop.set()
        thread.join(timeout=2.0)
        server.close()
    assert sent >= 50
    assert len(replies) == sent
    assert counters["duplicates"] == 0
    assert [r.seq for r in replies] == sorted(r.seq for r in replies)
    s = lb.summarize(replies, sent, counters, rate_hz=200.0, duration_s=0.3)
    assert s["lost"] == 0
    assert s["offset_abs_us"]["p99"] < 5000.0


def test_client_cli_writes_run_dir(tmp_path: Path) -> None:
    server, stop, thread = _start_server()
    host, port = server.getsockname()
    try:
        code = lb.main(["client", "--server", f"{host}:{port}", "--rate-hz", "200",
                        "--duration-s", "0.2", "--out", str(tmp_path), "--rtt-max-us", "1e9",
                        "--rtt-p999-us", "1e9"])
    finally:
        stop.set()
        thread.join(timeout=2.0)
        server.close()
    summary_path = next(tmp_path.rglob("summary.json"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary_path.parent.name.startswith("link_bench_")
    assert (summary_path.parent / "replies.csv").is_file()
    assert summary["lost"] == 0
    assert code == 0


def test_client_rejects_bad_rate(capsys: pytest.CaptureFixture[str]) -> None:
    assert lb.main(["client", "--server", "127.0.0.1", "--rate-hz", "0"]) == 2
    assert "--rate-hz" in capsys.readouterr().err
