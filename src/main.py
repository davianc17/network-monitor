import argparse
import logging

from database import initialize_database
from monitor import run_scan, run_monitor
from alerts import initialize_alerts, get_alerts
from assets import initialize_assets, get_assets, label_asset
from capture import capture_traffic, display_traffic
from network_config import get_active_adapter

from traffic_database import (
    initialize_traffic_database,
    save_traffic_capture,
    get_traffic_history,
    get_capture_flows
)


def display_devices(devices):
    print(f"\nTotal observed addresses: {len(devices)}\n")

    print(
        f"{'IP Address':<18}"
        f"{'MAC Address':<22}"
        f"{'Manufacturer':<24}"
        f"{'Hostname':<30}"
        f"{'ICMP':<7}"
        f"{'RTT':<12}"
        f"{'Flags'}"
    )

    print("-" * 130)

    for device in devices:
        latency = (
            f"{device.latency_ms:.1f} ms"
            if device.latency_ms is not None
            else "N/A"
        )

        flags = []

        if device.is_local:
            flags.append("LOCAL")

        if device.locally_administered:
            flags.append("LAA")

        if device.arp_observed:
            flags.append("ARP")

        print(
            f"{device.ip:<18}"
            f"{device.mac or 'Unknown':<22}"
            f"{(device.manufacturer or 'Unknown')[:22]:<24}"
            f"{(device.hostname or '-')[:28]:<30}"
            f"{'Yes' if device.icmp_responsive else 'No':<7}"
            f"{latency:<12}"
            f"{', '.join(flags)}"
        )


def display_assets():
    assets = get_assets()

    if not assets:
        print("No registered assets.")
        return

    print(f"\nTotal registered assets: {len(assets)}\n")

    print(
        f"{'ID':<5}"
        f"{'IP Address':<18}"
        f"{'MAC Address':<22}"
        f"{'Manufacturer':<24}"
        f"{'Hostname':<30}"
        f"{'Observations':<15}"
        f"{'Label'}"
    )

    print("-" * 140)

    for asset in assets:
        print(
            f"{asset['id']:<5}"
            f"{asset['current_ip']:<18}"
            f"{asset['mac_address']:<22}"
            f"{(asset['manufacturer'] or 'Unknown')[:22]:<24}"
            f"{(asset['hostname'] or '-')[:28]:<30}"
            f"{asset['observations']:<15}"
            f"{asset['custom_label'] or '-'}"
        )


def display_alerts():
    alerts = get_alerts()

    if not alerts:
        print("No alerts recorded.")
        return

    print(f"\nTotal recorded alerts: {len(alerts)}")

    for alert in alerts:
        print(
            f"\n[{alert['severity'].upper()}] "
            f"{alert['rule']}"
        )

        print("Subject:", alert["subject"])
        print("Message:", alert["message"])
        print("Status:", alert["status"])
        print("Occurrences:", alert["occurrences"])
        print("First seen:", alert["first_seen"])
        print("Last seen:", alert["last_seen"])

        if alert["resolved_at"]:
            print("Resolved at:", alert["resolved_at"])


def display_traffic_history():
    captures = get_traffic_history()

    if not captures:
        print("No stored traffic captures.")
        return

    print("\nTRAFFIC CAPTURE HISTORY\n")

    print(
        f"{'ID':<6}"
        f"{'Timestamp (UTC)':<35}"
        f"{'Duration':<12}"
        f"{'Packets':<12}"
        f"{'MB':<12}"
        f"{'Mbps'}"
    )

    print("-" * 90)

    for capture in captures:
        duration = max(
            capture["duration_seconds"],
            0.001
        )

        mb = capture["total_bytes"] / 1_000_000
        mbps = mb * 8 / duration

        print(
            f"{capture['id']:<6}"
            f"{capture['timestamp']:<35}"
            f"{duration:<12.2f}"
            f"{capture['packets']:<12,}"
            f"{mb:<12.2f}"
            f"{mbps:.2f}"
        )


