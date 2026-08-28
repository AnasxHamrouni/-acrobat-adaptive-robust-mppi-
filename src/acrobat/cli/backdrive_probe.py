"""Powered zero-torque backdrive probe (0xA1 iq=0). Default dry-run."""

from __future__ import annotations

import sys
from typing import Callable, Sequence

from acrobat.campaign.backdrive_probe import (
    DEFAULT_DURATION_S,
    DEFAULT_IQ_CONTROL,
    DEFAULT_SAMPLE_HZ,
    DEFAULT_TORQUE_REFRESH_HZ,
    run_backdrive_probe,
    validate_backdrive_probe_args,
)
from acrobat.campaign.cli_common import resolve_dry_run
from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, SafetyError
from acrobat.safety import OPERATOR_LIVE_CONFIRM


def _prompt_confirm() -> str:
    return input(
        f"Type {OPERATOR_LIVE_CONFIRM} to enable 0x88 and enter 0xA1 iqControl=0 "
        "for manual backdrive (rotor FREE, 24 V / 2 A, e-stop ready): "
    ).strip()


def main(
    argv: Sequence[str] | None = None,
    *,
    confirm_fn: Callable[[], str] | None = None,
) -> int:
    parser = build_parser(
        "BENCH-ONLY powered backdrive test: 0x88 + periodic 0xA1 iqControl=0. "
        "Default dry-run. Live requires --confirm-live, --confirm-backdrive-probe, "
        "and typing CONFIRM. Manually backdrive the FREE rotor during the window. "
        "Models MPPI zero-torque state. Never 0xA8/0xA0/0xA2/0xA4/0x280."
    )
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="Required to open SocketCAN. Default is dry-run.",
    )
    parser.add_argument(
        "--confirm-backdrive-probe",
        action="store_true",
        help="Second live gate: enter powered zero-torque mode for manual backdrive.",
    )
    parser.add_argument(
        "--iq-control",
        type=int,
        default=DEFAULT_IQ_CONTROL,
        help="iqControl LSB during window (default 0; optional |iq|<=4 near-zero).",
    )
    parser.add_argument(
        "--duration-s",
        type=float,
        default=DEFAULT_DURATION_S,
        help=f"Manual backdrive window in [{10}, {60}] s (default {DEFAULT_DURATION_S:g}).",
    )
    parser.add_argument(
        "--sample-hz",
        type=float,
        default=DEFAULT_SAMPLE_HZ,
        help=f"0x9C/0x92 sample rate (default {DEFAULT_SAMPLE_HZ:g} Hz, max 10).",
    )
    parser.add_argument(
        "--torque-refresh-hz",
        type=float,
        default=DEFAULT_TORQUE_REFRESH_HZ,
        help=(
            f"0xA1 refresh rate (default {DEFAULT_TORQUE_REFRESH_HZ:g} Hz, max 20). "
            "Each refresh waits for a reply before reads."
        ),
    )
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    dry_run = resolve_dry_run(args)
    try:
        if args.config is None:
            raise SafetyError("--config PATH is required. No CAN bus was opened.")
        iq_control, duration_s, sample_hz, torque_refresh_hz = validate_backdrive_probe_args(
            iq_control=args.iq_control,
            duration_s=args.duration_s,
            sample_hz=args.sample_hz,
            torque_refresh_hz=args.torque_refresh_hz,
        )
        if (not dry_run) and not bool(args.confirm_backdrive_probe):
            raise SafetyError(
                "Live backdrive probe requires --confirm-live and "
                "--confirm-backdrive-probe. No CAN bus was opened."
            )
        config = load_cli_config(args)
    except (AcrobatError, SafetyError, ValueError) as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2

    if not dry_run:
        typed = (confirm_fn or _prompt_confirm)()
        if typed != OPERATOR_LIVE_CONFIRM:
            print(
                f"Refusing backdrive probe: typed {typed!r}, "
                f"expected {OPERATOR_LIVE_CONFIRM!r}. "
                "No CAN bus was opened and no frames were sent.",
                file=sys.stderr,
            )
            return 2

    return run_backdrive_probe(
        config,
        iq_control=iq_control,
        duration_s=duration_s,
        sample_hz=sample_hz,
        torque_refresh_hz=torque_refresh_hz,
        dry_run=dry_run,
    )


if __name__ == "__main__":
    sys.exit(main())
