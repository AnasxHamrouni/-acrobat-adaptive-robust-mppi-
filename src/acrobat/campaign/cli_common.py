"""Shared argparse / live-gate helpers for pre-mount campaign CLIs."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from acrobat.cli import build_parser
from acrobat.exceptions import SafetyError
from acrobat.safety import OPERATOR_LIVE_CONFIRM

OPERATOR_CONFIRM = OPERATOR_LIVE_CONFIRM


def add_campaign_live_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="Required to open CAN and transmit. Default is dry-run.",
    )
    parser.add_argument(
        "--max-travel-deg",
        type=float,
        default=None,
        help="Required for live: conservative cumulative |0xA8| travel ceiling (deg).",
    )
    parser.add_argument(
        "--max-speed-dps",
        type=float,
        default=None,
        help="Required for live: commanded-speed ceiling (deg/s).",
    )
    parser.add_argument(
        "--allow-large-travel",
        action="store_true",
        help="Permit |command| amplitudes above 30 deg.",
    )
    parser.add_argument(
        "--allow-moderate-speed",
        action="store_true",
        help="Permit commanded speeds above 2 deg/s.",
    )
    parser.add_argument(
        "--sample-hz",
        type=float,
        default=None,
        help="0x92 sample rate in Hz (CLI default if omitted).",
    )
    parser.add_argument(
        "--settle-s",
        type=float,
        default=None,
        help="Settle observation after motion (seconds).",
    )
    parser.add_argument(
        "--post-stop-s",
        type=float,
        default=None,
        help="Observation after 0x81 (seconds).",
    )


def parse_csv_floats(text: str) -> list[float]:
    parts = [p.strip() for p in str(text).split(",") if p.strip()]
    if not parts:
        raise SafetyError("expected a comma-separated number list")
    return [float(p) for p in parts]


def resolve_dry_run(args: argparse.Namespace) -> bool:
    return (not bool(args.confirm_live)) or bool(getattr(args, "dry_run", False))


def require_live_envelope(args: argparse.Namespace, *, dry_run: bool) -> tuple[float, float]:
    """Return (max_travel_deg, max_speed_dps). Live requires explicit flags."""

    if dry_run:
        travel = args.max_travel_deg if args.max_travel_deg is not None else 1e9
        speed = args.max_speed_dps if args.max_speed_dps is not None else 10.0
        if travel <= 0 or speed <= 0:
            raise SafetyError("travel and speed ceilings must be positive")
        return float(travel), float(speed)
    missing: list[str] = []
    if not args.confirm_live:
        missing.append("--confirm-live")
    if args.max_travel_deg is None:
        missing.append("--max-travel-deg")
    if args.max_speed_dps is None:
        missing.append("--max-speed-dps")
    if missing:
        raise SafetyError(
            "Live campaign motion requires "
            + ", ".join(missing)
            + ". No CAN bus was opened."
        )
    if args.max_travel_deg <= 0 or args.max_speed_dps <= 0:
        raise SafetyError("--max-travel-deg and --max-speed-dps must be positive")
    return float(args.max_travel_deg), float(args.max_speed_dps)


def refuse_missing_confirm(name: str) -> int:
    print(
        f"Refusing {name}: pass --confirm-live for CAN, or omit it for dry-run. "
        "No CAN bus was opened and no frames were sent.",
        file=sys.stderr,
    )
    return 2


def prompt_confirm() -> str:
    return input(f'Type {OPERATOR_CONFIRM} to open CAN and command motion: ').strip()


def campaign_parser(description: str) -> argparse.ArgumentParser:
    parser = build_parser(description)
    add_campaign_live_flags(parser)
    return parser


def unused_argv(_: Sequence[str] | None = None) -> None:
    return None
