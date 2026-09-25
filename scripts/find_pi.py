#!/usr/bin/env python3
"""Find the Acrobat Pi on the LAN (by MAC) and update ~/.ssh/config.

DHCP can hand the Pi a new address after reboot. Router reservation is
optional — this script rediscovers by Ethernet/Wi‑Fi MAC and rewrites the
HostName under your SSH Host alias (default: `pi`).

Examples (run on your Mac):
  python3 scripts/find_pi.py
  python3 scripts/find_pi.py --ssh
  python3 scripts/find_pi.py --mac dc:a6:32:bf:4c:e1 --host pi

Preferred long-term fix (on the Pi, once connected): set a static IPv4 —
see --print-static-hint.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import ipaddress
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

# Last known Pi 4 MAC on this bench (Raspberry Pi Foundation OUI dc:a6:32).
DEFAULT_MAC = "dc:a6:32:bf:4c:e1"
DEFAULT_HOST = "pi"
DEFAULT_USER = "acrobat"
DEFAULT_SSH_CONFIG = Path.home() / ".ssh" / "config"


def norm_mac(mac: str) -> str:
    hexdigits = re.sub(r"[^0-9A-Fa-f]", "", mac)
    if len(hexdigits) != 12:
        raise ValueError(f"bad MAC: {mac!r}")
    return ":".join(hexdigits[i : i + 2].lower() for i in range(0, 12, 2))


def run(cmd: list[str], timeout: float = 30.0) -> str:
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return ""
    except subprocess.TimeoutExpired:
        return ""
    return r.stdout + r.stderr


def local_ipv4_and_prefix() -> tuple[str, int]:
    """Best-effort: primary interface IPv4 + prefix (Mac/Linux)."""
    # Prefer en0 / eth0 style from ifconfig / ip
    out = run(["ifconfig"]) or run(["ip", "-4", "-o", "addr", "show"])
    candidates: list[tuple[str, int]] = []

    # Darwin ifconfig: inet 10.100.20.105 netmask 0xfffffe00
    for m in re.finditer(
        r"inet\s+(\d+\.\d+\.\d+\.\d+)\s+netmask\s+(0x[0-9a-fA-F]+|\d+\.\d+\.\d+\.\d+)",
        out,
    ):
        ip, mask = m.group(1), m.group(2)
        if ip.startswith("127."):
            continue
        if mask.startswith("0x"):
            bits = bin(int(mask, 16)).count("1")
        else:
            bits = ipaddress.IPv4Network(f"0.0.0.0/{mask}").prefixlen
        candidates.append((ip, bits))

    # Linux: inet 10.100.20.105/23
    for m in re.finditer(r"inet\s+(\d+\.\d+\.\d+\.\d+)/(\d+)", out):
        ip, bits = m.group(1), int(m.group(2))
        if not ip.startswith("127."):
            candidates.append((ip, bits))

    if not candidates:
        # Fallback: UDP connect trick for default-route source IP; assume /24
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        finally:
            s.close()
        if ip.startswith("127."):
            raise SystemExit("Could not detect LAN IPv4; are you on Wi‑Fi/Ethernet?")
        return ip, 24

    # Prefer 10.x / 192.168 / 172.16-31
    def score(item: tuple[str, int]) -> int:
        ip = item[0]
        if ip.startswith("10."):
            return 3
        if ip.startswith("192.168."):
            return 2
        if ip.startswith("172."):
            return 1
        return 0

    candidates.sort(key=score, reverse=True)
    return candidates[0]


def subnet_hosts(ip: str, prefix: int) -> list[str]:
    net = ipaddress.IPv4Network(f"{ip}/{prefix}", strict=False)
    # Cap huge scans (e.g. /16) to the /24 containing us, else too slow
    if net.num_addresses > 512:
        net = ipaddress.IPv4Network(f"{ip}/24", strict=False)
        print(f"note: large prefix /{prefix}; scanning only {net}", file=sys.stderr)
    return [str(h) for h in net.hosts() if str(h) != ip]


def ping_one(ip: str, wait_ms: int = 200) -> None:
    # macOS: -W is milliseconds; Linux: -W is seconds — use -c 1 and short timeout
    if sys.platform == "darwin":
        subprocess.run(
            ["ping", "-c", "1", "-W", str(wait_ms), ip],
            capture_output=True,
            check=False,
        )
    else:
        subprocess.run(
            ["ping", "-c", "1", "-W", "1", ip],
            capture_output=True,
            check=False,
        )


def sweep(hosts: list[str], workers: int = 64) -> None:
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(ping_one, hosts))


def arp_table() -> dict[str, str]:
    """Return {normalized_mac: ipv4} from ARP / neighbor tables.

    Prefer `arp -an` on macOS — `arp -a` does reverse DNS and can hang for minutes.
    """
    if sys.platform == "darwin":
        out = run(["arp", "-an"], timeout=10.0)
    else:
        out = run(["arp", "-an"], timeout=10.0) or run(["arp", "-a"], timeout=10.0)
    out = out or run(["ip", "neigh"], timeout=10.0)
    mapping: dict[str, str] = {}
    # ? (10.100.20.47) at dc:a6:32:bf:4c:e1 on en0
    for m in re.finditer(
        r"\((\d+\.\d+\.\d+\.\d+)\)\s+at\s+([0-9a-fA-F:]{11,17}|[0-9a-fA-F.]{14})",
        out,
    ):
        ip, mac = m.group(1), m.group(2)
        if "incomplete" in mac.lower():
            continue
        try:
            mapping[norm_mac(mac)] = ip
        except ValueError:
            continue
    # Linux: 10.100.20.47 dev eth0 lladdr dc:a6:32:bf:4c:e1 REACHABLE
    for m in re.finditer(
        r"(\d+\.\d+\.\d+\.\d+)\s+.*\slladdr\s+([0-9a-fA-F:]{11,17})",
        out,
    ):
        try:
            mapping[norm_mac(m.group(2))] = m.group(1)
        except ValueError:
            continue
    return mapping


def try_mdns(names: list[str]) -> str | None:
    for name in names:
        try:
            infos = socket.getaddrinfo(name, 22, type=socket.SOCK_STREAM)
        except socket.gaierror:
            continue
        for info in infos:
            ip = info[4][0]
            if ":" in ip:
                continue
            if probe_ssh(ip):
                return ip
    return None


def probe_ssh(ip: str, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((ip, 22), timeout=timeout):
            return True
    except OSError:
        return False


def update_ssh_config(
    path: Path,
    host_alias: str,
    hostname: str,
    user: str,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text() if path.is_file() else ""

    # Match Host block that lists our alias (possibly among others)
    block_re = re.compile(
        rf"(?im)^Host[ \t]+([^\n]*\b{re.escape(host_alias)}\b[^\n]*)\n"
        rf"((?:[ \t]+[^\n]*\n)*)"
    )
    m = block_re.search(text)
    if m:
        header, body = m.group(1), m.group(2)
        if re.search(r"(?im)^[ \t]*HostName[ \t]+", body):
            body = re.sub(
                r"(?im)^([ \t]*HostName[ \t]+)\S+",
                rf"\g<1>{hostname}",
                body,
                count=1,
            )
        else:
            body = f"    HostName {hostname}\n" + body
        if not re.search(r"(?im)^[ \t]*User[ \t]+", body):
            body = f"    User {user}\n" + body
        new_block = f"Host {header}\n{body}"
        text = text[: m.start()] + new_block + text[m.end() :]
    else:
        block = (
            f"Host {host_alias}\n"
            f"    HostName {hostname}\n"
            f"    User {user}\n"
            f"    ServerAliveInterval 60\n"
            f"    ServerAliveCountMax 3\n"
        )
        text = (text.rstrip() + "\n\n" + block + "\n") if text.strip() else block

    path.write_text(text)
    # Ensure sane perms if we created the file
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def print_static_hint(preferred_ip: str = "10.100.20.53") -> None:
    print(
        f"""
