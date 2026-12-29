import math
import secrets
import time
from dataclasses import dataclass
from ipaddress import IPv4Address
from threading import Lock

from scapy.layers.inet import ICMP, IP
from scapy.layers.l2 import Dot1Q, Ether


TOKEN_SIZE = 32


@dataclass(frozen=True)
class Probe:
    adapter_id: str
    source: str
    target: str
    expires_at: float


class ProbeRegistry:
    def __init__(self, capacity=1024, *, clock=time.monotonic):
        if capacity < 1:
            raise ValueError("Probe capacity must be positive.")
        self._capacity = capacity
        self._clock = clock
        self._lock = Lock()
        self._probes: dict[bytes, Probe] = {}

    def register(self, adapter_id, source, target, lifetime):
        """Reserve a token before sending, or return None when full."""
        if not adapter_id or not math.isfinite(lifetime) or lifetime <= 0:
            raise ValueError("An adapter and a positive, finite lifetime are required.")
        source = str(IPv4Address(source))
        target = str(IPv4Address(target))
        with self._lock:
            now = self._clock()
            expired = [
                token for token, probe in self._probes.items()
                if probe.expires_at <= now
            ]
            for token in expired:
                del self._probes[token]
            if len(self._probes) >= self._capacity:
                return None
            token = secrets.token_bytes(TOKEN_SIZE)
            while token in self._probes:
                token = secrets.token_bytes(TOKEN_SIZE)
            self._probes[token] = Probe(adapter_id, source, target, now + lifetime)
            return token

    def matches(self, packet, adapter_id):
        ip = packet.getlayer(IP)
        if ip is None:
            return False
        # Accept a native IPv4 packet or Ethernet with optional VLAN tags.
        link = ip.underlayer
        while isinstance(link, Dot1Q):
            link = link.underlayer
        if ip is not packet and (link is not packet or not isinstance(link, Ether)):
            return False
        if ip.version != 4 or ip.proto != 1 or ip.frag or ip.flags.MF:
            return False
        echo = ip.payload
        if not isinstance(echo, ICMP) or echo.type not in (0, 8) or echo.code != 0:
            return False
        if ip.ihl is None or ip.ihl < 5 or ip.len != ip.ihl * 4 + 8 + TOKEN_SIZE:
            return False
        # The IP length excludes any Ethernet padding.
        token = bytes(echo.payload)[:TOKEN_SIZE]
        with self._lock:
            probe = self._probes.get(token)
            if probe is None:
                return False
            if probe.expires_at <= self._clock():
                del self._probes[token]
                return False
            source, target = ip.src, ip.dst
            if echo.type == 0:
                source, target = target, source
            return (adapter_id, source, target) == (
                probe.adapter_id, probe.source, probe.target
            )
