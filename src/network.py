def calculate_network_address(ip, mask):
    ip = ip.split(".")
    mask = mask.split(".")
    for i in range(len(ip)):
        ip[i] = int(ip[i])
    for i in range(len(mask)):
        mask[i] = int(mask[i])
    bits = []
    for i in range(len(ip)):
        bits.append(str(ip[i] & mask[i]))
    newAddress = ".".join(bits)
    return newAddress

def calculate_broadcast_address(ip, mask):
    network_address = calculate_network_address(ip, mask)
    network_address = network_address.split(".")
    mask = mask.split(".")
    for i in range(len(mask)):
        mask[i] = int(mask[i])
        network_address[i] = int(network_address[i])
    bits = []
    for i in range(len(mask)):
        bits.append(str(network_address[i] | (mask[i] ^ 255)))
    broadcast = ".".join(bits)
    return broadcast

def ip_to_int(ip):
    ip = ip.split(".")
    result = 0
    for i in range(len(ip)):
        shift_amount = 24 - 8 * i
        shifted = int(ip[i]) << shift_amount
        result |= shifted
    return result

def int_to_ip(number):
    bits = []
    for i in range(4):
        shift_amount = 24 - 8 * i
        shifted = (number >> shift_amount) & 255
        bits.append(str(shifted))
    ip_address = ".".join(bits)
    return ip_address

def generate_host_addresses(ip, mask):
    network_address = calculate_network_address(ip, mask)
    broadcast_address = calculate_broadcast_address(ip, mask)
    network_address = ip_to_int(network_address)
    broadcast_address = ip_to_int(broadcast_address)
    hosts = []
    for i in range(network_address + 1, broadcast_address):
        usable_address = int_to_ip(i)
        hosts.append(usable_address)
    return hosts
