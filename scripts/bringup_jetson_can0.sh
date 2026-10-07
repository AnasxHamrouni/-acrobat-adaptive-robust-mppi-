#!/usr/bin/env bash
# Classical CAN at 1 Mbit/s on the AVerMedia NX215 native controller (mttcan).
# The motor is not CAN FD and is not 500 kbit/s. Do not copy the carrier
# manual's example: that one sets "fd on" and bitrate 500000.
# Does not transmit. Requires root. See docs/bench-wiring.md.
set -euo pipefail

IFACE="${1:-can0}"
BITRATE="${2:-1000000}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root: sudo bash scripts/bringup_jetson_can0.sh" >&2
  exit 1
fi

modprobe can
modprobe can-raw
modprobe mttcan
ip link set "$IFACE" down || true
ip link set "$IFACE" type can bitrate "$BITRATE" restart-ms 100
ip link set "$IFACE" up
ip -details -statistics link show "$IFACE"
