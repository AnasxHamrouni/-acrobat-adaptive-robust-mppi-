"""Shared CLI helpers. Importing this module does not open CAN."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from acrobat.config import BenchConfig, load_config


def build_parser(description: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="YAML config path (default: configs/default.yaml)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not open CAN or send frames. Read commands cannot succeed.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    return parser


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s %(name)s: %(message)s")


def load_cli_config(args: argparse.Namespace) -> BenchConfig:
    return load_config(args.config)
