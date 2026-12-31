import subprocess
import socket
import re
from ipaddress import IPv4Address

from device import Device


def get_arp_table(local_ip):
    result = subprocess.run(
        ["arp", "-a"],
        capture_output=True,
        text=True,
        check=True,
        timeout=10
    )

    arp_table = {}
    current_interface = None

    for line in result.stdout.splitlines():
        line = line.strip()

        if line.startswith("Interface:"):
            fields = line.removeprefix("Interface:").split(maxsplit=1)
            current_interface = fields[0] if fields else None
            continue

        if current_interface != local_ip:
            continue

        parts = line.split()

        if len(parts) != 3:
            continue

        ip, mac, entry_type = parts

        if entry_type.lower() != "dynamic":
            continue

        if not re.fullmatch(
            r"(?:[0-9a-fA-F]{2}-){5}[0-9a-fA-F]{2}",
            mac
        ):
            continue

        try:
            address = str(IPv4Address(ip))
        except ValueError:
            continue
        arp_table[address] = mac.replace("-", ":").lower()

    return arp_table


def resolve_hostname(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except OSError:
        return None


def discover_devices(
    scan_results,
    local_ip,
    resolve_names=False
):
    arp_table = get_arp_table(local_ip)

    ping_results = {
        result.ip: result
        for result in scan_results
    }

    responsive_ips = {
        result.ip
        for result in scan_results
        if result.responsive
    }

    all_ips = responsive_ips | set(arp_table)
    devices = []

    for ip in sorted(
        all_ips,
        key=lambda ip: tuple(map(int, ip.split(".")))
    ):
        ping = ping_results.get(ip)

        device = Device(
            ip=ip,
            mac=arp_table.get(ip),
            hostname=(
                resolve_hostname(ip)
                if resolve_names else None
            ),
            icmp_responsive=(
                ping.responsive if ping else False
            ),
            arp_observed=ip in arp_table,
            latency_ms=(
                ping.latency_ms if ping else None
            )
        )

        devices.append(device)

    return devices
