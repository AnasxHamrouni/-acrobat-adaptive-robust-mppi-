"""Identification runs on the rig: 0xA1 current commands with the Pi encoder stream on one clock.

Runs on the Jetson (motor CAN). The Pi streams both Orbis encoders over UDP with
``scripts/orbis_stream.py --send 192.168.77.1:5600``; chrony keeps the two clocks
within tens of microseconds, so the Pi sample stamps and the Jetson command stamps
share one time base (CLOCK_REALTIME, nanoseconds).

Two schedules:

* ``hold``: constant current levels, each held, both signs, small first. With the
  shoulder free the arm settles with link 1 hanging and link 2 tilted so that gravity
  balances the motor torque, k·iq = p5·sin(θ2abs). That calibrates counts → N·m.
* ``step``: repeated 0 → iq → 0 steps from rest. The time from the command to the
  first encoder motion is the actuator delay.

Every run is bounded by the probe cap (|iq| ≤ 1024 counts, enforced again inside
``MotorCAN``), aborts on a stale encoder stream, on shoulder excursion, on link-2
tilt and on joint speed, and always sends stop ``0x81`` on exit.
"""

from __future__ import annotations

import bisect
import csv
import json
import math
import socket
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol, Sequence

import numpy as np

from acrobat.exceptions import CommunicationError, SafetyError
from acrobat.protocol import TORQUE_PROBE_MAX_ABS_IQ

_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))
import orbis_wire  # noqa: E402

COUNTS_PER_REV = orbis_wire.COUNTS_PER_REV
RAD_PER_COUNT = 2.0 * math.pi / COUNTS_PER_REV


# --------------------------------------------------------------------------- schedules


@dataclass(frozen=True)
class Segment:
    t0: float
    t1: float
    iq: int
    label: str


def _check_iq(iq: int) -> int:
    iq = int(iq)
    if abs(iq) > TORQUE_PROBE_MAX_ABS_IQ:
        raise SafetyError(f"|iq|={abs(iq)} exceeds the probe cap {TORQUE_PROBE_MAX_ABS_IQ}")
    return iq


def hold_schedule(levels: Sequence[int], *, hold_s: float = 4.0, rest_s: float = 3.0, lead_s: float = 1.0) -> list[Segment]:
    """Rest, then each level held ``hold_s`` with ``rest_s`` of zero current between levels."""

    if hold_s <= 0.5 or rest_s < 0.0:
        raise SafetyError("hold_s must exceed 0.5 s and rest_s must be >= 0")
    segs = [Segment(0.0, lead_s, 0, "lead")]
    t = lead_s
    for level in levels:
        iq = _check_iq(level)
        if iq == 0:
            raise SafetyError("hold levels must be nonzero")
        segs.append(Segment(t, t + hold_s, iq, f"hold{iq:+d}"))
        t += hold_s
        segs.append(Segment(t, t + rest_s, 0, "rest"))
        t += rest_s
    return segs


def stairs_schedule(
    levels: Sequence[int], *, step_s: float = 3.0, rest_s: float = 5.0, lead_s: float = 1.0
) -> list[Segment]:
    """Friction-curve staircase: for each direction, step through ``levels`` without stopping.

    The first (largest) level spins link 2 up; each lower level lets it settle at a lower
    steady speed, where k·i balances friction. ``rest_s`` of zero current after each
    direction lets it coast to rest. Levels are positive counts, run + then −.
    """

    if step_s <= 0.5 or rest_s <= 0.0:
        raise SafetyError("step_s must exceed 0.5 s and rest_s must be positive")
    values = [_check_iq(v) for v in levels]
    if not values or any(v <= 0 for v in values):
        raise SafetyError("stairs levels must be positive counts (both signs are run)")
    segs = [Segment(0.0, lead_s, 0, "lead")]
    t = lead_s
    for sign in (1, -1):
        for v in values:
            segs.append(Segment(t, t + step_s, sign * v, f"stair{sign * v:+d}"))
            t += step_s
        segs.append(Segment(t, t + rest_s, 0, "coast"))
        t += rest_s
    return segs


