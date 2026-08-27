"""Parameterized extended pre-mount motor benchmark (internal motor angle)."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.campaign.cli_common import parse_csv_floats, resolve_dry_run
from acrobat.campaign.extended import (
    ALLOWED_TX,
    DEFAULT_ENDURANCE_CYCLES,
    DEFAULT_MULTI_REV_REVOLUTIONS,
    EXTENDED_ENDURANCE_CYCLE_THRESHOLD,
    MODE_TEST_TYPE,
    MODES,
    MULTI_REV_CONFIRM_THRESHOLD,
    build_mode_plans,
    dry_run_speed_ceiling,
    dry_run_travel_ceiling,
    print_operator_plan,
    require_positive_finite,
    require_positive_int,
)
from acrobat.campaign.session import run_campaign
from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError, SafetyError
from acrobat.safety import campaign_hard_speed_cap


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser(
        "BENCH-ONLY extended pre-mount motor benchmark. Default dry-run. "
        "Live requires --confirm-live and --confirm-extended-motor-benchmark. "
        "INTERNAL MOTOR ANGLE ONLY (0x92). Verified TX: 0x92, 0xA8, 0x81. "
        "0x81 is stop, not active hold or braking."
    )
    parser.add_argument("--mode", required=True, choices=MODES)
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="Required to open CAN and transmit. Default is dry-run.",
    )
    parser.add_argument(
        "--confirm-extended-motor-benchmark",
        action="store_true",
        help="Second live gate for this higher-speed / longer-travel suite.",
    )
    parser.add_argument(
        "--confirm-extended-endurance",
        action="store_true",
        help="Required when --cycles exceeds 20 in moderate_endurance.",
    )
    parser.add_argument("--max-travel-deg", type=float, default=None)
    parser.add_argument("--max-speed-dps", type=float, default=None)
    parser.add_argument("--allow-large-travel", action="store_true")
    parser.add_argument("--allow-moderate-speed", action="store_true")
    parser.add_argument(
        "--allow-high-speed",
        action="store_true",
        help="Permit commanded speeds above 10 deg/s (hard cap 20 deg/s unless --allow-very-high-speed).",
    )
    parser.add_argument(
        "--allow-very-high-speed",
        action="store_true",
        help="Permit commanded speeds above 20 deg/s (hard cap 50 deg/s unless --allow-extreme-speed). Requires --allow-high-speed.",
    )
    parser.add_argument(
        "--allow-extreme-speed",
        action="store_true",
        help="Permit commanded speeds above 50 deg/s (hard cap 120 deg/s). Requires --allow-very-high-speed.",
    )
    parser.add_argument("--allow-mid-motion-stop", action="store_true")
    parser.add_argument("--allow-endurance", action="store_true")
    parser.add_argument("--travels-deg", default=None)
    parser.add_argument("--speeds-dps", default=None)
    parser.add_argument("--steps-deg", default=None)
    parser.add_argument("--stop-fractions", default=None)
    parser.add_argument("--cycles", type=int, default=None)
    parser.add_argument(
        "--revolutions",
        type=int,
        default=None,
        help="Full internal-angle revolutions per direction for multi_revolution_reversal (default 8, cap 20).",
    )
    parser.add_argument("--repetitions", type=int, default=None)
    parser.add_argument("--sample-hz", type=float, default=None)
    parser.add_argument("--settle-s", type=float, default=None)
    parser.add_argument("--post-stop-s", type=float, default=None)
    parser.add_argument("--inter-trial-s", type=float, default=None)
    parser.add_argument("--run-label", default=None)
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    dry_run = resolve_dry_run(args)
    try:
        if args.config is None:
            raise SafetyError("--config PATH is required")
        if (not dry_run) and not bool(args.confirm_extended_motor_benchmark):
            raise SafetyError(
                "Live extended motor benchmark requires --confirm-live and "
                "--confirm-extended-motor-benchmark. No CAN bus was opened."
            )
        if not dry_run:
            missing: list[str] = []
            if args.max_travel_deg is None:
                missing.append("--max-travel-deg")
            if args.max_speed_dps is None:
                missing.append("--max-speed-dps")
            if missing:
                raise SafetyError(
                    "Live extended motor benchmark requires "
                    + ", ".join(missing)
                    + ". No CAN bus was opened."
                )
            max_travel = require_positive_finite("--max-travel-deg", args.max_travel_deg)
            max_speed = require_positive_finite("--max-speed-dps", args.max_speed_dps)
        else:
            max_travel = dry_run_travel_ceiling(args.max_travel_deg)
            max_speed = dry_run_speed_ceiling(
                max_speed_dps=args.max_speed_dps,
                allow_high_speed=bool(args.allow_high_speed),
                allow_very_high_speed=bool(args.allow_very_high_speed),
                allow_extreme_speed=bool(args.allow_extreme_speed),
            )
        if bool(args.allow_very_high_speed) and not bool(args.allow_high_speed):
            raise SafetyError(
                "Speeds above 20 deg/s require --allow-high-speed and "
                "--allow-very-high-speed. No CAN bus was opened."
            )
        if bool(args.allow_extreme_speed) and not bool(args.allow_very_high_speed):
            raise SafetyError(
                "Speeds above 50 deg/s require --allow-high-speed, "
                "--allow-very-high-speed, and --allow-extreme-speed. "
                "No CAN bus was opened."
            )
        if args.mode == "stop_response" and not args.allow_mid_motion_stop:
            raise SafetyError("stop_response planning requires --allow-mid-motion-stop")
        if args.mode == "moderate_endurance" and not args.allow_endurance:
            raise SafetyError("moderate_endurance planning requires --allow-endurance")
        if args.mode == "multi_revolution_reversal" and not args.allow_endurance:
            raise SafetyError(
                "multi_revolution_reversal planning requires --allow-endurance"
            )
        n_cycles = args.cycles
        if n_cycles is not None:
            n_cycles = require_positive_int("--cycles", n_cycles)
        endurance_cycles = (
            n_cycles if n_cycles is not None else DEFAULT_ENDURANCE_CYCLES
        )
        if (
            args.mode == "moderate_endurance"
            and endurance_cycles > EXTENDED_ENDURANCE_CYCLE_THRESHOLD
            and not args.confirm_extended_endurance
        ):
            raise SafetyError(
                "moderate_endurance with --cycles > 20 requires "
                "--confirm-extended-endurance"
            )
        n_revolutions = args.revolutions
        if n_revolutions is not None:
            n_revolutions = require_positive_int("--revolutions", n_revolutions)
        multi_revs = (
            n_revolutions
            if n_revolutions is not None
            else DEFAULT_MULTI_REV_REVOLUTIONS
        )
        if (
            args.mode == "multi_revolution_reversal"
            and multi_revs > MULTI_REV_CONFIRM_THRESHOLD
            and not args.confirm_extended_endurance
        ):
            raise SafetyError(
                "multi_revolution_reversal with --revolutions > 8 requires "
                "--confirm-extended-endurance"
            )
        config = load_cli_config(args)
        hard = campaign_hard_speed_cap(
            allow_high_speed=bool(args.allow_high_speed),
            allow_very_high_speed=bool(args.allow_very_high_speed),
            allow_extreme_speed=bool(args.allow_extreme_speed),
        )
        if max_speed > hard + 1e-12:
            raise SafetyError(
                f"--max-speed-dps {max_speed} exceeds the campaign hard cap {hard} deg/s"
            )
        plans = build_mode_plans(
            args.mode,
            travels_deg=_optional_floats(args.travels_deg),
            speeds_dps=_optional_floats(args.speeds_dps),
            steps_deg=_optional_floats(args.steps_deg),
            cycles=n_cycles,
            revolutions=n_revolutions,
            repetitions=None if args.repetitions is None else require_positive_int("--repetitions", args.repetitions),
            sample_hz=args.sample_hz,
            settle_s=args.settle_s,
            post_stop_s=args.post_stop_s,
            inter_trial_s=args.inter_trial_s,
            stop_fractions=_optional_floats(args.stop_fractions),
            max_travel_deg=max_travel,
            max_speed_dps=max_speed,
            yaml_max_speed_dps=config.safety.max_speed_dps,
            yaml_min_speed_dps=config.safety.min_speed_dps,
            allow_large_travel=bool(args.allow_large_travel),
            allow_moderate_speed=bool(args.allow_moderate_speed),
            allow_high_speed=bool(args.allow_high_speed),
            allow_very_high_speed=bool(args.allow_very_high_speed),
            allow_extreme_speed=bool(args.allow_extreme_speed),
        )
        extra = {
            "mode": args.mode,
            "max_travel_deg": max_travel,
            "max_speed_dps": max_speed,
            "yaml_max_speed_dps": config.safety.max_speed_dps,
            "allow_large_travel": bool(args.allow_large_travel),
            "allow_moderate_speed": bool(args.allow_moderate_speed),
            "allow_high_speed": bool(args.allow_high_speed),
            "allow_very_high_speed": bool(args.allow_very_high_speed),
            "allow_extreme_speed": bool(args.allow_extreme_speed),
            "allow_mid_motion_stop": bool(args.allow_mid_motion_stop),
            "allow_endurance": bool(args.allow_endurance),
            "confirm_live": bool(args.confirm_live),
            "confirm_extended_motor_benchmark": bool(
                args.confirm_extended_motor_benchmark
            ),
            "confirm_extended_endurance": bool(args.confirm_extended_endurance),
            "run_label": args.run_label,
            "allowed_tx": list(ALLOWED_TX),
            "write_report_md": True,
            "measurement_scope": "INTERNAL MOTOR ANGLE ONLY",
            "stop_command_meaning": "0x81 is stop, not active hold or braking",
        }
        print_operator_plan(
            mode=args.mode,
            test_type=MODE_TEST_TYPE[args.mode],
            plans=plans,
            max_travel_deg=max_travel,
            max_speed_dps=max_speed,
            yaml_max_speed_dps=config.safety.max_speed_dps,
            yaml_channel=config.can.channel,
            yaml_bitrate=config.can.bitrate,
            yaml_timeout_s=config.can.timeout_s,
            yaml_receive_own_messages=bool(config.can.receive_own_messages),
            dry_run=dry_run,
        )
    except (AcrobatError, SafetyError, ValueError) as exc:
        print(f"Rejected: {exc}", file=sys.stderr)
        return 2
    return run_campaign(
        config,
        test_type=MODE_TEST_TYPE[args.mode],
        plans=plans,
        dry_run=dry_run,
        extra_metadata=extra,
        telemetry_loss_mode=True,
    )


def _optional_floats(text: str | None) -> list[float] | None:
    if text is None:
        return None
    return parse_csv_floats(text)


if __name__ == "__main__":
    sys.exit(main())
