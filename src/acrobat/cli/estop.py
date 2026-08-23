"""Emergency stop: send motor stop 0x81. Never enables the motor."""

from __future__ import annotations

import sys
from typing import Sequence

from acrobat.cli import build_parser, configure_logging, load_cli_config
from acrobat.exceptions import AcrobatError
from acrobat.motor import MotorCAN
from acrobat.protocol import CMD_STOP, payload_hex, build_stop


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser("Send LK motor stop 0x81 immediately. No enable, no motion.")
    args = parser.parse_args(argv)
    configure_logging(args.verbose)

    try:
        config = load_cli_config(args)
    except AcrobatError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    payload = build_stop()
    print(
        f"Sending STOP 0x{CMD_STOP:02X} to command ID 0x{config.motor.command_id:03X} "
        f"on {config.can.channel} ({payload_hex(payload)})"
    )
    if args.dry_run:
        print("Dry-run: no frame transmitted. Do not use --dry-run in an emergency.")
        return 0

    # send_stop_on_exit would send 0x81 twice; that is harmless. Keep it on.
    try:
        with MotorCAN(config, armed=False, dry_run=False) as motor:
            motor.stop()
    except AcrobatError as exc:
        print(f"E-stop send failed: {exc}", file=sys.stderr)
        print("Fallback: cansend can0 141#8100000000000000", file=sys.stderr)
        print("Or: bash scripts/estop.sh", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted during e-stop send.", file=sys.stderr)
        return 130

    print("Stop command sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
