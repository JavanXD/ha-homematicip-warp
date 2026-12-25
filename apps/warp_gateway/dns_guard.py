"""Fail-closed validation of Cloudflare One Client DNS configuration."""
from __future__ import annotations

import ipaddress
from pathlib import Path

WARP_DNS_SERVERS = frozenset(
    {
        ipaddress.ip_address("127.0.2.2"),
        ipaddress.ip_address("127.0.2.3"),
        ipaddress.ip_address("fd01:db8:1111::2"),
        ipaddress.ip_address("fd01:db8:1111::3"),
    }
)


def validate_nameservers(content: str) -> tuple[bool, str]:
    """Accept only Cloudflare One Client's documented local DNS proxies."""
    nameservers = []
    for raw_line in content.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        fields = line.split()
        if fields[0].lower() != "nameserver":
            continue
        if len(fields) != 2:
            return False, "Malformed nameserver entry"
        try:
            nameservers.append(ipaddress.ip_address(fields[1]))
        except ValueError:
            return False, "Invalid nameserver address"

    if not nameservers:
        return False, "No DNS nameservers are configured"
    if any(server not in WARP_DNS_SERVERS for server in nameservers):
        return False, "A non-WARP DNS resolver is configured"
    return True, "Only Cloudflare WARP local DNS resolvers are configured"


def main() -> int:
    try:
        content = Path("/etc/resolv.conf").read_text(encoding="utf-8")
    except OSError:
        print("DNS guard: cannot read /etc/resolv.conf")
        return 1
    valid, message = validate_nameservers(content)
    if not valid:
        print(f"DNS guard: {message}")
        return 1
    print(f"DNS guard: {message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