# Static IPv4 on the Pi (Raspberry Pi OS Bookworm+ / NetworkManager)
# Run ONCE over SSH after find_pi works. Pick an unused address in your subnet.
# Check your Mac: ifconfig en0 | grep inet   → use same prefix (often /23 here).

nmcli -t -f NAME,DEVICE,TYPE con show --active
# Then (replace connection name if needed, e.g. "Wired connection 1" or "preconfigured"):

sudo nmcli con modify "preconfigured" \\
  ipv4.method manual \\
  ipv4.addresses {preferred_ip}/23 \\
  ipv4.gateway 10.100.20.1 \\
  ipv4.dns "10.100.20.1 8.8.8.8"

sudo nmcli con up "preconfigured"

# Verify:
hostname -I
ip route

# Then on your Mac:
python3 scripts/find_pi.py --mac {DEFAULT_MAC}   # should still find it
# or set HostName to the static IP permanently:
#   HostName {preferred_ip}
""".strip()
    )


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mac", default=DEFAULT_MAC, help=f"Pi MAC (default {DEFAULT_MAC})")
    p.add_argument("--host", default=DEFAULT_HOST, help=f"SSH Host alias (default {DEFAULT_HOST})")
    p.add_argument("--user", default=DEFAULT_USER, help=f"SSH user (default {DEFAULT_USER})")
    p.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_SSH_CONFIG,
        help=f"ssh config path (default {DEFAULT_SSH_CONFIG})",
    )
    p.add_argument("--mdns", nargs="*", default=["acrobat.local", "raspberrypi.local"],
                   help="mDNS names to try first")
    p.add_argument("--no-update", action="store_true", help="Print IP only; do not edit ssh config")
    p.add_argument("--ssh", action="store_true", help="Exec ssh to the Host alias after update")
    p.add_argument("--print-static-hint", action="store_true", help="Print nmcli static-IP recipe and exit")
    p.add_argument("--workers", type=int, default=64)
    args = p.parse_args()

    if args.print_static_hint:
        print_static_hint()
        return 0

    mac = norm_mac(args.mac)
    print(f"looking for MAC {mac}")

    ip: str | None = None

    # 1) mDNS (fast if Avahi hostname is set on the Pi)
    if args.mdns:
        print(f"trying mDNS: {', '.join(args.mdns)}")
        ip = try_mdns(args.mdns)
        if ip:
            print(f"found via mDNS: {ip}")

    # 2) ARP after ping sweep of local subnet
    if ip is None:
        my_ip, prefix = local_ipv4_and_prefix()
        hosts = subnet_hosts(my_ip, prefix)
        print(f"local {my_ip}/{prefix}; ping-sweep {len(hosts)} hosts…")
        t0 = time.time()
        sweep(hosts, workers=args.workers)
        print(f"sweep done in {time.time() - t0:.1f}s; reading ARP…")
        table = arp_table()
        ip = table.get(mac)
        if ip:
            print(f"found via ARP: {ip}")
        else:
            # Partial OUI match tip
            oui = mac[:8]
            near = {m: a for m, a in table.items() if m.startswith(oui)}
            if near:
                print("no exact MAC; other Raspberry-ish MACs seen:", file=sys.stderr)
                for m, a in sorted(near.items()):
                    print(f"  {m} → {a}", file=sys.stderr)
            print(
                f"Pi MAC {mac} not on this LAN.\n"
                "Check power/Ethernet/Wi‑Fi, then retry.\n"
                "Or set a static IP once you can connect: "
                "python3 scripts/find_pi.py --print-static-hint",
                file=sys.stderr,
            )
            return 1

    if not probe_ssh(ip):
        print(f"warning: {ip} is up in ARP but TCP/22 not open yet (still booting?)", file=sys.stderr)

    if args.no_update:
        print(ip)
        return 0

    update_ssh_config(args.config, args.host, ip, args.user)
    print(f"updated {args.config}: Host {args.host} → HostName {ip} (User {args.user})")
    print(f"connect with:  ssh {args.host}")

    if args.ssh:
        os.execvp("ssh", ["ssh", args.host])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