def display_stored_flows(capture_id):
    flows = get_capture_flows(capture_id)

    if not flows:
        print("No flows found for this capture.")
        return

    print(f"\nTOP FLOWS - CAPTURE {capture_id}\n")

    for flow in flows:
        print(
            f"{flow['protocol']:<5} "
            f"[{flow['source_ip']}]:"
            f"{flow['source_port']} -> "
            f"[{flow['destination_ip']}]:"
            f"{flow['destination_port']}"
            f" | {flow['total_bytes']:,} bytes"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Network monitoring and discovery tool"
    )

    modes = parser.add_mutually_exclusive_group()

    modes.add_argument(
        "--monitor",
        action="store_true",
        help="Enable continuous monitoring"
    )

    modes.add_argument(
        "--alerts",
        action="store_true",
        help="Display stored alerts"
    )

    modes.add_argument(
        "--assets",
        action="store_true",
        help="Display registered network assets"
    )

    modes.add_argument(
        "--label",
        nargs=2,
        metavar=("ASSET_ID", "NAME"),
        help="Assign a custom label to an asset"
    )

    modes.add_argument(
        "--capture",
        action="store_true",
        help="Enable passive packet capture"
    )

    modes.add_argument(
        "--traffic-history",
        action="store_true",
        help="Display historical traffic captures"
    )

    modes.add_argument(
        "--flows",
        type=int,
        metavar="CAPTURE_ID",
        help="Display flows from a stored capture"
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="Scan interval in seconds"
    )

    parser.add_argument(
        "--workers",
        type=int,
        default=32,
        help="Number of concurrent scanning workers"
    )

    parser.add_argument(
        "--duration",
        type=int,
        default=30,
        help="Packet capture duration in seconds"
    )

    parser.add_argument(
        "--resolve-names",
        action="store_true",
        help="Enable reverse DNS hostname resolution"
    )

    args = parser.parse_args()

    # Validate arguments

    if args.interval < 10:
        parser.error(
            "Interval must be at least 10 seconds."
        )

    if not 1 <= args.workers <= 64:
        parser.error(
            "Workers must be between 1 and 64."
        )

    if not 1 <= args.duration <= 3600:
        parser.error(
            "Capture duration must be between "
            "1 and 3600 seconds."
        )

    if args.flows is not None and args.flows < 1:
        parser.error(
            "Capture ID must be a positive integer."
        )

    if args.resolve_names and (
        args.monitor
        or args.alerts
        or args.assets
        or args.label
        or args.capture
        or args.traffic_history
        or args.flows is not None
    ):
        parser.error(
            "--resolve-names is currently supported "
            "only for single scans."
        )

    # Configure logging

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s"
    )

    # Initialize database tables

    initialize_database()
    initialize_alerts()
    initialize_assets()
    initialize_traffic_database()

    # Asset labeling

    if args.label:
        asset_id, label = args.label

        try:
            asset_id = int(asset_id)
        except ValueError:
            parser.error("Asset ID must be an integer.")

        if asset_id < 1:
            parser.error(
                "Asset ID must be a positive integer."
            )

        if label_asset(asset_id, label):
            print("Asset label updated.")
        else:
            print("Asset not found.")

        return

    # Asset inventory

    if args.assets:
        display_assets()
        return

    # Alert history

    if args.alerts:
        display_alerts()
        return

    # Traffic capture history

    if args.traffic_history:
        display_traffic_history()
        return

    # Historical flow inspection

    if args.flows is not None:
        display_stored_flows(args.flows)
        return

    # Passive packet capture

    if args.capture:
        adapter = get_active_adapter()

        if adapter is None:
            raise RuntimeError(
                "No active network adapter found."
            )

        stats = capture_traffic(
            local_ip=adapter["ip"],
            duration=args.duration
        )

        capture_id = save_traffic_capture(
            adapter["ip"],
            stats
        )

        print(f"\nTraffic capture {capture_id} saved.")

        display_traffic(stats)
        return

    # Continuous active monitoring

    if args.monitor:
        run_monitor(
            interval=args.interval,
            max_workers=args.workers
        )

    # Single active scan

    else:
        devices = run_scan(
            max_workers=args.workers,
            resolve_names=args.resolve_names
        )

        display_devices(devices)


if __name__ == "__main__":
    main()