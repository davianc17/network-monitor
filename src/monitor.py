import time
import logging

from config import CONFIG
from network_config import CollectionUnavailable, get_active_adapter
from network import generate_host_addresses
from scanner import scan_network
from discovery import discover_devices
from database import save_scan
from detection import evaluate_scan
from enrichment import enrich_devices, enrich_hostnames
from assets import update_assets


logger = logging.getLogger(__name__)


def run_scan(
    max_workers=CONFIG.discovery.max_workers,
    resolve_names=CONFIG.discovery.resolve_names,
    *,
    probe_factory=None,
    stop_event=None,
    scheduled_interval_seconds=None,
):
    adapter = get_active_adapter()

    if adapter is None:
        raise CollectionUnavailable("No active network adapter found.")

    ip = adapter["ip"]
    mask = adapter["subnet mask"]
    hosts = generate_host_addresses(ip, mask)

    if not hosts:
        raise CollectionUnavailable("No usable host addresses found.")

    logger.info(
        "Scanning %s using %d workers",
        ip,
        max_workers
    )

    start = time.perf_counter()

    probe = None if probe_factory is None else probe_factory(ip)
    results = scan_network(
        hosts,
        max_workers=max_workers,
        probe=probe,
        stop_event=stop_event,
    )
    if stop_event is not None and stop_event.is_set():
        return []

    duration = time.perf_counter() - start

    devices = discover_devices(results, ip)
    devices = enrich_devices(devices, ip)
    if resolve_names:
        devices = enrich_hostnames(devices)
    if stop_event is not None and stop_event.is_set():
        return []

    scan_id = save_scan(
        ip,
        duration,
        results,
        devices,
        scheduled_interval_seconds=scheduled_interval_seconds,
    )
    update_assets(
        devices,
        ip,
        scan_id
    )

    evaluate_scan(
        scan_id=scan_id,
        local_ip=ip,
        results=results,
        devices=devices,
        gateway=adapter.get("default gateway")
    )

    responsive_count = sum(
        result.responsive for result in results
    )

    logger.info(
        "Scan %d saved | Responsive: %d | "
        "Observed: %d | Duration: %.2fs",
        scan_id,
        responsive_count,
        len(devices),
        duration
    )

    return devices


def run_monitor(interval=CONFIG.discovery.scan_interval, max_workers=CONFIG.discovery.max_workers):
    logger.info(
        "Continuous monitoring started. Interval: %ds",
        interval
    )

    try:
        while True:
            start = time.monotonic()

            try:
                run_scan(max_workers=max_workers, resolve_names=False, scheduled_interval_seconds=interval)

            except Exception:
                logger.exception("Scan failed")

            elapsed = time.monotonic() - start
            remaining = max(0, interval - elapsed)

            logger.info(
                "Next scan in %.1f seconds",
                remaining
            )

            time.sleep(remaining)

    except KeyboardInterrupt:
        logger.info("Monitoring stopped by user.")
