import argparse
import logging

from alerts import initialize_alerts, get_alerts
from database import initialize_database
from monitor import run_scan, run_monitor


def main():
    parser = argparse.ArgumentParser(
        description="Network monitoring and discovery tool"
    )

    parser.add_argument(
        "--monitor",
        action="store_true",
        help="Enable continuous monitoring"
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
        "--alerts",
        action="store_true",
        help="Display stored alerts"
    )
    args = parser.parse_args()

    if args.interval < 10:
        parser.error("Interval must be at least 10 seconds.")

    if not 1 <= args.workers <= 64:
        parser.error("Workers must be between 1 and 64.")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s"
    )

    initialize_database()
    initialize_alerts()

    if args.alerts:
        alerts = get_alerts()

        if not alerts:
            print("No alerts recorded.")
            return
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
        return

    if args.monitor:
        run_monitor(
            interval=args.interval,
            max_workers=args.workers
        )

    else:
        devices = run_scan(
            max_workers=args.workers
        )

        print(f"\nTotal observed addresses: {len(devices)}\n")

        print(
            f"{'IP Address':<18}"
            f"{'MAC Address':<22}"
            f"{'ICMP':<8}"
            f"{'ARP':<8}"
            f"{'RTT':<12}"
        )

        print("-" * 68)

        for device in devices:
            latency = (
                f"{device.latency_ms:.1f} ms"
                if device.latency_ms is not None
                else "N/A"
            )

            print(
                f"{device.ip:<18}"
                f"{device.mac or 'Unknown':<22}"
                f"{'Yes' if device.icmp_responsive else 'No':<8}"
                f"{'Yes' if device.arp_observed else 'No':<8}"
                f"{latency:<12}"
            )


if __name__ == "__main__":
    main()