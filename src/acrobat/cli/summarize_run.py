"""Read-only stdout summary of one completed characterization run (no CAN)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from acrobat.analyze.summarize_run import SummarizeRunError, summarize_run_directory
from acrobat.cli import configure_logging


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Print a concise, deterministic summary of one completed run directory. "
            "Reads summary.json and optional raw.csv. Never opens CAN, never writes, "
            "never plots or generates PDFs. INTERNAL MOTOR ANGLE ONLY."
        )
    )
    parser.add_argument(
        "run_dir",
        type=Path,
        help="Path to a run directory containing summary.json",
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
        text = summarize_run_directory(args.run_dir)
    except SummarizeRunError as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2
    print(text, end="" if text.endswith("\n") else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
