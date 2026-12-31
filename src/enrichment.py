import ipaddress
import re
import subprocess
import logging

from manuf import manuf
from concurrent.futures import ThreadPoolExecutor
from config import CONFIG
from discovery import resolve_hostname


logger = logging.getLogger(__name__)

vendor_parser = manuf.MacParser()


def is_locally_administered(mac):
    if not mac:
        return False

    try:
        first_octet = int(mac.split(":")[0], 16)
        return bool(first_octet & 0x02)

    except ValueError:
        return False


def get_manufacturer(mac):
    if not mac:
        return None

    if is_locally_administered(mac):
        return None

    return (vendor_parser.get_manuf_long(mac) or vendor_parser.get_manuf(mac))


def get_local_mac(local_ip):
    try:
        validated_ip = str(ipaddress.IPv4Address(local_ip))
    except (ipaddress.AddressValueError, ValueError):
        logger.warning("Rejected invalid local IPv4 address for MAC lookup.")
        return None

    command = (
        f"Get-NetIPAddress -AddressFamily IPv4 -IPAddress '{validated_ip}' "
        "| ForEach-Object { "
        "Get-NetAdapter -InterfaceIndex $_.InterfaceIndex "
        "} | Select-Object -First 1 -ExpandProperty MacAddress"
    )

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=10,
            check=True
        )

        mac = result.stdout.strip()

        if re.fullmatch(
            r"(?:[0-9a-fA-F]{2}-){5}[0-9a-fA-F]{2}",
            mac
        ):
            return mac.replace("-", ":").lower()

    except (subprocess.SubprocessError, OSError):
        logger.warning("Unable to retrieve local MAC address.")

    return None


def enrich_devices(devices, local_ip):
    local_mac = get_local_mac(local_ip)

    for device in devices:
        device.is_local = device.ip == local_ip

        if device.is_local and local_mac:
            device.mac = local_mac

        device.locally_administered = (
            is_locally_administered(device.mac)
        )

        device.manufacturer = get_manufacturer(
            device.mac
        )

    return devices

def lookup_hostname(ip):
    return resolve_hostname(ip)


def enrich_hostnames(devices, max_workers=CONFIG.discovery.hostname_workers):
    with ThreadPoolExecutor(
        max_workers=max_workers
    ) as executor:

        hostnames = executor.map(
            lookup_hostname,
            [device.ip for device in devices]
        )

        for device, hostname in zip(devices, hostnames):
            device.hostname = hostname

    return devices
