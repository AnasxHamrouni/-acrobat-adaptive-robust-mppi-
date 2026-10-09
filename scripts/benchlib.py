"""Shared helpers for the bench scripts. Standard library only, so it runs on the Pi and the Jetson."""

from __future__ import annotations

import json
import math
import os
import platform
import socket
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Sequence


def run_dir(root: Path, name: str, *, now: datetime | None = None) -> Path:
    """Create ``root/YYYY-MM-DD/<name>_HHMMSS/``, adding a suffix on clash."""
    stamp = now or datetime.now().astimezone()
    base = Path(root) / stamp.strftime("%Y-%m-%d") / f"{name}_{stamp.strftime('%H%M%S')}"
    path = base
    suffix = 1
    while path.exists():
        path = Path(f"{base}_{suffix}")
        suffix += 1
    path.mkdir(parents=True, exist_ok=False)
    return path


def percentile(ordered: Sequence[float], q: float) -> float | None:
    """Nearest-rank percentile of an already sorted sequence; ``q`` in [0, 1]."""
    if not ordered:
        return None
    idx = max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))
    return float(ordered[idx])


def describe(values: Iterable[float]) -> dict[str, float | int | None]:
    data = sorted(float(v) for v in values)
    n = len(data)
    if n == 0:
        return {"n": 0, "mean": None, "min": None, "p50": None, "p90": None,
                "p99": None, "p999": None, "max": None}
    return {
        "n": n,
        "mean": math.fsum(data) / n,
        "min": data[0],
        "p50": percentile(data, 0.50),
        "p90": percentile(data, 0.90),
        "p99": percentile(data, 0.99),
        "p999": percentile(data, 0.999),
        "max": data[-1],
    }


def std(values: Sequence[float]) -> float | None:
    n = len(values)
    if n < 2:
        return None
    mean = math.fsum(values) / n
    return math.sqrt(math.fsum((v - mean) ** 2 for v in values) / (n - 1))


def linear_fit(x: Sequence[float], y: Sequence[float]) -> tuple[float, float] | None:
    """Least-squares slope and intercept of y on x."""
    n = len(x)
    if n < 2 or n != len(y):
        return None
    mx = math.fsum(x) / n
    my = math.fsum(y) / n
    sxx = math.fsum((a - mx) ** 2 for a in x)
    if sxx == 0.0:
        return None
    sxy = math.fsum((a - mx) * (b - my) for a, b in zip(x, y))
    slope = sxy / sxx
    return slope, my - slope * mx


def set_realtime(priority: int | None, cpu: int | None) -> dict[str, Any]:
    """Best effort SCHED_FIFO priority and CPU pinning. Never raises."""
    applied: dict[str, Any] = {"sched_fifo_priority": None, "cpu": None, "errors": []}
    if cpu is not None:
        try:
            os.sched_setaffinity(0, {int(cpu)})
            applied["cpu"] = int(cpu)
        except (AttributeError, OSError, ValueError) as exc:
            applied["errors"].append(f"affinity: {exc}")
    if priority is not None:
        try:
            os.sched_setscheduler(0, os.SCHED_FIFO, os.sched_param(int(priority)))
            applied["sched_fifo_priority"] = int(priority)
        except (AttributeError, OSError, PermissionError) as exc:
            applied["errors"].append(f"SCHED_FIFO: {exc} (run with sudo, or use chrt)")
    return applied


def host_info() -> dict[str, str]:
    return {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
    }


def write_json(path: Path, payload: Any) -> None:
    Path(path).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def parse_host_port(text: str, default_port: int) -> tuple[str, int]:
    """``host``, ``host:port``, or ``:port``."""
    if ":" in text:
        host, port = text.rsplit(":", 1)
        return host or "0.0.0.0", int(port)
    return text, default_port
