import subprocess
from ipaddress import IPv4Address, IPv4Network


class CollectionUnavailable(RuntimeError):
    """An expected network precondition is temporarily unavailable."""


def get_network_config():
    result = subprocess.run(
        ["ipconfig"], capture_output=True, text=True, check=True, timeout=10
    )
    lines = result.stdout.splitlines()
    adapters = []
    current_adapter = {}
    gateway_indent = None
    for line in lines:
        field, separator, value = line.strip().partition(":")
        indent = len(line) - len(line.lstrip())
        if gateway_indent is not None:
            if field and indent > gateway_indent:
                try:
                    current_adapter["default gateway"] = str(IPv4Address(line.strip()))
                except ValueError:
                    continue
                gateway_indent = None
                continue
            gateway_indent = None

        if "adapter " in field and separator and not value:
            if current_adapter:
                adapters.append(current_adapter)
            current_adapter = {"name": line.strip()}
        elif current_adapter and separator:
            value = value.strip()
            if field.startswith("IPv4 Address"):
                current_adapter["ip"] = value.removesuffix("(Preferred)").strip()
            elif field.startswith("Subnet Mask"):
                current_adapter["subnet mask"] = value
            elif field.startswith("Default Gateway"):
                try:
                    current_adapter["default gateway"] = str(IPv4Address(value))
                except ValueError:
                    current_adapter["default gateway"] = ""
                    gateway_indent = indent
    if current_adapter:
        adapters.append(current_adapter)
    return adapters

def get_active_adapter():
    adapters = get_network_config()
    for adapter in adapters:
        mask = adapter.get("subnet mask", "")
        try:
            network = IPv4Network((adapter.get("ip", ""), mask), strict=False)
            IPv4Address(adapter.get("default gateway", ""))
        except ValueError:
            continue
        if mask == str(network.netmask):
            return adapter
    return None
