"""Read-only CAN query round-trip ladder (gates E1, E2).

Each rate step sends ``0x92`` on a fixed schedule and records whether a valid
reply came back and how long it took. ``0x9A`` is read once at the start and
once at the end of each step for voltage and the error byte. Nothing else is
transmitted: no stop, no enable, no motion, no current.

Every sample also carries CLOCK_REALTIME nanoseconds for the request and the
reply, so a log taken while the arm is swung by hand can be aligned with the
Pi's Orbis log (gate E2, ``scripts/align_motor_orbis.py``).
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
import time
from dataclasses import replace
from typing import Any, Callable, Sequence

from acrobat.campaign.schema import TEST_CAN_RTT
from acrobat.campaign.telemetry_loss import CONSECUTIVE_LOSS_ABORT
from acrobat.config import BenchConfig
from acrobat.exceptions import AcrobatError, SafetyError
from acrobat.motor import MotorCAN
from acrobat.runlog import (
    collect_metadata,
    create_run_directory,
    utc_now_iso,
    write_config_snapshot,
    write_json,
)

ALLOWED_TX = ("0x92", "0x9A")
WARNING = (
    "CAN ROUND-TRIP LADDER — 0x92 and 0x9A queries only. This tool never sends "
    "stop 0x81, enable 0x88, motion 0xA8, or current 0xA1. INTERNAL MOTOR ANGLE "
    "ONLY from 0x92."
)
DEFAULT_RATES_HZ = (50.0, 100.0, 250.0, 500.0, 1000.0)
RATE_HZ_MIN = 1.0
RATE_HZ_MAX = 1000.0
STEP_S_MIN = 2.0
STEP_S_MAX = 300.0
DEFAULT_STEP_S = 60.0
TOTAL_S_MAX = 1800.0
DEFAULT_REPLY_TIMEOUT_S = 0.02
REPLY_TIMEOUT_MIN_S = 0.001
REPLY_TIMEOUT_MAX_S = 0.25
E1_RTT_P99_US = 1000.0
ERROR_COUNTERS = ("rx_errors", "tx_errors", "rx_dropped", "tx_dropped", "rx_over_errors", "rx_crc_errors")

RAW_FIELDS = (
    "rate_hz", "seq", "t_request_mono_s", "t_request_real_ns", "t_reply_real_ns",
    "latency_us", "valid", "timed_out", "error_frame", "angle_deg",
    "host_echoes", "candidates", "sched_late_us",
)


def validate_plan(
    *, rates_hz: Sequence[float], step_s: float, reply_timeout_s: float
) -> tuple[tuple[float, ...], float, float]:
    rates = tuple(float(r) for r in rates_hz)
    if not rates:
        raise SafetyError("--rates-hz needs at least one rate")
    for rate in rates:
        if not math.isfinite(rate) or not (RATE_HZ_MIN <= rate <= RATE_HZ_MAX):
            raise SafetyError(f"each rate must be in [{RATE_HZ_MIN:g}, {RATE_HZ_MAX:g}] Hz, got {rate:g}")
    step = float(step_s)
    if not math.isfinite(step) or not (STEP_S_MIN <= step <= STEP_S_MAX):
        raise SafetyError(f"--step-s must be in [{STEP_S_MIN:g}, {STEP_S_MAX:g}] s")
    if step * len(rates) > TOTAL_S_MAX:
        raise SafetyError(f"total ladder time must be at most {TOTAL_S_MAX:g} s")
    timeout = float(reply_timeout_s)
    if not math.isfinite(timeout) or not (REPLY_TIMEOUT_MIN_S <= timeout <= REPLY_TIMEOUT_MAX_S):
        raise SafetyError(
            f"--reply-timeout-s must be in [{REPLY_TIMEOUT_MIN_S:g}, {REPLY_TIMEOUT_MAX_S:g}] s"
        )
    return rates, step, timeout


def print_plan(config: BenchConfig, *, rates: Sequence[float], step_s: float,
               reply_timeout_s: float, dry_run: bool) -> None:
    print(WARNING, flush=True)
    print(f"  dry-run: {dry_run}")
    print(
        f"  SocketCAN from YAML: interface={config.can.interface} channel={config.can.channel} "
        f"bitrate={config.can.bitrate} receive_own_messages={config.can.receive_own_messages}"
    )
    print(f"  request ID: 0x{config.motor.command_id:03X}  response ID: 0x{config.motor.response_id:03X}")
    print(f"  rates: {', '.join(f'{r:g}' for r in rates)} Hz, {step_s:g} s each")
    print(f"  reply timeout: {reply_timeout_s:g} s (YAML can.timeout_s is not used here)")
    print(f"  allowed TX opcodes: {', '.join(ALLOWED_TX)}; never 0x81/0x88/0xA8/0xA0/0xA1/0xA2/0xA4")


def _p(ordered: list[float], q: float) -> float | None:
    if not ordered:
        return None
    idx = max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))
    return float(ordered[idx])


def _describe(values: list[float]) -> dict[str, Any]:
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "min": ordered[0] if ordered else None,
        "mean": statistics.fmean(ordered) if ordered else None,
        "p50": _p(ordered, 0.50),
        "p99": _p(ordered, 0.99),
        "p999": _p(ordered, 0.999),
        "max": ordered[-1] if ordered else None,
    }


def _counter_delta(before: dict[str, Any] | None, after: dict[str, Any] | None) -> dict[str, int | None]:
    out: dict[str, int | None] = {}
    for name in ERROR_COUNTERS:
        try:
            out[name] = int(str((after or {})[name])) - int(str((before or {})[name]))
        except (KeyError, TypeError, ValueError):
            out[name] = None
    return out


def _read_state1(motor: Any) -> dict[str, Any]:
    try:
        state = motor.read_state1()
    except (AcrobatError, OSError, TimeoutError) as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "voltage_v": float(state.voltage_v), "error_byte": int(state.error_byte)}


def run_can_rtt(
    config: BenchConfig,
    *,
    rates_hz: Sequence[float] = DEFAULT_RATES_HZ,
    step_s: float = DEFAULT_STEP_S,
    reply_timeout_s: float = DEFAULT_REPLY_TIMEOUT_S,
    dry_run: bool,
    rtt_p99_us: float = E1_RTT_P99_US,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
    realtime_ns_fn: Callable[[], int] = time.time_ns,
) -> int:
    rates, step_s, reply_timeout_s = validate_plan(
        rates_hz=rates_hz, step_s=step_s, reply_timeout_s=reply_timeout_s
    )
    print_plan(config, rates=rates, step_s=step_s, reply_timeout_s=reply_timeout_s, dry_run=dry_run)
    run = create_run_directory(config, TEST_CAN_RTT)
    write_config_snapshot(run, config)
    config_hash = hashlib.sha256(json.dumps(config.raw, sort_keys=True).encode("utf-8")).hexdigest()
    plan = {
        "allowed_tx": list(ALLOWED_TX),
        "rates_hz": list(rates),
        "step_s": step_s,
        "reply_timeout_s": reply_timeout_s,
        "consecutive_loss_abort_threshold": CONSECUTIVE_LOSS_ABORT,
        "never_sends_stop": True,
        "warning": WARNING,
    }
    metadata = collect_metadata(config, test_name=TEST_CAN_RTT, dry_run=dry_run, armed=False, extra=plan)
    write_json(run.metadata_path, metadata)
    print(f"  run dir: {run.path}", flush=True)
    summary: dict[str, Any] = {
        "test_name": TEST_CAN_RTT,
        "ok": False,
        "dry_run": dry_run,
        "run_dir": str(run.path),
        "git_commit": metadata.get("git_commit"),
        "config_hash_sha256": config_hash,
        "started_at_utc": utc_now_iso(),
        **plan,
        "steps": [],
        "abort_reason": None,
        "stop_issued_count": 0,
        "label": "internal motor angle / CAN query round trip; not output-shaft angle",
        "time_note": "t_*_real_ns are CLOCK_REALTIME on the Jetson. Align with the Pi only after chrony locks.",
    }
    raw_path = run.path / "raw.csv"
    if dry_run:
        with raw_path.open("w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow(RAW_FIELDS)
        summary["ok"] = True
        summary["note"] = "dry-run: no CAN open, no transmit"
        summary["finished_at_utc"] = utc_now_iso()
        write_json(run.summary_path, summary)
        print("  dry-run complete (no CAN)", flush=True)
        return 0

    rt_config = replace(config, can=replace(config.can, timeout_s=reply_timeout_s))
    fh = raw_path.open("w", newline="", encoding="utf-8")
    writer = csv.DictWriter(fh, fieldnames=RAW_FIELDS)
    writer.writeheader()
    motor: MotorCAN | None = None
    abort_reason: str | None = None
    try:
        motor = MotorCAN(rt_config, armed=False, dry_run=False)
        motor._stop_on_exit = False
        motor.connect()
        motor._stop_on_exit = False
        for rate in rates:
            step, abort_reason = _run_step(
                motor, rate=rate, step_s=step_s, writer=writer, rtt_p99_us=rtt_p99_us,
                sleep_fn=sleep_fn, monotonic_fn=monotonic_fn, realtime_ns_fn=realtime_ns_fn,
            )
            summary["steps"].append(step)
            fh.flush()
            print(
                f"  {rate:7g} Hz  sent {step['attempts']}  missed {step['missed']}  "
                f"rtt p50 {step['rtt_us']['p50'] or 0:.0f} us  p99 {step['rtt_us']['p99'] or 0:.0f} us  "
                f"E1 {'pass' if step['e1_pass'] else 'FAIL'}",
                flush=True,
            )
            if abort_reason:
                break
    except KeyboardInterrupt:
        abort_reason = abort_reason or "interrupted"
    except (AcrobatError, OSError, TimeoutError) as exc:
        abort_reason = abort_reason or str(exc)
    finally:
        if motor is not None:
            try:
                motor._stop_on_exit = False
                motor.disconnect()
            except Exception:
                pass
        fh.close()

    passing = [s["rate_hz"] for s in summary["steps"] if s["e1_pass"]]
    summary["abort_reason"] = abort_reason
    summary["failures"] = [abort_reason] if abort_reason else []
    summary["gates"] = {
        "E1": {
            "rates_passing_hz": passing,
            "max_clean_rate_hz": max(passing) if passing else None,
            "criteria": {"missed": 0, "error_frames": 0, "rtt_p99_us_below": rtt_p99_us,
                         "interface_error_counters": "unchanged"},
        }
    }
    summary["ok"] = abort_reason is None
    summary["finished_at_utc"] = utc_now_iso()
    write_json(run.summary_path, summary)
    print(f"  E1 rates passing: {passing or 'none'}")
    print(f"  csv: {raw_path}")
    print(f"  json: {run.summary_path}")
    if abort_reason:
        print(f"  abort: {abort_reason}", flush=True)
        return 1
    return 0


def _run_step(
    motor: Any,
    *,
    rate: float,
    step_s: float,
    writer: csv.DictWriter,
    rtt_p99_us: float,
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
    realtime_ns_fn: Callable[[], int],
) -> tuple[dict[str, Any], str | None]:
    period = 1.0 / rate
    diag_before = _diagnostics(motor)
    state_start = _read_state1(motor)
    latencies: list[float] = []
    late: list[float] = []
    attempts = valid = missed = error_frames = echoes = streak = max_streak = skipped = 0
    abort_reason: str | None = None
    start = monotonic_fn()
    deadline = start + step_s
    next_t = start
    while True:
        now = monotonic_fn()
        if now >= deadline:
            break
        if now < next_t:
            sleep_fn(min(next_t - now, deadline - now))
            continue
        sched_late = now - next_t
        t_real = realtime_ns_fn()
        attempt = motor.observe_multi_turn()
        attempts += 1
        trace = getattr(motor, "trace", None)
        if isinstance(trace, list):
            trace.clear()
        echoes += len(getattr(attempt, "host_echoes", ()) or ())
        ok = bool(getattr(attempt, "valid", False)) and attempt.reading is not None
        latency = getattr(attempt, "latency_s", None)
        if getattr(attempt, "error_frame", False):
            error_frames += 1
        if ok:
            valid += 1
            streak = 0
            if latency is not None:
                latencies.append(float(latency) * 1e6)
        else:
            missed += 1
            streak += 1
            max_streak = max(max_streak, streak)
        late.append(sched_late * 1e6)
        writer.writerow({
            "rate_hz": f"{rate:g}",
            "seq": attempts - 1,
            "t_request_mono_s": f"{getattr(attempt, 't_request_monotonic_s', now):.6f}",
            "t_request_real_ns": t_real,
            "t_reply_real_ns": t_real + int(float(latency) * 1e9) if ok and latency is not None else "",
            "latency_us": f"{float(latency) * 1e6:.1f}" if ok and latency is not None else "",
            "valid": int(ok),
            "timed_out": int(bool(getattr(attempt, "timed_out", False))),
            "error_frame": int(bool(getattr(attempt, "error_frame", False))),
            "angle_deg": f"{attempt.reading.angle_deg:.2f}" if ok else "",
            "host_echoes": len(getattr(attempt, "host_echoes", ()) or ()),
            "candidates": len(getattr(attempt, "candidates", ()) or ()),
            "sched_late_us": f"{sched_late * 1e6:.1f}",
        })
        if streak >= CONSECUTIVE_LOSS_ABORT:
            abort_reason = f"{CONSECUTIVE_LOSS_ABORT} consecutive missed valid 0x92 replies at {rate:g} Hz"
            break
        next_t += period
        after = monotonic_fn()
        if after - next_t > period:
            missed_slots = int((after - next_t) // period)
            skipped += missed_slots
            next_t += missed_slots * period
    elapsed = max(monotonic_fn() - start, 1e-9)
    state_end = _read_state1(motor)
    diag_after = _diagnostics(motor)
    rtt = _describe(latencies)
    counters = _counter_delta(diag_before, diag_after)
    counters_clean = all(v in (0, None) for v in counters.values())
    e1_pass = (
        abort_reason is None and attempts > 0 and missed == 0 and error_frames == 0
        and rtt["p99"] is not None and rtt["p99"] < rtt_p99_us and counters_clean
    )
    step = {
        "rate_hz": rate,
        "duration_s": elapsed,
        "attempts": attempts,
        "achieved_rate_hz": attempts / elapsed,
        "skipped_slots": skipped,
        "valid": valid,
        "missed": missed,
        "loss_rate": missed / attempts if attempts else None,
        "max_consecutive_missed": max_streak,
        "error_frames": error_frames,
        "host_echoes": echoes,
        "rtt_us": rtt,
        "sched_late_us": _describe(late),
        "state1_start": state_start,
        "state1_end": state_end,
        "interface_counter_delta": counters,
        "e1_pass": bool(e1_pass),
        "abort_reason": abort_reason,
    }
    return step, abort_reason


def _diagnostics(motor: Any) -> dict[str, Any] | None:
    try:
        return motor.interface_diagnostics()
    except Exception:  # noqa: BLE001
        return None
