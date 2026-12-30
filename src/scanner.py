import subprocess
import re

from concurrent.futures import ThreadPoolExecutor, as_completed
from config import CONFIG
from models import PingResult


def ping_host(ip):
    result = subprocess.run(
        ["ping", "-n", "1", "-w", str(CONFIG.discovery.ping_timeout_ms), ip],
        capture_output=True,
        text=True,
        timeout=CONFIG.discovery.ping_timeout_ms / 1000 + 5,
    )

    responsive = "TTL=" in result.stdout.upper()
    latency = None

    if responsive:
        match = re.search(
            r"time([=<])(\d+)\s*ms",
            result.stdout,
            re.IGNORECASE
        )

        if match:
            latency = float(match.group(2))

            if match.group(1) == "<":
                latency /= 2

    return PingResult(
        ip=ip,
        responsive=responsive,
        latency_ms=latency
    )


def scan_network(hosts, max_workers=CONFIG.discovery.max_workers, *, probe=None, stop_event=None):
    if probe is None:
        probe = ping_host

    def run_probe(ip):
        if stop_event is None or not stop_event.is_set():
            return probe(ip)
        return None
    results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(run_probe, ip): ip
            for ip in hosts
        }

        for future in as_completed(futures):
            result = future.result()
            if result is None:
                continue
            results.append(result)

            if result.responsive:
                print(
                    f"Host discovered: {result.ip}"
                    f" | RTT: {result.latency_ms} ms"
                )

    return sorted(
        results,
        key=lambda result: tuple(
            map(int, result.ip.split("."))
        )
    )
