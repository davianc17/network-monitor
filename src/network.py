def _parse_ipv4_octets(address):
    if not isinstance(address, str):
        raise ValueError(f"Invalid IPv4 address: {address!r}")
    parts = address.split(".")
    if len(parts) != 4:
        raise ValueError(f"Invalid IPv4 address: {address!r}")
    octets = []
    for part in parts:
        if not part.isascii() or not part.isdigit():
            raise ValueError(f"Invalid IPv4 address: {address!r}")
        octet = int(part)
        if not 0 <= octet <= 255:
            raise ValueError(f"Invalid IPv4 octet {octet} in {address!r}")
        octets.append(octet)
    return octets


def calculate_network_address(ip, mask):
    ip_octets = _parse_ipv4_octets(ip)
    mask_octets = _parse_ipv4_octets(mask)
    return ".".join(str(ip_octets[i] & mask_octets[i]) for i in range(4))


def calculate_broadcast_address(ip, mask):
    network_octets = _parse_ipv4_octets(calculate_network_address(ip, mask))
    mask_octets = _parse_ipv4_octets(mask)
    return ".".join(str(network_octets[i] | (mask_octets[i] ^ 255)) for i in range(4))


def ip_to_int(ip):
    octets = _parse_ipv4_octets(ip)
    result = 0
    for i in range(4):
        result |= octets[i] << (24 - 8 * i)
    return result


def int_to_ip(number):
    if isinstance(number, bool) or not isinstance(number, int) or not 0 <= number <= 0xFFFFFFFF:
        raise ValueError(f"IPv4 integer out of range: {number!r}")
    return ".".join(str((number >> (24 - 8 * i)) & 255) for i in range(4))


def generate_host_addresses(ip, mask):
    network_address = ip_to_int(calculate_network_address(ip, mask))
    broadcast_address = ip_to_int(calculate_broadcast_address(ip, mask))
    return [int_to_ip(i) for i in range(network_address + 1, broadcast_address)]
