from dataclasses import dataclass


@dataclass
class PingResult:
    ip: str
    responsive: bool
    latency_ms: float | None = None