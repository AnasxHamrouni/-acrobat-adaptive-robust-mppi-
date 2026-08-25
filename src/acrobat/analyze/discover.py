"""Discover timestamped experiment run directories under ``data/``."""

from __future__ import annotations

import re
from pathlib import Path

from acrobat.analyze.models import EXPERIMENT_PREFIXES, RunPaths

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RUN_RE = re.compile(
    r"^(?P<exp>"
    + "|".join(re.escape(p) for p in EXPERIMENT_PREFIXES)
    + r")_(?P<clock>\d{6})(?:_\d+)?$"
)


def discover_runs(
    input_root: Path,
    *,
    include_dates: list[str] | None = None,
) -> list[RunPaths]:
    """Return run directories under ``input_root/YYYY-MM-DD/<experiment>_HHMMSS/``.

    Never writes. Skips unknown folder names.
    """

    root = Path(input_root)
    if not root.is_dir():
        raise FileNotFoundError(f"Input data root does not exist: {root}")

    dates = sorted(p for p in root.iterdir() if p.is_dir() and _DATE_RE.match(p.name))
    if include_dates:
        wanted = set(include_dates)
        dates = [p for p in dates if p.name in wanted]
        missing = wanted - {p.name for p in dates}
        if missing:
            raise FileNotFoundError(
                "Requested date folders not found under "
                f"{root}: {', '.join(sorted(missing))}"
            )

    runs: list[RunPaths] = []
    for day in dates:
        for child in sorted(day.iterdir()):
            if not child.is_dir():
                continue
            match = _RUN_RE.match(child.name)
            if not match:
                continue
            runs.append(
                RunPaths(
                    path=child,
                    date=day.name,
                    name=child.name,
                    experiment=match.group("exp"),
                    summary_path=_optional_file(child / "summary.json"),
                    metadata_path=_optional_file(child / "metadata.json"),
                    csv_path=_optional_file(child / "raw.csv")
                    or _optional_file(child / "raw.json"),
                    config_path=_optional_file(child / "config_snapshot.yaml"),
                )
            )
    return runs


def _optional_file(path: Path) -> Path | None:
    return path if path.is_file() else None