def step_schedule(iq: int, *, count: int = 10, on_s: float = 0.6, off_s: float = 2.5, lead_s: float = 1.0, alternate: bool = True) -> list[Segment]:
    """``count`` steps 0 → ±iq → 0. Alternating signs keep the arm near hanging."""

    iq = _check_iq(iq)
    if iq == 0 or count < 1 or on_s <= 0.0 or off_s <= 0.0:
        raise SafetyError("step needs nonzero iq, count >= 1, positive on/off times")
    segs = [Segment(0.0, lead_s, 0, "lead")]
    t = lead_s
    for i in range(count):
        level = -iq if (alternate and i % 2) else iq
        segs.append(Segment(t, t + on_s, level, f"step{i}"))
        t += on_s
        segs.append(Segment(t, t + off_s, 0, "rest"))
        t += off_s
    return segs


def profile_schedule(
    iq: Sequence[int],
    *,
    dt_s: float,
    lead_s: float = 1.0,
    tail_s: float = 2.0,
) -> list[Segment]:
    """Per-tick schedule from an integer current profile sampled every ``dt_s``."""

    values = [_check_iq(v) for v in iq]
    if not values or dt_s <= 0.0:
        raise SafetyError("profile is empty or dt is not positive")
    segs = [Segment(0.0, lead_s, 0, "lead")]
    t = lead_s
    for v in values:
        segs.append(Segment(t, t + dt_s, v, "profile"))
        t += dt_s
    segs.append(Segment(t, t + tail_s, 0, "tail"))
    return segs


def iq_at(segments: Sequence[Segment], t: float) -> int | None:
    for seg in segments:
        if seg.t0 <= t < seg.t1:
            return seg.iq
    return None


# --------------------------------------------------------------------------- encoders


@dataclass(frozen=True)
class EncoderSample:
    rx_ns: int
    t_real_ns: int
    seq: int
    shoulder_counts: int
    elbow_counts: int
    valid: bool


class EncoderSource(Protocol):
    def latest(self) -> EncoderSample | None: ...
    def samples(self) -> list[EncoderSample]: ...
    def close(self) -> None: ...


class UdpEncoderReceiver:
    """Background UDP receiver for ``orbis_stream.py --send`` packets."""

    def __init__(self, bind: str = "0.0.0.0:5600") -> None:
        host, _, port = bind.rpartition(":")
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 22)
        self._sock.bind((host or "0.0.0.0", int(port)))
        self._sock.settimeout(0.05)
        self._lock = threading.Lock()
        self._all: list[EncoderSample] = []
        self._latest: EncoderSample | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                data = self._sock.recv(256)
            except (TimeoutError, socket.timeout):
                continue
            except OSError:
                return
            sample = orbis_wire.unpack(data)
            if sample is None:
                continue
            rec = EncoderSample(
                rx_ns=time.time_ns(),
                t_real_ns=sample.t_real_ns,
                seq=sample.seq,
                shoulder_counts=sample.shoulder.counts,
                elbow_counts=sample.elbow.counts,
                valid=sample.shoulder.valid and sample.elbow.valid,
            )
            with self._lock:
                self._all.append(rec)
                if rec.valid:
                    self._latest = rec

    def latest(self) -> EncoderSample | None:
        with self._lock:
            return self._latest

    def samples(self) -> list[EncoderSample]:
        with self._lock:
            return list(self._all)

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=1.0)
        self._sock.close()


# --------------------------------------------------------------------------- run


@dataclass(frozen=True)
class Limits:
    shoulder_deg: float = 60.0
    tilt_deg: float = 75.0
    speed_rad_s: float = 8.0
    stale_ms: float = 50.0
    rest_ptp_deg: float = 0.5
    vbus_max_v: float = 27.0
    vbus_every_ticks: int = 10
    # Abort if link 2's absolute angle moves this far from where the run started (deg).
    # For static tests where link 2 is tied down: a slipped or broken string trips it.
    link2_motion_deg: float = float("inf")


@dataclass
class RunResult:
    run_dir: Path
    aborted: str | None
    command_rows: int
    encoder_rows: int
    rest_counts: tuple[int, int]
    summary: dict[str, object] = field(default_factory=dict)


class MotorLike(Protocol):
    def enable(self, *, countdown: bool = True) -> None: ...
    def send_torque_closed_loop(self, iq_control: int): ...
    def stop(self) -> None: ...


CMD_FIELDS = ("t_send_ns", "t_reply_ns", "segment", "iq_cmd", "current_raw", "speed_raw", "motor_encoder", "q1_rad", "q2_rad", "enc_age_ms", "vbus_v")
ENC_FIELDS = ("rx_ns", "t_real_ns", "seq", "q1_rad", "q2_rad", "valid")


