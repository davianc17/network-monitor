"""Replay synthetic decoded Ethernet frames through capture accounting."""

import argparse
import json
import platform
import statistics
from dataclasses import replace
from time import perf_counter

import scapy
from scapy.layers.inet import ICMP, IP, TCP, UDP
from scapy.layers.l2 import ARP, Ether

from capture import CaptureAttribution, TrafficStats, process_packet
from probe_attribution import ProbeRegistry, TOKEN_SIZE


LOCAL_IP = "192.0.2.1"
LOCAL_MAC = "02:00:00:00:00:01"
ADAPTER = "synthetic"
PEERS = 32
FRAMES_PER_PEER = 6


def build_workload(registry):
    frames = []
    for host in range(2, 2 + PEERS):
        target = f"192.0.2.{host}"
        mac = f"02:00:00:00:00:{host:02x}"
        outgoing = Ether(src=LOCAL_MAC, dst=mac) / IP(src=LOCAL_IP, dst=target)
        incoming = Ether(src=mac, dst=LOCAL_MAC) / IP(src=target, dst=LOCAL_IP)
        token = registry.register(ADAPTER, LOCAL_IP, target, lifetime=10)
        ordinary_payload = b"x" * TOKEN_SIZE
        for frame, tagged in (
            (outgoing / ICMP(type=8) / token, True),
            (incoming / ICMP(type=0) / token, True),
            (outgoing / ICMP(type=8) / ordinary_payload, False),
            (incoming / TCP(sport=443, dport=49152) / (b"t" * 200), False),
            (outgoing / UDP(sport=49152, dport=123) / (b"u" * 48), False),
            (Ether(src=LOCAL_MAC, dst="ff:ff:ff:ff:ff:ff")
             / ARP(hwsrc=LOCAL_MAC, psrc=LOCAL_IP, pdst=target), False),
        ):
            frames.append((Ether(bytes(frame)), tagged))
    return frames


def measure(frames, registry=None):
    stats = TrafficStats()
    if registry is not None:
        stats.attribution = CaptureAttribution(ADAPTER)
    start = perf_counter()
    for packet, _ in frames:
        matched = registry is not None and registry.matches(packet, ADAPTER)
        process_packet(packet, stats, LOCAL_MAC, matched=matched)
    return perf_counter() - start, stats


def benchmark(rounds, repeats):
    # Freeze expiry to isolate packet classification and accounting costs.
    registry = ProbeRegistry(clock=lambda: 0)
    workload = build_workload(registry)
    for packet, tagged in workload:
        if registry.matches(packet, ADAPTER) != tagged:
            raise RuntimeError("Unexpected attribution for a synthetic frame.")

    frames = workload * rounds
    matched_packets = 2 * PEERS * rounds
    timings = {"raw": [], "attributed": []}
    for run in range(repeats + 1):
        # Alternate ordering to reduce sensitivity to warm-up and drift.
        modes = ("raw", "attributed") if run % 2 == 0 else ("attributed", "raw")
        results = {}
        for mode in modes:
            elapsed, results[mode] = measure(frames, registry if mode == "attributed" else None)
            if run > 0:
                timings[mode].append(elapsed)
        raw = results["raw"]
        attributed = results["attributed"]
        if raw != replace(attributed, attribution=None) or attributed.attribution.packets != matched_packets:
            raise RuntimeError("Packet accounting or attribution counts changed.")

    raw_median = statistics.median(timings["raw"])
    attributed_median = statistics.median(timings["attributed"])
    return {
        "environment": {
            "os": f"{platform.system()} {platform.release()}",
            "machine": platform.machine(),
            "python": platform.python_version(),
            "scapy": scapy.__version__,
        },
        "frames_per_run": len(frames),
        "unique_frames": FRAMES_PER_PEER * PEERS,
        "tagged_frames_per_run": matched_packets,
        "measured_runs_per_mode": repeats,
        "warmup_runs_per_mode": 1,
        "elapsed_seconds": {mode: [round(sample, 6) for sample in samples]
                            for mode, samples in timings.items()},
        "median_seconds": {"raw": round(raw_median, 6), "attributed": round(attributed_median, 6)},
        "median_overhead_ms": round((attributed_median - raw_median) * 1000, 3),
        "median_overhead_percent": round(100 * (attributed_median / raw_median - 1), 3),
        "median_frames_per_second": {
            "raw": round(len(frames) / raw_median, 1),
            "attributed": round(len(frames) / attributed_median, 1),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=30, help="Repetitions of the frame set per run")
    parser.add_argument("--repeats", type=int, default=7, help="Timed runs per mode")
    args = parser.parse_args()
    if args.rounds < 1 or args.repeats < 2:
        parser.error("Use at least one round and two timed runs per mode.")
    print(json.dumps(benchmark(args.rounds, args.repeats), indent=2))


if __name__ == "__main__":
    main()
