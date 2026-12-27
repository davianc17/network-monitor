from network_config import get_active_adapter
from network import generate_host_addresses
from scanner import scan_network

active_adapter = get_active_adapter()
if active_adapter is not None:
    ip = active_adapter["ip"]
    mask = active_adapter["subnet mask"]
    hosts = generate_host_addresses(ip, mask)

    print("Adapter:", active_adapter["name"])
    print("Local IP:", ip)
    print("Subnet Mask:", mask)
    print("Total hosts:", len(hosts))
    print("First host:", hosts[0])
    print("Last host:", hosts[-1])
    print("\nScanning network...")
    active_hosts = scan_network(hosts)
    print("\nScan complete.")
    print("Total responsive hosts:", len(active_hosts))
    print("Responsive hosts:", active_hosts)
else:
    print("Error: No active network adapter found.")