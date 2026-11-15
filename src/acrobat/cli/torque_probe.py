"""Opt-in 0xA1 torque-closed-loop capability probe. Default dry-run."""

from __future__ import annotations

import sys
from typing import Callable, Sequence

from acrobat.campaign.cli_common import resolve_dry_run
from acrobat.campaign.torque_probe import (
    DEFAULT_HOLD_S,
    DEFAULT_IQ_CONTROL,
    DEFAULT_SAMPLE_HZ,
    run_torque_probe,
    validate_torque_probe_args,
)
from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, SafetyError
from acrobat.safety import OPERATOR_LIVE_CONFIRM


def _prompt_confirm() -> str:
    return input(
        f"Type {OPERATOR_LIVE_CONFIRM} to enable 0x88 and send one tiny 0xA1 "
        "(rotor FREE, 24 V / 2 A, e-stop ready): "
    ).strip()


def main(
    argv: Sequence[str] | None = None,
    *,
    confirm_fn: Callable[[], str] | None = None,
) -> int:
    parser = build_parser(
        "BENCH-ONLY empirical 0xA1 (iqControl) probe on MS12025 V3. "
        "Default dry-run. Live requires --confirm-live, --confirm-torque-probe, "
        "and typing CONFIRM. Rotor must be FREE. current_raw is not Nm. "
        "Campaign CLIs never send 0xA1. Never 0xA8/0xA0/0xA2/0xA4/0x280."
    )
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="Required to open SocketCAN. Default is dry-run.",
    )
    parser.add_argument(
        "--confirm-torque-probe",
        action="store_true",
        help="Second live gate: send one tiny 0xA1 after 0x88. Campaign tools never do this.",
    )
    parser.add_argument(
        "--iq-control",
        type=int,
        default=DEFAULT_IQ_CONTROL,
        help=f"Signed iqControl LSB (default {DEFAULT_IQ_CONTROL}, nonzero, |iq|<=1024).",
    )
    parser.add_argument(
        "--hold-s",
        type=float,
        default=DEFAULT_HOLD_S,
        help=f"Hold time after 0xA1 before 0x81 (default {DEFAULT_HOLD_S:g} s, 0.5–3).",
    )
    parser.add_argument(
        "--sample-hz",
        type=float,
        default=DEFAULT_SAMPLE_HZ,
        help=f"0x9C/0x92 sample rate during hold (default {DEFAULT_SAMPLE_HZ:g} Hz).",
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    dry_run = resolve_dry_run(args)
    try:
        if args.config is None:
            raise SafetyError("--config PATH is required. No CAN bus was opened.")
        iq_control, hold_s, sample_hz = validate_torque_probe_args(
            iq_control=args.iq_control,
            hold_s=args.hold_s,
            sample_hz=args.sample_hz,
        )
        if (not dry_run) and not bool(args.confirm_torque_probe):
            raise SafetyError(
                "Live torque probe requires --confirm-live and --confirm-torque-probe. "
                "No CAN bus was opened."
            )
        config = load_cli_config(args)
    except (AcrobatError, SafetyError, ValueError) as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2

    if not dry_run:
        typed = (confirm_fn or _prompt_confirm)()
        if typed != OPERATOR_LIVE_CONFIRM:
            print(
                f"Refusing torque probe: typed {typed!r}, expected {OPERATOR_LIVE_CONFIRM!r}. "
                "No CAN bus was opened and no frames were sent.",
                file=sys.stderr,
            )
            return 2

    return run_torque_probe(
        config,
        iq_control=iq_control,
        hold_s=hold_s,
        sample_hz=sample_hz,
        dry_run=dry_run,
    )


if __name__ == "__main__":
    sys.exit(main())
