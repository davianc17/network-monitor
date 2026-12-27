import subprocess

def ping_host(ip):
    result = subprocess.run(
        ["ping", "-n", "1", "-w", "1000", ip], capture_output=True, text=True)
    return "TTL=" in result.stdout

def scan_network(hosts):
    active_hosts = []
    for ip in hosts:
        if ping_host(ip):
            active_hosts.append(ip)
            print("Host discovered:", ip)
    return active_hosts