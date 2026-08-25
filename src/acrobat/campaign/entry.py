"""Shared campaign CLI entry helper."""

from __future__ import annotations

import sys
from typing import Any, Callable, Sequence

from acrobat.campaign.cli_common import (
    campaign_parser,
    parse_csv_floats,
    require_live_envelope,
    resolve_dry_run,
)
from acrobat.campaign.plans import TrialPlan
from acrobat.campaign.session import run_campaign
from acrobat.cli import configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, SafetyError


def campaign_entry(
    *,
    argv: Sequence[str] | None,
    test_type: str,
    description: str,
    add_args: Callable[[Any], None],
    build_plans: Callable[..., list[TrialPlan]],
    extra_from_args: Callable[[Any], dict[str, Any]] | None = None,
) -> int:
    parser = campaign_parser(description)
    add_args(parser)
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    dry_run = resolve_dry_run(args)
    try:
        config = load_cli_config(args)
        max_travel, max_speed = require_live_envelope(args, dry_run=dry_run)
        plans = build_plans(args, config, max_travel, max_speed, dry_run)
        extra = {
            "max_travel_deg": max_travel,
            "max_speed_dps": max_speed,
            "allow_large_travel": bool(args.allow_large_travel),
            "allow_moderate_speed": bool(args.allow_moderate_speed),
            "confirm_live": bool(args.confirm_live),
        }
        if extra_from_args:
            extra.update(extra_from_args(args))
    except (AcrobatError, SafetyError, ValueError) as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2
    return run_campaign(
        config,
        test_type=test_type,
        plans=plans,
        dry_run=dry_run,
        extra_metadata=extra,
    )


def csv_floats(value: str | None, default: list[float]) -> list[float]:
    if value is None:
        return list(default)
    return parse_csv_floats(value)
