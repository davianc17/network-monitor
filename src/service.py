import logging
import threading
import time

from database import configure_database
from monitor import run_scan
from capture import capture_traffic, get_capture_interface
from config import CONFIG
from network_config import get_active_adapter
from probe_attribution import ProbeRegistry
from scanner import ping_host
from traffic_database import save_traffic_capture
from traffic_detection import compare_traffic_attribution, evaluate_traffic
from windows_probe import WindowsEchoSender

logger = logging.getLogger(__name__)


class MonitoringService:

    def __init__(
        self,
        scan_interval=CONFIG.discovery.scan_interval,
        capture_duration=CONFIG.capture.duration_seconds,
        max_workers=CONFIG.discovery.max_workers,
        resolve_names=CONFIG.discovery.resolve_names
    ):
        self.scan_interval = scan_interval
        self.capture_duration = capture_duration
        self.max_workers = max_workers
        self.resolve_names = resolve_names

        self.stop_event = threading.Event()
        self.threads = []
        self.probe_registry = ProbeRegistry()
        self.probe_sender = None
        self.attribution_failed = threading.Event()
        self.attribution_lock = threading.Lock()

    def disable_attribution(self):
        with self.attribution_lock:
            if not self.attribution_failed.is_set():
                self.attribution_failed.set()
                logger.warning(
                    "Tagged probes unavailable. Using ordinary ping and raw metrics.",
                    exc_info=True,
                )

    def probe_for_adapter(self, local_ip):
        if self.attribution_failed.is_set():
            return ping_host
        try:
            adapter_id = get_capture_interface(local_ip).network_name
        except RuntimeError:
            self.disable_attribution()
            return ping_host

        def probe(target):
            if not self.attribution_failed.is_set():
                try:
                    return self.probe_sender.send(
                        self.probe_registry, adapter_id, local_ip, target,
                        timeout_ms=CONFIG.discovery.ping_timeout_ms,
                    )
                except (OSError, RuntimeError):
                    self.disable_attribution()
            return ping_host(target)

        return probe

    def active_worker(self):

        logger.info("Active monitoring worker started.")

        try:
            while not self.stop_event.is_set():

                start = time.monotonic()

                try:
                    run_scan(
                        max_workers=self.max_workers,
                        resolve_names=self.resolve_names,
                        probe_factory=self.probe_for_adapter
                    )

                except Exception:
                    logger.exception(
                        "Active monitoring cycle failed."
                    )

                    self.stop_event.wait(
                        CONFIG.service.retry_delay_seconds
                    )

                    continue

                elapsed = time.monotonic() - start

                remaining = max(
                    0,
                    self.scan_interval - elapsed
                )

                logger.info(
                    "Next active scan in %.1f seconds.",
                    remaining
                )

                self.stop_event.wait(remaining)

        finally:
            logger.info(
                "Active monitoring worker stopped."
            )

    def passive_worker(self):

        logger.info("Passive monitoring worker started.")

        try:
            while not self.stop_event.is_set():

                try:
                    adapter = get_active_adapter()

                    if adapter is None:
                        raise RuntimeError(
                            "No active network adapter found."
                        )

                    local_ip = adapter["ip"]

                    registry = None
                    if not self.attribution_failed.is_set():
                        registry = self.probe_registry
                    stats = capture_traffic(
                        local_ip=local_ip,
                        duration=self.capture_duration,
                        registry=registry
                    )
                    if self.attribution_failed.is_set():
                        stats.attribution = None

                    capture_id = save_traffic_capture(
                        local_ip,
                        stats
                    )

                    duration = max(
                        stats.duration,
                        0.001
                    )

                    mbps = (
                        stats.total_bytes * 8
                        / duration / 1_000_000
                    )

                    logger.info(
                        "Capture %d saved | "
                        "Packets: %d | "
                        "Traffic: %.3f Mbps | "
                        "Flows: %d",
                        capture_id,
                        stats.packets,
                        mbps,
                        len(stats.flows)
                    )

                    detections = evaluate_traffic(
                        capture_id
                    )

                    logger.info(
                        "Capture %d evaluated | "
                        "Anomalies: %d",
                        capture_id,
                        len(detections)
                    )
                    if stats.attribution is not None:
                        try:
                            compare_traffic_attribution(capture_id)
                        except Exception:
                            logger.exception(
                                "Capture %d attribution comparison failed.",
                                capture_id,
                            )

                except Exception:
                    logger.exception(
                        "Passive monitoring cycle failed."
                    )

                    self.stop_event.wait(
                        CONFIG.service.retry_delay_seconds
                    )

        finally:
            logger.info(
                "Passive monitoring worker stopped."
            )

    def start(self):

        if any(
            thread.is_alive()
            for thread in self.threads
        ):
            raise RuntimeError(
                "Monitoring service is already running."
            )

        configure_database()

        self.stop_event.clear()
        self.attribution_failed.clear()
        self.probe_registry = ProbeRegistry()
        try:
            self.probe_sender = WindowsEchoSender()
        except (OSError, AttributeError):
            self.disable_attribution()

        self.threads = [
            threading.Thread(
                target=self.active_worker,
                name="ActiveMonitor",
                daemon=False
            ),

            threading.Thread(
                target=self.passive_worker,
                name="PassiveMonitor",
                daemon=False
            )
        ]

        logger.info(
            "Starting unified monitoring service."
        )

        logger.info(
            "Active scan interval: %d seconds",
            self.scan_interval
        )

        logger.info(
            "Passive capture duration: %d seconds",
            self.capture_duration
        )

        logger.info(
            "Concurrent scan workers: %d",
            self.max_workers
        )

        for thread in self.threads:
            thread.start()

    def stop(self):

        logger.info(
            "Stopping monitoring service..."
        )

        self.stop_event.set()

        for thread in self.threads:
            if thread.is_alive():
                thread.join()

        logger.info(
            "Monitoring service stopped."
        )

    def run(self):

        try:
            self.start()

            while not self.stop_event.wait(CONFIG.service.health_check_interval_seconds):

                if not all(
                    thread.is_alive()
                    for thread in self.threads
                ):
                    logger.error(
                        "A monitoring worker exited "
                        "unexpectedly."
                    )

                    break

        except KeyboardInterrupt:
            logger.info(
                "Shutdown requested by user."
            )

        finally:
            self.stop()


def run_service(
    scan_interval=CONFIG.discovery.scan_interval,
    capture_duration=CONFIG.capture.duration_seconds,
    max_workers=CONFIG.discovery.max_workers,
    resolve_names=CONFIG.discovery.resolve_names
):
    service = MonitoringService(
        scan_interval=scan_interval,
        capture_duration=capture_duration,
        max_workers=max_workers,
        resolve_names=resolve_names
    )

    service.run()
