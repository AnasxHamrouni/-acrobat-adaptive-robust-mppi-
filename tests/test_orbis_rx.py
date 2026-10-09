"""Jetson-side receiver for the Orbis stream: sequence accounting, stale flag, loopback run."""

from __future__ import annotations

import csv
import importlib.util
import json
import socket
import sys
import threading
import time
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


wire = _load("orbis_wire")
rx = _load("orbis_rx")


def _packet(seq: int) -> bytes:
    joint = wire.Joint(multiturn=0, pos=seq % 16384, flags=wire.FLAG_CRC_OK)
    return wire.pack(wire.Sample(seq=seq, t_real_ns=time.time_ns(), t_mono_ns=time.monotonic_ns(),
                                 read_ns=150_000, elbow=joint, shoulder=joint))


def test_seq_tracker_gap_reorder_duplicate() -> None:
    t = rx.SeqTracker()
    kinds = [t.add(s) for s in (0, 1, 2, 5, 3, 4, 6, 6)]
    assert kinds == ["ok", "ok", "ok", "gap", "reordered", "reordered", "ok", "duplicate"]
    assert t.received == 7
    assert t.lost == 0
    assert t.gaps == 1
    assert t.reordered == 2


def test_seq_tracker_counts_loss_and_restart() -> None:
    t = rx.SeqTracker()
    for s in range(0, 2000):
        if s not in (10, 11, 12):
            t.add(s)
    assert t.lost == 3
    assert t.add(0) == "restart"
    assert t.restarts == 1


def test_stale_watch_flags_once_per_spell() -> None:
    w = rx.StaleWatch(3.0)
    assert w.poll(0) is False
    w.on_packet(1_000_000)
    assert w.poll(3_000_000) is False
    assert w.poll(4_100_000) is True
    assert w.stale
    assert w.poll(5_000_000) is False
    w.on_packet(9_100_000)
    assert not w.stale
    rep = w.report(10_000_000)
    assert rep["events"] == 1
    assert rep["list"][0]["detect_ms"] == pytest.approx(3.1)
    assert rep["list"][0]["gap_ms"] == pytest.approx(8.1)
    assert rep["list"][0]["recovered"] is True


def test_loopback_loss_and_stale_detection() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    addr = sock.getsockname()
    result: dict = {}

    def receive() -> None:
        result.update(rx.run_receiver(sock, duration_s=1.2, stale_ms=3.0))

    thread = threading.Thread(target=receive, daemon=True)
    thread.start()
    tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    time.sleep(0.05)
    for seq in range(200):
        tx.sendto(_packet(seq), addr)
        time.sleep(0.001)
    time.sleep(0.05)
    for seq in range(200, 300):
        if seq in (250, 251, 252):
            continue
        tx.sendto(_packet(seq), addr)
        time.sleep(0.001)
    tx.sendto(b"not a packet", addr)
    tx.close()
    thread.join(timeout=5.0)
    sock.close()
    assert result["received"] == 297
    assert result["lost"] == 3
    assert result["bad_packets"] == 1
    assert result["age_us"]["n"] == 297
    assert result["age_us"]["p50"] < 50_000
    stale = result["stale"]
    assert stale["events"] >= 2  # the 50 ms pause and the end of the stream
    assert stale["list"][0]["detect_ms"] < 20.0
    assert stale["list"][0]["gap_ms"] > 40.0
    assert result["gates"]["D5"]["exercised"] is True
    assert result["gates"]["D4"]["pass"] is False  # three packets were lost


def test_cli_writes_csv_and_summary(tmp_path: Path) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    addr = sock.getsockname()
    codes: list[int] = []
    thread = threading.Thread(
        target=lambda: codes.append(rx.main(["--duration-s", "0.6", "--out", str(tmp_path), "--expect-hz", "500"],
                                            sock=sock)),
        daemon=True,
    )
    thread.start()
    tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    time.sleep(0.1)
    for seq in range(100):
        tx.sendto(_packet(seq), addr)
        time.sleep(0.002)
    tx.close()
    thread.join(timeout=5.0)
    run = next(tmp_path.rglob("summary.json")).parent
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    with (run / "rx.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert run.name.startswith("orbis_rx_")
    assert tuple(rows[0].keys()) == rx.CSV_FIELDS
    assert len(rows) == 100 == summary["received"]
    assert summary["lost"] == 0
    assert summary["expect_hz"] == 500.0
    assert codes and codes[0] in (0, 1)
