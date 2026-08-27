"""Read-only stdout trial inspector for one characterization run (no CAN)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from acrobat.analyze.inspect_run import InspectRunError, inspect_run_directory
from acrobat.cli import configure_logging


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Print a concise event timeline for one trial in a completed run directory. "
            "Reads summary.json and raw.csv. Never opens CAN, never writes, "
            "never plots or generates PDFs. INTERNAL MOTOR ANGLE ONLY. "
            "Default --trial-id is 6."
        )
    )
    parser.add_argument(
        "run_dir",
        type=Path,
        help="Path to a run directory containing summary.json and/or raw.csv",
    )
    parser.add_argument(
        "--trial-id",
        type=int,
        default=6,
        help="Trial to inspect (default: 6).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    try:
        text = inspect_run_directory(args.run_dir, trial_id=args.trial_id)
    except InspectRunError as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2
    print(text, end="" if text.endswith("\n") else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
