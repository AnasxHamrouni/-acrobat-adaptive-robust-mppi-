"""Read-only CAN round-trip ladder (fake motor and clock; no live CAN)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from acrobat.campaign.can_rtt import (
    ALLOWED_TX,
    RAW_FIELDS,
    run_can_rtt,
    validate_plan,
)
from acrobat.campaign.schema import CAMPAIGN_TEST_TYPES, TEST_CAN_RTT
from acrobat.cli.can_rtt import main as rtt_main
from acrobat.config import load_config
from acrobat.exceptions import SafetyError
from acrobat.motor import MultiTurnAttempt
from acrobat.protocol import CMD_READ_MULTI_TURN, CMD_READ_STATE1, CMD_STOP, parse_multi_turn
from fixtures.ms12025_v3_0x92 import MS12025_V3_0X92_BEFORE_CW

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "configs" / "example.yaml"


class _Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def monotonic(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.t += max(float(dt), 0.0)

    def realtime_ns(self) -> int:
        return 1_760_000_000_000_000_000 + int(round(self.t * 1e9))


def _attempt(ok: bool, latency_s: float = 0.0003) -> MultiTurnAttempt:
    return MultiTurnAttempt(
        reading=parse_multi_turn(MS12025_V3_0X92_BEFORE_CW) if ok else None,
        timed_out=not ok,
        error_frame=False,
        latency_s=latency_s if ok else None,
        timeout_s=0.02,
        t_request_monotonic_s=0.0,
        candidates=(),
    )


def _install(monkeypatch: pytest.MonkeyPatch, *, ok_fn=lambda n: True, counters=None) -> list:
    motors: list = []

    class FakeMotor:
        def __init__(self, config, *, armed: bool = False, dry_run: bool = False, **_kw) -> None:
            self.config = config
            self.armed = armed
            self._stop_on_exit = True
            self.tx: list[int] = []
            self.trace: list = []
            self.n = 0
            self.diag_calls = 0
            motors.append(self)

        def connect(self) -> None:
            return None

        def disconnect(self) -> None:
            return None

        def observe_multi_turn(self) -> MultiTurnAttempt:
            self.tx.append(CMD_READ_MULTI_TURN)
            self.n += 1
            self.trace.append({"event": "tx"})
            return _attempt(ok_fn(self.n))

        def read_state1(self):
            self.tx.append(CMD_READ_STATE1)
            return SimpleNamespace(voltage_v=24.3, error_byte=0)

        def stop(self) -> None:
            self.tx.append(CMD_STOP)

        def interface_diagnostics(self) -> dict:
            self.diag_calls += 1
            if counters is None:
                return {"channel": "can0", "rx_errors": "0", "tx_errors": "0"}
            return counters(self.diag_calls)

    monkeypatch.setattr("acrobat.campaign.can_rtt.MotorCAN", FakeMotor)
    return motors


def _run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **kw):
    monkeypatch.chdir(tmp_path)
    clock = _Clock()
    code = run_can_rtt(
        load_config(EXAMPLE),
        rates_hz=kw.pop("rates_hz", (50.0, 1000.0)),
        step_s=kw.pop("step_s", 2.0),
        reply_timeout_s=kw.pop("reply_timeout_s", 0.02),
        dry_run=False,
        sleep_fn=clock.sleep,
        monotonic_fn=clock.monotonic,
        realtime_ns_fn=clock.realtime_ns,
    )
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    with (run_dir / "raw.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return code, summary, rows


def test_diagnostic_not_campaign() -> None:
    assert TEST_CAN_RTT == "can_rtt"
    assert TEST_CAN_RTT not in CAMPAIGN_TEST_TYPES
    assert ALLOWED_TX == ("0x92", "0x9A")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rates_hz": [2000.0], "step_s": 10, "reply_timeout_s": 0.02},
        {"rates_hz": [0.5], "step_s": 10, "reply_timeout_s": 0.02},
        {"rates_hz": [], "step_s": 10, "reply_timeout_s": 0.02},
        {"rates_hz": [100.0], "step_s": 1.0, "reply_timeout_s": 0.02},
        {"rates_hz": [100.0] * 7, "step_s": 300.0, "reply_timeout_s": 0.02},
        {"rates_hz": [100.0], "step_s": 10, "reply_timeout_s": 0.5},
    ],
)
def test_validate_plan_rejects(kwargs) -> None:
    with pytest.raises(SafetyError):
        validate_plan(**kwargs)


def test_dry_run_never_constructs_motor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("MotorCAN must not be constructed in dry-run")

    monkeypatch.setattr("acrobat.campaign.can_rtt.MotorCAN", boom)
    assert rtt_main(["--config", str(EXAMPLE), "--rates-hz", "50,100", "--step-s", "2"]) == 0
    run_dir = next((tmp_path / "data").rglob("summary.json")).parent
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["dry_run"] is True and summary["ok"] is True
    assert summary["rates_hz"] == [50.0, 100.0]
    with (run_dir / "raw.csv").open(encoding="utf-8") as fh:
        assert next(csv.reader(fh)) == list(RAW_FIELDS)
    assert run_dir.name.startswith("can_rtt_")


def test_cli_rejects_without_opening_bus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def boom(*_a, **_k):
        raise AssertionError("must not construct MotorCAN")

    monkeypatch.setattr("acrobat.campaign.can_rtt.MotorCAN", boom)
    assert rtt_main(["--rates-hz", "50"]) == 2
    assert rtt_main(["--config", str(EXAMPLE), "--rates-hz", "5000", "--confirm-live"]) == 2
    assert not (tmp_path / "data").exists()


def test_live_ladder_reads_only_and_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    motors = _install(monkeypatch)
    code, summary, rows = _run(tmp_path, monkeypatch)
    motor = motors[-1]
    assert code == 0
    assert motor.armed is False
    assert motor._stop_on_exit is False
    assert CMD_STOP not in motor.tx
    assert set(motor.tx) == {CMD_READ_MULTI_TURN, CMD_READ_STATE1}
    assert motor.tx.count(CMD_READ_STATE1) == 4
    assert motor.config.can.timeout_s == pytest.approx(0.02)
    assert motor.trace == []
    s50, s1000 = summary["steps"]
    assert s50["attempts"] == pytest.approx(100, abs=1)
    assert s1000["attempts"] == pytest.approx(2000, abs=1)
    assert s50["rtt_us"]["p99"] == pytest.approx(300.0)
    assert s50["state1_start"] == {"ok": True, "voltage_v": 24.3, "error_byte": 0}
    assert s50["e1_pass"] and s1000["e1_pass"]
    assert summary["gates"]["E1"]["max_clean_rate_hz"] == 1000.0
    assert summary["stop_issued_count"] == 0
    assert len(rows) == s50["attempts"] + s1000["attempts"]
    first = rows[0]
    assert int(first["t_reply_real_ns"]) - int(first["t_request_real_ns"]) == 300_000
    assert first["valid"] == "1" and float(first["angle_deg"]) == pytest.approx(-10.19)


def test_isolated_misses_fail_e1_without_abort(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, ok_fn=lambda n: n % 10 != 0)
    code, summary, rows = _run(tmp_path, monkeypatch, rates_hz=(100.0,))
    step = summary["steps"][0]
    assert code == 0
    assert step["missed"] == step["attempts"] // 10
    assert step["e1_pass"] is False
    assert summary["gates"]["E1"]["max_clean_rate_hz"] is None
    assert any(r["valid"] == "0" and r["latency_us"] == "" for r in rows)


def test_consecutive_misses_abort_without_stop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    motors = _install(monkeypatch, ok_fn=lambda n: n < 20)
    code, summary, _rows = _run(tmp_path, monkeypatch, rates_hz=(100.0, 200.0))
    assert code == 1
    assert "consecutive missed" in summary["abort_reason"]
    assert len(summary["steps"]) == 1
    assert CMD_STOP not in motors[-1].tx


def test_interface_error_counter_change_fails_e1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _install(monkeypatch, counters=lambda n: {"channel": "can0", "rx_errors": str(n), "tx_errors": "0"})
    _code, summary, _rows = _run(tmp_path, monkeypatch, rates_hz=(100.0,))
    step = summary["steps"][0]
    assert step["interface_counter_delta"]["rx_errors"] == 1
    assert step["e1_pass"] is False
