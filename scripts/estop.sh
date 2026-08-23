#!/usr/bin/env bash
# Last-resort motor stop when the Python environment is unavailable.
# Matches this bench: SocketCAN can0, LK node 1, command ID 0x141, stop 0x81.
# Prefer `acrobat-estop` so the CAN ID comes from YAML instead of this script.
set -euo pipefail

IFACE="${1:-can0}"

if ! command -v cansend >/dev/null 2>&1; then
  echo "cansend not found. Install can-utils, or run: acrobat-estop" >&2
  exit 1
fi

cansend "$IFACE" 141#8100000000000000
echo "Sent stop 0x81 on ${IFACE} id 0x141 (host command ID for node 1)"
