#!/usr/bin/env bash
# Bring up SocketCAN can0 at 1 Mbit/s. Does not talk to the motor.
# Requires root. Crystal/overlay setup belongs in /boot/firmware/config.txt.
set -euo pipefail

IFACE="${1:-can0}"
BITRATE="${2:-1000000}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root: sudo bash scripts/bringup_can0.sh" >&2
  exit 1
fi

ip link set "$IFACE" down || true
ip link set "$IFACE" type can bitrate "$BITRATE"
ip link set "$IFACE" up
ip -details -statistics link show "$IFACE"
