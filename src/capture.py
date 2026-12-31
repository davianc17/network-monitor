import logging
import time

from collections import Counter
from dataclasses import dataclass, field
from config import CONFIG
from network_config import CollectionUnavailable
from scapy.layers.inet6 import (
    IPv6ExtHdrDestOpt,
    IPv6ExtHdrFragment,
    IPv6ExtHdrHopByHop,
    IPv6ExtHdrRouting,
    IPv6ExtHdrSegmentRouting,
)
from scapy.packet import NoPayload

from scapy.all import (
    sniff,
    conf,
    Ether,
    IP,
    IPv6,
    TCP,
    UDP,
    ICMP,
    ARP,
    DNS
)

logger = logging.getLogger(__name__)


@dataclass
class CaptureAttribution:
    adapter_id: str
    packets: int = 0
    total_bytes: int = 0
    outbound_bytes: int = 0
    flows: Counter = field(default_factory=Counter)


@dataclass
class TrafficStats:
    packets: int = 0
    total_bytes: int = 0
    inbound_bytes: int = 0
    outbound_bytes: int = 0
    other_bytes: int = 0
    protocols: Counter = field(default_factory=Counter)
    endpoints: Counter = field(default_factory=Counter)
    flows: Counter = field(default_factory=Counter)
    duration: float = 0.0
    attribution: CaptureAttribution | None = None


def get_capture_interface(local_ip):
    for interface in conf.ifaces.values():
        if interface.ip == local_ip:
            return interface

    raise CollectionUnavailable(
        f"No capture interface found for {local_ip}"
    )


def _packet_headers(packet):
    network = packet
    while not isinstance(network, (IP, IPv6, ARP, NoPayload)):
        network = network.payload
    if isinstance(network, NoPayload) or (isinstance(network, IP) and network.frag):
        return network, None

    transport = network.payload
    while isinstance(transport, (
        IPv6ExtHdrDestOpt, IPv6ExtHdrFragment, IPv6ExtHdrHopByHop,
        IPv6ExtHdrRouting, IPv6ExtHdrSegmentRouting,
    )):
        if isinstance(transport, IPv6ExtHdrFragment) and transport.offset:
            return network, None
        transport = transport.payload
    return network, transport


def _classify_headers(network, transport):
    if isinstance(transport, (TCP, UDP)) and isinstance(transport.payload, DNS):
        return "DNS"

    if isinstance(network, ARP):
        return "ARP"

    if isinstance(transport, ICMP):
        return "ICMP"

    if isinstance(transport, TCP):
        return "TCP"

    if isinstance(transport, UDP):
        return "UDP"

    if isinstance(network, IPv6):
        return "IPv6 Other"

    if isinstance(network, IP):
        return "IPv4 Other"

    return "Other"


def classify_protocol(packet):
    return _classify_headers(*_packet_headers(packet))


def process_packet(packet, stats, local_mac, *, matched=False):
    size = len(packet)
    attribution = stats.attribution if matched else None
    if attribution is not None:
        attribution.packets += 1
        attribution.total_bytes += size

    stats.packets += 1
    stats.total_bytes += size

    network, transport = _packet_headers(packet)
    protocol = _classify_headers(network, transport)
    stats.protocols[protocol] += 1

    if isinstance(packet, Ether):
        source_mac = packet.src.lower()
        destination_mac = packet.dst.lower()

        if source_mac == local_mac:
            stats.outbound_bytes += size
            if attribution is not None:
                attribution.outbound_bytes += size

        elif destination_mac == local_mac:
            stats.inbound_bytes += size

        else:
            stats.other_bytes += size

    else:
        stats.other_bytes += size

    if not isinstance(network, (IP, IPv6)):
        return

    source = network.src
    destination = network.dst
    source_port = 0
    destination_port = 0
    flow_protocol = protocol

    if isinstance(transport, TCP):
        source_port = transport.sport
        destination_port = transport.dport
        flow_protocol = "TCP"

    elif isinstance(transport, UDP):
        source_port = transport.sport
        destination_port = transport.dport
        flow_protocol = "UDP"

    stats.endpoints[source] += size

    if source != destination:
        stats.endpoints[destination] += size

    flow = (
        source,
        destination,
        source_port,
        destination_port,
        flow_protocol
    )

    stats.flows[flow] += size
    if attribution is not None:
        attribution.flows[flow] += size


def capture_traffic(
    local_ip, duration=CONFIG.capture.duration_seconds, *, registry=None, stop_event=None
):
    interface = get_capture_interface(local_ip)

    local_mac = interface.mac.lower()

    stats = TrafficStats()
    if registry is not None:
        stats.attribution = CaptureAttribution(interface.network_name)

    def observe(packet):
        matched = registry is not None and registry.matches(
            packet, interface.network_name
        )
        process_packet(packet, stats, local_mac, matched=matched)

    logger.info(
        "Capturing traffic on %s for %d seconds",
        interface.description,
        duration
    )

    start = time.monotonic()

    sniff(
        iface=interface,
        timeout=duration,
        prn=observe,
        stop_filter=None if stop_event is None else lambda _: stop_event.is_set(),
        store=False
    )

    if stop_event is not None and stop_event.is_set():
        return None
    stats.duration = time.monotonic() - start

    return stats


def display_traffic(stats):
    duration = max(stats.duration, 0.001)

    print("\nNETWORK TRAFFIC SUMMARY")
    print("=" * 65)

    print(f"Capture duration: {stats.duration:.2f} seconds")
    print(f"Total packets: {stats.packets:,}")
    print(f"Total traffic: {stats.total_bytes:,} bytes")
    print(f"Inbound: {stats.inbound_bytes:,} bytes")
    print(f"Outbound: {stats.outbound_bytes:,} bytes")
    print(f"Other: {stats.other_bytes:,} bytes")

    print(
        f"Packets per second: "
        f"{stats.packets / duration:.2f}"
    )

    print(
        f"Average traffic rate: "
        f"{stats.total_bytes * 8 / duration / 1000:.2f} Kbps"
    )

    print("\nPROTOCOL DISTRIBUTION")
    print("-" * 65)

    for protocol, count in stats.protocols.most_common():
        percentage = count / max(stats.packets, 1) * 100

        print(
            f"{protocol:<20}"
            f"{count:>10,} packets"
            f"{percentage:>10.1f}%"
        )

    print("\nTOP ENDPOINTS")
    print("-" * 65)

    for endpoint, size in stats.endpoints.most_common(10):
        print(f"{endpoint:<40}{size:>12,} bytes")

    print("\nTOP DIRECTIONAL FLOWS")
    print("-" * 65)

    for flow, size in stats.flows.most_common(10):
        source, destination, sport, dport, protocol = flow

        print(
            f"{protocol:<5} "
            f"[{source}]:{sport} -> "
            f"[{destination}]:{dport}"
            f" | {size:,} bytes"
        )
