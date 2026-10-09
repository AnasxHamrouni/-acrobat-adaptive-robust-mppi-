"""Orbis stream logger and its UDP packet (fake SPI reader; no GPIO)."""

from __future__ import annotations

import csv
import importlib.util
import json
import socket
import sys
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
stream = _load("orbis_stream")


def _frame(pos: int, *, mt: int = 0, ok: bool = True, err: bool = False, warn: bool = False) -> dict:
    return {"ok": ok, "pos": pos, "deg": pos * 360.0 / 16384.0, "err": err, "warn": warn, "multiturn": mt}


class FakeReader:
    def __init__(self, frames=None) -> None:
        self.n = 0
        self.closed = False
        self.frames = frames

    def read_pair(self):
        self.n += 1
        if self.frames is not None:
            return self.frames(self.n)
        return _frame(1000 + (self.n % 2)), _frame(2000, mt=0xFFFF)

    def close(self) -> None:
        self.closed = True


def test_continuous_counts_handles_negative_multiturn() -> None:
    assert wire.continuous_counts(0, 100) == 100
    assert wire.continuous_counts(1, 0) == 16384
    assert wire.continuous_counts(0xFFFF, 16383) == -1
    assert wire.counts_to_deg(16384) == pytest.approx(360.0)


def test_packet_round_trip() -> None:
    sample = wire.Sample(
        seq=7, t_real_ns=1_760_000_000_123_456_789, t_mono_ns=55_000_000_000, read_ns=180_000,
        elbow=wire.joint_from_frame(_frame(12345, mt=3, warn=True)),
        shoulder=wire.joint_from_frame(_frame(42, mt=0xFFFE, ok=False)),
    )
    data = wire.pack(sample)
    assert len(data) == wire.PACKET.size
    back = wire.unpack(data)
    assert back == sample
    assert back.elbow.warn and back.elbow.valid
    assert not back.shoulder.crc_ok and not back.shoulder.valid
    assert back.shoulder.counts == -2 * 16384 + 42
    assert wire.unpack(b"junk") is None
    assert wire.unpack(b"XXXX" + data[4:]) is None


def test_run_stream_fixed_rate_and_noise() -> None:
    reader = FakeReader()
    got = []
    summary = stream.run_stream(reader, rate_hz=200.0, duration_s=0.5,
                                on_sample=lambda s, r, l: got.append(s))
    assert summary["samples"] == len(got) >= 90
    assert [s.seq for s in got] == list(range(len(got)))
    assert summary["achieved_rate_hz"] == pytest.approx(200.0, rel=0.05)
    assert summary["elbow"]["crc_fail"] == 0
    elbow_noise = summary["noise"]["elbow"]
    assert elbow_noise["p2p_counts"] == 1.0
    assert elbow_noise["std_counts"] == pytest.approx(0.5, abs=0.05)
    assert summary["noise"]["shoulder"]["std_counts"] == 0.0
    assert got[0].shoulder.counts == -16384 + 2000


def test_run_stream_counts_crc_and_error_bits() -> None:
    def frames(n: int):
        return _frame(10, ok=(n % 10 != 0)), _frame(20, err=(n % 5 == 0))

    summary = stream.run_stream(FakeReader(frames), rate_hz=200.0, duration_s=0.25,
                                on_sample=lambda *a: None)
    n = summary["samples"]
    assert summary["elbow"]["crc_fail"] == n // 10
    assert summary["shoulder"]["error_bit"] == n // 5
    assert summary["gates"]["D1"]["pass"] is False


def test_cli_writes_csv_summary_and_udp(tmp_path: Path) -> None:
    rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx.bind(("127.0.0.1", 0))
    rx.settimeout(0.5)
    host, port = rx.getsockname()
    reader = FakeReader()
    code = stream.main(["--rate-hz", "200", "--duration-s", "0.3", "--out", str(tmp_path),
                        "--send", f"{host}:{port}", "--note", "unit test"], reader=reader)
    assert reader.closed
    run = next(tmp_path.rglob("summary.json")).parent
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    with (run / "samples.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert tuple(rows[0].keys()) == stream.CSV_FIELDS
    assert len(rows) == summary["samples"]
    assert summary["udp"]["sent"] == summary["samples"]
    assert summary["note"] == "unit test"
    packets = []
    try:
        while True:
            packets.append(wire.unpack(rx.recv(256)))
    except socket.timeout:
        pass
    rx.close()
    assert len(packets) == summary["samples"]
    assert packets[0].seq == 0
    assert code in (0, 1)


def test_cli_rejects_bad_rate(capsys: pytest.CaptureFixture[str]) -> None:
    assert stream.main(["--rate-hz", "100000"], reader=FakeReader()) == 2
    assert "--rate-hz" in capsys.readouterr().err
