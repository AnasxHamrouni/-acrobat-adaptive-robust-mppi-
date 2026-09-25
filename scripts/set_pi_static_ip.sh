#!/usr/bin/env bash
# Set a static IPv4 on the Pi (NetworkManager). Run ON the Pi as acrobat (uses sudo).
#
# Usage:
#   bash scripts/set_pi_static_ip.sh              # default 10.100.20.53/23
#   bash scripts/set_pi_static_ip.sh 10.100.20.53/23
#   bash scripts/set_pi_static_ip.sh 10.100.20.53/23 10.100.20.1
#
set -euo pipefail

ADDR="${1:-10.100.20.53/23}"
GW_ARG="${2:-}"

if [[ "$(id -u)" -eq 0 ]]; then
  SUDO=()
else
  SUDO=(sudo)
fi

if ! command -v nmcli >/dev/null; then
  echo "nmcli not found — this script expects NetworkManager (Pi OS Bookworm+)." >&2
  exit 1
fi

# Active NM connection on a real NIC (skip lo)
CON="$(nmcli -t -f NAME,DEVICE,TYPE con show --active \
  | awk -F: '$2 != "" && $2 != "lo" && $3 ~ /ethernet|wifi|802-3|802-11/ {print $1; exit}')"
if [[ -z "${CON}" ]]; then
  echo "No active ethernet/wifi NM connection. Active:" >&2
  nmcli -t -f NAME,DEVICE,TYPE,STATE con show --active >&2 || true
  exit 1
fi

DEV="$(nmcli -t -f CONNECTION,DEVICE device status \
  | awk -F: -v c="$CON" '$1 == c {print $2; exit}')"

# Gateway: arg, else current default route
if [[ -n "${GW_ARG}" ]]; then
  GW="${GW_ARG}"
else
  GW="$(ip -4 route show default | awk '{print $3; exit}')"
fi
if [[ -z "${GW}" ]]; then
  echo "No default gateway found; pass it explicitly:" >&2
  echo "  $0 ${ADDR} 10.100.20.1" >&2
  exit 1
fi

DNS="${GW} 8.8.8.8"

echo "connection: ${CON}"
echo "device:     ${DEV:-?}"
echo "address:    ${ADDR}"
echo "gateway:    ${GW}"
echo "dns:        ${DNS}"
echo

"${SUDO[@]}" nmcli con modify "${CON}" \
  ipv4.method manual \
  ipv4.addresses "${ADDR}" \
  ipv4.gateway "${GW}" \
  ipv4.dns "${DNS}" \
  ipv4.ignore-auto-dns yes

"${SUDO[@]}" nmcli con up "${CON}"

echo
echo "--- after ---"
hostname -I || true
ip -4 route | head -5 || true
nmcli -t -f IP4.ADDRESS,IP4.GATEWAY,IP4.DNS con show "${CON}" || true
echo
echo "On your Mac:  python3 scripts/find_pi.py && ssh pi"
echo "Expected HostName: ${ADDR%%/*}"
