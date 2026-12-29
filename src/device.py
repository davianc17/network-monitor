from dataclasses import dataclass


@dataclass
class Device:
    ip: str
    mac: str | None = None
    hostname: str | None = None
    icmp_responsive: bool = False
    arp_observed: bool = False
    latency_ms: float | None = None