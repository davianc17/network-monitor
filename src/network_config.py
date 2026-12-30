import subprocess


class CollectionUnavailable(RuntimeError):
    """An expected network precondition is temporarily unavailable."""


def get_network_config():
    result = subprocess.run(
        ["ipconfig"], capture_output=True, text=True, check=True, timeout=10
    )
    lines = result.stdout.splitlines()
    adapters = []
    current_adapter = {}
    for line in lines:
        if "adapter " in line and line.endswith(":"):
            if current_adapter:
                adapters.append(current_adapter)
            current_adapter = {}
            current_adapter["name"] = line.strip()
        if "IPv4 Address" in line:
            parts = line.split(":", 1)
            parts = parts[1].strip()
            current_adapter["ip"] = parts
        if "Subnet Mask" in line:
            parts = line.split(":", 1)
            parts = parts[1].strip()
            current_adapter["subnet mask"] = parts
        if "Default Gateway" in line:
            parts = line.split(":", 1)
            parts = parts[1].strip()
            current_adapter["default gateway"] = parts
    if current_adapter:
        adapters.append(current_adapter)
    return adapters

def get_active_adapter():
    adapters = get_network_config()
    for adapter in adapters:
        if adapter.get("ip") and adapter.get("subnet mask") and adapter.get("default gateway"):
            return adapter
    return None