def measure_rest(
    source: EncoderSource,
    *,
    duration_s: float,
    limits: Limits,
    sleep_fn: Callable[[float], None] = time.sleep,
    now_ns_fn: Callable[[], int] = time.time_ns,
) -> tuple[int, int]:
    """Mean encoder counts while the arm hangs still; refuses if it is moving."""

    start = now_ns_fn()
    sleep_fn(duration_s)
    window = [s for s in source.samples() if s.valid and s.rx_ns >= start]
    if len(window) < 10:
        raise SafetyError("no encoder stream: start orbis_stream.py --send on the Pi first")
    sh = np.array([s.shoulder_counts for s in window], dtype=float)
    el = np.array([s.elbow_counts for s in window], dtype=float)
    ptp_deg = max(np.ptp(sh), np.ptp(el)) * 360.0 / COUNTS_PER_REV
    if ptp_deg > limits.rest_ptp_deg:
        raise SafetyError(f"arm is moving ({ptp_deg:.2f} deg peak-to-peak); let it hang still")
    return int(round(sh.mean())), int(round(el.mean()))


def save_zero(path: Path, counts: tuple[int, int], *, note: str = "") -> Path:
    """Store the hanging pose (encoder counts) used as q = 0 by later runs."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"shoulder_counts": int(counts[0]), "elbow_counts": int(counts[1]), "note": note,
             "saved_utc": datetime.now(timezone.utc).isoformat()},
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def load_zero(path: Path) -> tuple[int, int]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return int(data["shoulder_counts"]), int(data["elbow_counts"])


def _angles(sample: EncoderSample, rest: tuple[int, int], sign: tuple[int, int]) -> tuple[float, float]:
    q1 = sign[0] * (sample.shoulder_counts - rest[0]) * RAD_PER_COUNT
    q2 = sign[1] * (sample.elbow_counts - rest[1]) * RAD_PER_COUNT
    return q1, q2


def run_schedule(
    motor: MotorLike,
    source: EncoderSource,
    segments: Sequence[Segment],
    run_dir: Path,
    *,
    mode: str,
    rate_hz: float = 200.0,
    limits: Limits = Limits(),
    rest_s: float = 1.0,
    sign: tuple[int, int] = (1, 1),
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
    now_ns_fn: Callable[[], int] = time.time_ns,
    zero: tuple[int, int] | None = None,
) -> RunResult:
    """Play ``segments`` at ``rate_hz``; log commands and encoders; stop on any limit.

    ``zero`` is the hanging pose (encoder counts) that defines q = 0. Without it the
    still pose at the start is used, which is wrong if friction left the arm tilted.
    The arm must still be at rest before the run starts.
    """

    run_dir.mkdir(parents=True, exist_ok=False)
    still = measure_rest(source, duration_s=rest_s, limits=limits, sleep_fn=sleep_fn, now_ns_fn=now_ns_fn)
    rest = zero if zero is not None else still
    period = 1.0 / float(rate_hz)
    end_t = segments[-1].t1
    starts = [seg.t0 for seg in segments]
    aborted: str | None = None
    q12_start: float | None = None
    rows: list[dict[str, object]] = []
    prev: tuple[float, float, int] | None = None
    vmax_seen = 0.0
    motor.enable(countdown=False)
    try:
        t0 = monotonic_fn()
        next_tick = t0
        while True:
            t = monotonic_fn() - t0
            if t >= end_t:
                break
            seg = segments[max(bisect.bisect_right(starts, t) - 1, 0)]
            latest = source.latest()
            now_ns = now_ns_fn()
            if latest is None:
                aborted = "no encoder sample"
                break
            age_ms = (now_ns - latest.rx_ns) / 1e6
            if age_ms > limits.stale_ms:
                aborted = f"encoder stream stale ({age_ms:.0f} ms)"
                break
            q1, q2 = _angles(latest, rest, sign)
            if abs(math.degrees(q1)) > limits.shoulder_deg:
                aborted = f"shoulder {math.degrees(q1):.1f} deg beyond {limits.shoulder_deg} deg"
                break
            if abs(math.degrees(q1 + q2)) > limits.tilt_deg:
                aborted = f"link-2 tilt {math.degrees(q1 + q2):.1f} deg beyond {limits.tilt_deg} deg"
                break
            if q12_start is None:
                q12_start = q1 + q2
            if abs(math.degrees(q1 + q2 - q12_start)) > limits.link2_motion_deg:
                aborted = f"link 2 moved {math.degrees(q1 + q2 - q12_start):.1f} deg (limit {limits.link2_motion_deg} deg)"
                break
            if prev is not None and latest.t_real_ns > prev[2]:
                dt = (latest.t_real_ns - prev[2]) / 1e9
                speed = max(abs(q1 - prev[0]), abs(q2 - prev[1])) / dt
                if dt < 0.05 and speed > limits.speed_rad_s:
                    aborted = f"joint speed {speed:.1f} rad/s beyond {limits.speed_rad_s}"
                    break
            prev = (q1, q2, latest.t_real_ns)
            t_send = now_ns_fn()
            reply = motor.send_torque_closed_loop(seg.iq)
            t_reply = now_ns_fn()
            vbus = ""
            if limits.vbus_every_ticks > 0 and len(rows) % limits.vbus_every_ticks == 0 and hasattr(motor, "read_state1"):
                state = motor.read_state1()
                vbus = f"{state.voltage_v:.2f}"
                vmax_seen = max(vmax_seen, float(state.voltage_v))
                if state.voltage_v > limits.vbus_max_v:
                    aborted = f"bus voltage {state.voltage_v:.2f} V above {limits.vbus_max_v} V (regeneration)"
                if state.error_byte != 0:
                    aborted = f"drive error byte 0x{state.error_byte:02X}"
            rows.append(
                {
                    "t_send_ns": t_send,
                    "t_reply_ns": t_reply,
                    "segment": seg.label,
                    "iq_cmd": seg.iq,
                    "current_raw": getattr(reply, "current_raw", ""),
                    "speed_raw": getattr(reply, "speed_raw", ""),
                    "motor_encoder": getattr(reply, "encoder", ""),
                    "q1_rad": f"{q1:.6f}",
                    "q2_rad": f"{q2:.6f}",
                    "enc_age_ms": f"{age_ms:.3f}",
                    "vbus_v": vbus,
                }
            )
            if aborted is not None:
                break
            next_tick += period
            delay = next_tick - monotonic_fn()
            if delay > 0:
                sleep_fn(delay)
    except KeyboardInterrupt:
        aborted = "operator interrupt"
    except CommunicationError as exc:
        # e-stop or power loss: the drive stops answering mid-run. Keep the logs (the coast after an
        # e-stop is wanted data) instead of losing them with the exception.
        aborted = f"drive stopped answering (e-stop or power loss): {exc}"
    finally:
        try:
            motor.stop()
        except CommunicationError as exc:
            stop_error = str(exc)
        else:
            stop_error = None
    # keep logging the encoders a little longer after a drive loss so the whole coast is recorded
    sleep_fn(3.0 if aborted is not None and aborted.startswith("drive stopped") else 1.0)
    enc = source.samples()
    with (run_dir / "commands.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CMD_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    with (run_dir / "encoders.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(ENC_FIELDS)
        for s in enc:
            q1, q2 = _angles(s, rest, sign)
            writer.writerow((s.rx_ns, s.t_real_ns, s.seq, f"{q1:.6f}", f"{q2:.6f}", int(s.valid)))
    summary: dict[str, object] = {
        "mode": mode,
        "aborted": aborted,
        "stop_error": stop_error,
        "ok": aborted is None,
        "rate_hz": rate_hz,
        "command_rows": len(rows),
        "encoder_rows": len(enc),
        "rest_counts": {"shoulder": rest[0], "elbow": rest[1]},
        "zero_source": "saved hanging zero" if zero is not None else "still pose at start",
        "start_pose_deg": {
            "q1": math.degrees(sign[0] * (still[0] - rest[0]) * RAD_PER_COUNT),
            "q2": math.degrees(sign[1] * (still[1] - rest[1]) * RAD_PER_COUNT),
        },
        "sign": list(sign),
        "limits": limits.__dict__,
        "segments": [seg.__dict__ for seg in segments] if len(segments) <= 200 else
        [segments[0].__dict__, {"profile_ticks": len(segments) - 2}, segments[-1].__dict__],
        "probe_cap_abs_iq": TORQUE_PROBE_MAX_ABS_IQ,
        "vbus_max_seen_v": vmax_seen if vmax_seen > 0 else None,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return RunResult(run_dir, aborted, len(rows), len(enc), rest, summary)


def record_release(
    source: EncoderSource,
    run_dir: Path,
    *,
    duration_s: float,
    zero: tuple[int, int],
    sleep_fn: Callable[[float], None] = time.sleep,
    now_ns_fn: Callable[[], int] = time.time_ns,
    period_s: float = 0.005,
    until_rest: bool = False,
    rest_hold_s: float = 1.5,
) -> RunResult:
    """Encoder-only log for passive releases (motor unpowered, u = 0). No CAN is used.

    Writes the same files as a driven run; ``commands.csv`` holds u = 0 on a 200 Hz grid so
    the log can be fitted together with driven runs.
    """

    run_dir.mkdir(parents=True, exist_ok=False)
    t_start = now_ns_fn()
    if until_rest:
        # stop once the arm has moved and then stayed still near hanging for rest_hold_s
        moved = False
        still_since: int | None = None
        deadline = t_start + int(duration_s * 1e9)
        prev = None
        while now_ns_fn() < deadline:
            sleep_fn(0.05)
            latest = source.latest()
            if latest is None:
                continue
            q1, _ = _angles(latest, zero, (1, 1))
            if prev is not None:
                dq = abs(latest.shoulder_counts - prev.shoulder_counts) + abs(latest.elbow_counts - prev.elbow_counts)
                moving = dq > 3 or abs(math.degrees(q1)) > 6.0
                moved = moved or abs(math.degrees(q1)) > 20.0
                if moved and not moving:
                    still_since = still_since or now_ns_fn()
                    if now_ns_fn() - still_since > rest_hold_s * 1e9:
                        break
                else:
                    still_since = None
            prev = latest
    else:
        sleep_fn(duration_s)
    t_end = now_ns_fn()
    enc = [s for s in source.samples() if t_start <= s.t_real_ns <= t_end]
    if len(enc) < 100:
        raise SafetyError("no encoder stream during the release window")
    sign = (1, 1)
    with (run_dir / "commands.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CMD_FIELDS)
        writer.writeheader()
        t = t_start
        step = int(period_s * 1e9)
        while t <= t_end:
            writer.writerow({"t_send_ns": t, "t_reply_ns": t, "segment": "release", "iq_cmd": 0, "current_raw": 0,
                             "speed_raw": "", "motor_encoder": "", "q1_rad": "", "q2_rad": "", "enc_age_ms": ""})
            t += step
    with (run_dir / "encoders.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(ENC_FIELDS)
        for smp in enc:
            q1, q2 = _angles(smp, zero, sign)
            writer.writerow((smp.rx_ns, smp.t_real_ns, smp.seq, f"{q1:.6f}", f"{q2:.6f}", int(smp.valid)))
    summary = {"mode": "release", "aborted": None, "ok": True, "duration_s": duration_s, "encoder_rows": len(enc),
               "rest_counts": {"shoulder": zero[0], "elbow": zero[1]}, "zero_source": "saved hanging zero",
               "finished_utc": datetime.now(timezone.utc).isoformat()}
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return RunResult(run_dir, None, 0, len(enc), zero, summary)


def default_run_dir(root: Path, mode: str) -> Path:
    now = datetime.now()
    return Path(root) / now.strftime("%Y-%m-%d") / f"ident_{mode}_{now.strftime('%H%M%S')}"


# --------------------------------------------------------------------------- analysis


def load_run(run_dir: Path) -> tuple[dict, dict[str, np.ndarray], dict[str, np.ndarray]]:
    run_dir = Path(run_dir)
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))

    def read(path: Path) -> dict[str, np.ndarray]:
        with path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        out: dict[str, np.ndarray] = {}
        for key in rows[0].keys() if rows else []:
            try:
                out[key] = np.array([float(r[key]) if r[key] != "" else np.nan for r in rows])
            except ValueError:
                out[key] = np.array([r[key] for r in rows])
        return out

    return summary, read(run_dir / "commands.csv"), read(run_dir / "encoders.csv")


def analyze_hold(run_dir: Path, *, p5: float, settle_tail_s: float = 1.5) -> dict[str, object]:
    """Static tilt per level → torque scale k (N·m per count) and a static-friction torque f.

    Per level: θ = mean link-2 absolute tilt (q1 + q2) over the last ``settle_tail_s`` of
    the hold. Every hold starts from hanging, so the arm stops at the first angle where
    friction can hold it: p5·|sin θ| = k·|iq| − f (f ≥ 0 opposes the tilt on both sides).
    A straight-line fit of p5·|sin θ| against |iq| gives k (slope) and f (−intercept),
    separately for each direction and for both together. Levels that did not move
    (below the friction) are excluded from the fit.
    """

    summary, cmd, enc = load_run(run_dir)
    t_ns = enc["t_real_ns"]
    q1, q2 = enc["q1_rad"], enc["q2_rad"]
    ok = enc["valid"] > 0.5
    t_start_ns = float(cmd["t_send_ns"][0])
    levels: dict[int, dict[str, float]] = {}
    for seg in summary["segments"]:
        if not str(seg["label"]).startswith("hold"):
            continue
        a = t_start_ns + (seg["t1"] - settle_tail_s) * 1e9
        b = t_start_ns + seg["t1"] * 1e9
        sel = ok & (t_ns >= a) & (t_ns < b)
        if np.count_nonzero(sel) < 20:
            continue
        theta = float(np.mean(q1[sel] + q2[sel]))
        levels[int(seg["iq"])] = {
            "tilt_deg": math.degrees(theta),
            "shoulder_deg": math.degrees(float(np.mean(q1[sel]))),
            "tilt_ptp_deg": math.degrees(float(np.ptp(q1[sel] + q2[sel]))),
            "gravity_torque_nm": p5 * abs(math.sin(theta)),
        }

    def fit(items: list[tuple[int, dict[str, float]]]) -> dict[str, float] | None:
        moved = [(abs(iq), v["gravity_torque_nm"]) for iq, v in items if abs(v["tilt_deg"]) > 0.5]
        if len(moved) < 2:
            return None
        x = np.array([m[0] for m in moved], dtype=float)
        y = np.array([m[1] for m in moved], dtype=float)
        slope, icpt = np.polyfit(x, y, 1)
        resid = y - (slope * x + icpt)
        return {
            "k_nm_per_count": float(slope),
            "friction_nm": float(-icpt),
            "breakaway_counts": float(-icpt / slope) if slope > 0 else float("nan"),
            "levels_used": int(len(x)),
            "fit_rms_nm": float(np.sqrt(np.mean(resid**2))),
        }

    pos = fit([(i, v) for i, v in levels.items() if i > 0])
    neg = fit([(i, v) for i, v in levels.items() if i < 0])
    both = fit(list(levels.items()))
    return {
        "p5_nm": p5,
        "model": "p5*|sin(tilt)| = k*|iq| - f",
        "levels": {str(k): v for k, v in sorted(levels.items())},
        "positive": pos,
        "negative": neg,
        "both": both,
        "k_nm_per_count": both["k_nm_per_count"] if both else None,
        "aborted": summary.get("aborted"),
    }


def analyze_steps(run_dir: Path, *, threshold_deg: float = 0.15, fit_span: float = 8.0) -> dict[str, object]:
    """Delay from each 0 → iq command to (a) reported current and (b) first link-2 motion.

    Motion onset is quadratic, Δθ ≈ ½a(t − t₀)², so √|Δθ| is linear in t. Fit that line on
    samples between ``threshold_deg`` and ``fit_span``·threshold and take its intercept t₀,
    which removes the detection lag of a fixed threshold.
    """

    summary, cmd, enc = load_run(run_dir)
    t_send = cmd["t_send_ns"]
    iq = cmd["iq_cmd"]
    cur = cmd.get("current_raw")
    te = enc["t_real_ns"]
    th = enc["q1_rad"] + enc["q2_rad"]
    ok = enc["valid"] > 0.5
    thr = math.radians(threshold_deg)
    steps = []
    onsets = np.flatnonzero((iq[1:] != 0) & (iq[:-1] == 0)) + 1
    for i in onsets:
        tc = t_send[i]
        level = iq[i]
        rec: dict[str, float | None] = {"iq": float(level)}
        if cur is not None and np.all(np.isfinite(cur[i : i + 50])):
            hit = np.flatnonzero(np.abs(cur[i : i + 50]) >= 0.5 * abs(level))
            rec["current_ms"] = float((t_send[i + hit[0]] - tc) / 1e6) if hit.size else None
        before = ok & (te < tc) & (te > tc - 0.2e9)
        if np.count_nonzero(before) < 5:
            steps.append(rec)
            continue
        # baseline = straight-line trend over the 0.2 s before the step (handles slow creep)
        tb = (te[before] - tc) / 1e9
        slope, offset = np.polyfit(tb, th[before], 1)
        if np.ptp(th[before] - (slope * tb + offset)) > 0.5 * thr:
            rec["skipped"] = "arm oscillating before the step"
            steps.append(rec)
            continue
        after = ok & (te >= tc) & (te < tc + 0.5e9)
        ta = te[after]
        d = np.abs(th[after] - (slope * (ta - tc) / 1e9 + offset))
        cross = np.flatnonzero(d > thr)
        if cross.size == 0:
            rec["motion_ms"] = None
            steps.append(rec)
            continue
        rec["threshold_ms"] = float((ta[cross[0]] - tc) / 1e6)
        span = (d > thr) & (d < fit_span * thr)
        span[cross[0] + int(np.count_nonzero(span[cross[0]:])) :] = False
        if np.count_nonzero(span) >= 3:
            slope, icpt = np.polyfit((ta[span] - tc) / 1e6, np.sqrt(d[span]), 1)
            rec["motion_ms"] = float(-icpt / slope) if slope > 0 else None
        else:
            rec["motion_ms"] = rec["threshold_ms"]
        steps.append(rec)
    motion = [s["motion_ms"] for s in steps if s.get("motion_ms") is not None]
    current = [s["current_ms"] for s in steps if s.get("current_ms") is not None]
    return {
        "steps": steps,
        "steps_skipped_not_at_rest": int(sum(1 for s in steps if s.get("skipped"))),
        "motion_delay_ms_median": float(np.median(motion)) if motion else None,
        "motion_delay_ms_range": [float(np.min(motion)), float(np.max(motion))] if motion else None,
        "current_delay_ms_median": float(np.median(current)) if current else None,
        "aborted": summary.get("aborted"),
    }


def free_swing_mask(
    t: np.ndarray,
    q1: np.ndarray,
    *,
    rest_speed: float = 0.15,
    rest_angle_deg: float = 6.0,
    min_release_deg: float = 25.0,
    margin_s: float = 0.3,
) -> np.ndarray:
    """True where the arm swings freely after a hand release (hand contact excluded).

    A lift starts when the arm leaves rest; the release is the first turning point of the
    shoulder (velocity sign change) beyond ``min_release_deg`` after that. The free window
    runs from the release + ``margin_s`` until the arm is back at rest, minus ``margin_s``.
    A window that has not come back to rest when the log ends is dropped: it can hold the
    catch (one such 3.8 s window shifted k by 36% on 18 Nov 2026).
    """

    dt = float(np.median(np.diff(t)))
    w = max(int(round(0.04 / dt)), 1)
    v = np.convolve(np.gradient(q1, t), np.ones(w) / w, mode="same")
    at_rest = (np.abs(v) < rest_speed) & (np.abs(np.degrees(q1)) < rest_angle_deg)
    mask = np.zeros_like(q1, dtype=bool)
    m = int(round(margin_s / dt))
    i, n = 0, len(t)
    while i < n:
        while i < n and at_rest[i]:
            i += 1
        lift = i
        j = lift + 1
        release = None
        while j < n - 1 and not at_rest[j]:
            if abs(np.degrees(q1[j])) > min_release_deg and abs(v[j]) < rest_speed:
                # held (or turning) at a large angle: the release is the end of this stillness
                while j < n - 1 and abs(v[j]) < rest_speed:
                    j += 1
                release = j
                break
            j += 1
        if release is None:
            i = j + 1
            continue
        k = release + 1
        while k < n and not at_rest[k]:
            k += 1
        if k >= n:
            # the log ended mid-swing: the operator may already be catching the arm
            break
        a, b = release + m, k - m
        if b > a:
            mask[a:b] = True
        i = k
    return mask


def fit_runs(
    run_dirs: Sequence[Path],
    *,
    p5: float | None = None,
    fixed: dict[str, float] | None = None,
    eps: float = 0.05,
    torque_signal: str = "current",
    delay_s: float = 0.0,
    cutoff_hz: float = 6.0,
    grid_hz: float = 500.0,
    motor_friction: bool = True,
) -> dict[str, object]:
    """Base-parameter fit on one or more rig runs (profile runs and/or passive releases).

    Each run is resampled on a uniform grid in Pi time: angles from the 1 kHz encoder log,
    torque signal from the command log, either the drive's reported current
    (``"current"``) or the commanded current held from each send (``"command"``), shifted
    by ``delay_s``. Units of k are N·m per count. p5 is fixed to set the scale.
    """

    from acrobat.identify.regressor import DEFAULT_PARAMS, fit_base_params, prepare_log, regressor_rows, ALL_PARAMS

    pieces = []
    free_seconds: list[float] = []
    for run_dir in run_dirs:
        _, cmd, enc = load_run(run_dir)
        ok = enc["valid"] > 0.5
        te = enc["t_real_ns"][ok] / 1e9
        q1 = enc["q1_rad"][ok]
        q2 = enc["q2_rad"][ok]
        order = np.argsort(te)
        te, q1, q2 = te[order], q1[order], q2[order]
        tc = cmd["t_send_ns"] / 1e9 + float(delay_s)
        if torque_signal == "current":
            uc = cmd["current_raw"]
            tc = cmd["t_reply_ns"] / 1e9 + float(delay_s)
        elif torque_signal == "command":
            uc = cmd["iq_cmd"]
        else:
            raise ValueError("torque_signal must be 'current' or 'command'")
        good = np.isfinite(uc)
        tc, uc = tc[good], uc[good]
        t0 = max(te[0], tc[0])
        t1 = min(te[-1], tc[-1])
        if t1 - t0 < 5.0:
            continue
        grid = np.arange(t0, t1, 1.0 / grid_hz)
        qg = np.column_stack([np.interp(grid, te, q1), np.interp(grid, te, q2)])
        idx = np.clip(np.searchsorted(tc, grid, side="right") - 1, 0, len(tc) - 1)
        ug = uc[idx].astype(float)  # zero-order hold, as the drive holds the last command
        prepared = prepare_log(grid, qg, ug, cutoff_hz=cutoff_hz)
        if np.all(cmd["iq_cmd"] == 0):
            # release run: drop the hand-contact parts (lift, hold, catch)
            k = int(round(1.0 * grid_hz))  # prepare_log trims 1 s at each end
            keep = free_swing_mask(grid, qg[:, 0])[k : len(grid) - k]
            prepared = tuple(arr[keep] for arr in prepared)
            free_seconds.append(float(np.count_nonzero(keep) / grid_hz))
        pieces.append(prepared)
    if not pieces:
        raise SafetyError("no run had more than 5 s of overlapping encoder and command data")
    q, qd, qdd, u = (np.concatenate([p[i] for p in pieces]) for i in range(4))
    params = list(DEFAULT_PARAMS) + (["bm", "fcm"] if motor_friction else [])
    if fixed is None:
        if p5 is None:
            raise SafetyError("give p5 or a fixed parameter dict to set the scale")
        fixed = {"p5": p5}
    fit = fit_base_params(q, qd, qdd, u, eps=eps, fixed=fixed, params=params)
    full = regressor_rows(q, qd, qdd, u, eps=eps)
    vec = np.array([fit.values.get(n, 0.0) for n in ALL_PARAMS])
    resid = full @ vec
    motor_angle = q[:, 0] + q[:, 1]
    bins = np.linspace(-np.pi, np.pi, 37)
    wrapped = np.arctan2(np.sin(motor_angle), np.cos(motor_angle))
    which = np.digitize(wrapped, bins) - 1
    by_angle = [
        float(np.mean(resid[which == b, 1])) if np.count_nonzero(which == b) > 20 else None
        for b in range(len(bins) - 1)
    ]
    return {
        "fit": fit.as_dict(),
        "relative_std": fit.relative_std(),
        "samples": int(q.shape[0]),
        "runs": [str(r) for r in run_dirs],
        "fixed": dict(fixed),
        "free_swing_seconds": free_seconds,
        "torque_signal": torque_signal,
        "delay_s": delay_s,
        "cutoff_hz": cutoff_hz,
        "residual_rms_nm": [float(np.sqrt(np.mean(resid[:, 0] ** 2))), float(np.sqrt(np.mean(resid[:, 1] ** 2)))],
        "cogging_check": {
            "note": "mean joint-2 residual (N*m) per 10 deg bin of motor angle; a periodic pattern suggests cogging",
            "bin_edges_deg": [float(math.degrees(b)) for b in bins],
            "mean_residual_nm": by_angle,
        },
    }
