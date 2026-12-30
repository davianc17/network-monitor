import argparse
import logging
from config import CONFIG

from database import initialize_database
from monitor import run_scan, run_monitor
from service import run_service

from alerts import (
    initialize_alerts,
    get_alerts,
    acknowledge_alert
)

from assets import (
    initialize_assets,
    get_assets,
    label_asset
)

from capture import capture_traffic, display_traffic
from network_config import get_active_adapter
from traffic_detection import evaluate_traffic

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


def display_alerts(open_only=False, source=None):
    alerts = get_alerts(
        open_only=open_only,
        source=source
    )

    if not alerts:
        print("No matching alerts.")
        return

    print(f"\nTotal matching alerts: {len(alerts)}")

    for alert in alerts:
        print("\n" + "-" * 65)

        print(
            f"#{alert['id']} "
            f"[{alert['severity'].upper()}] "
            f"{alert['rule']}"
        )

        print("Source:", alert["source"])
        print("Subject:", alert["subject"])
        print("Message:", alert["message"])
        print("Status:", alert["status"])
        print("Occurrences:", alert["occurrences"])
        print("First seen:", alert["first_seen"])
        print("Last seen:", alert["last_seen"])

        if alert["scan_id"] is not None:
            print("Scan ID:", alert["scan_id"])

        if alert["capture_id"] is not None:
            print("Capture ID:", alert["capture_id"])

        unit = alert["unit"] or ""

        for key, label in (
            ("current_value", "Observed"),
            ("baseline_value", "Baseline"),
            ("threshold", "Threshold"),
        ):
            value = alert[key]

            if value is not None:
                print(f"{label}: {value:.2f} {unit}".rstrip())

        if alert["baseline_samples"] is not None:
            print("Baseline samples:", alert["baseline_samples"])

        print(
            "Acknowledged:",
            alert["acknowledged_at"] or "No"
        )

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


def display_detections(detections):
    print("\nTRAFFIC ANOMALY DETECTION")
    print("-" * 65)

    if not detections:
        print(
            "No anomalies reported. "
            "Baseline may still be warming up."
        )
        return

    for detection in detections:
        unit = detection["unit"]

        print(
            f"\nAlert #{detection['alert_id']} "
            f"[{detection['severity'].upper()}] "
            f"{detection['rule']}"
        )

        print(
            f"Current: "
            f"{detection['current_value']:.2f} {unit}"
        )

        print(
            f"Baseline: "
            f"{detection['baseline_value']:.2f} {unit}"
        )

        print(
            f"Threshold: "
            f"{detection['threshold']:.2f} {unit}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Network monitoring and discovery tool"
    )

    modes = parser.add_mutually_exclusive_group()

    modes.add_argument(
        "--service",
        action="store_true",
        help="Run active and passive monitoring concurrently"
    )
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

    modes.add_argument(
        "--acknowledge",
        type=int,
        metavar="ALERT_ID",
        help="Acknowledge an existing alert"
    )

    modes.add_argument(
        "--evaluate-capture",
        type=int,
        metavar="CAPTURE_ID",
        help="Evaluate the latest stored capture"
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=CONFIG.discovery.scan_interval,
        help="Scan interval in seconds"
    )

    parser.add_argument(
        "--workers",
        type=int,
        default=CONFIG.discovery.max_workers,
        help="Number of concurrent scanning workers"
    )

    parser.add_argument(
        "--duration",
        type=int,
        default=CONFIG.capture.duration_seconds,
        help="Packet capture duration in seconds"
    )

    parser.add_argument(
        "--resolve-names",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable or disable reverse DNS hostname resolution"
    )

    parser.add_argument(
        "--open-only",
        action="store_true",
        help="Display only open alerts"
    )

    parser.add_argument(
        "--source",
        choices=["active", "passive"],
        help="Filter alerts by telemetry source"
    )

    args = parser.parse_args()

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

    for value in (
        args.flows,
        args.acknowledge,
        args.evaluate_capture
    ):
        if value is not None and value < 1:
            parser.error("IDs must be positive integers.")

    if args.resolve_names is not None and (
        args.monitor
        or args.alerts
        or args.assets
        or args.label
        or args.capture
        or args.traffic_history
        or args.flows is not None
        or args.acknowledge is not None
        or args.evaluate_capture is not None
    ):
        parser.error(
            "Hostname resolution flags are supported for "
            "single scans and unified monitoring."
        )

    if args.resolve_names is None:
        args.resolve_names = CONFIG.discovery.resolve_names

    if (args.open_only or args.source) and not args.alerts:
        parser.error(
            "Alert filters require --alerts."
        )

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(threadName)s | "
            "%(message)s"
        )
    )

    # Initialize referenced tables before alert migration.

    initialize_database()
    initialize_traffic_database()
    initialize_assets()
    initialize_alerts()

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

    if args.assets:
        display_assets()
        return

    if args.alerts:
        display_alerts(
            open_only=args.open_only,
            source=args.source
        )
        return

    if args.acknowledge is not None:
        if acknowledge_alert(args.acknowledge):
            print("Alert acknowledged.")
        else:
            print(
                "Alert not found or already acknowledged."
            )
        return

    if args.traffic_history:
        display_traffic_history()
        return

    if args.flows is not None:
        display_stored_flows(args.flows)
        return

    if args.evaluate_capture is not None:
        try:
            detections = evaluate_traffic(
                args.evaluate_capture
            )
        except ValueError as error:
            parser.error(str(error))

        display_detections(detections)
        return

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
            stats,
            scheduled_duration_seconds=args.duration,
        )

        print(f"\nTraffic capture {capture_id} saved.")

        detections = evaluate_traffic(capture_id)

        display_traffic(stats)
        display_detections(detections)

        return

    if args.service:
        run_service(
            scan_interval=args.interval,
            capture_duration=args.duration,
            max_workers=args.workers,
            resolve_names=args.resolve_names
        )

        return

    if args.monitor:
        run_monitor(
            interval=args.interval,
            max_workers=args.workers
        )

    else:
        devices = run_scan(
            max_workers=args.workers,
            resolve_names=args.resolve_names
        )

        display_devices(devices)


if __name__ == "__main__":
    main()
