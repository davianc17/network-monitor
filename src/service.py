import logging
import threading
import time

from database import configure_database
from monitor import run_scan
from capture import capture_traffic
from network_config import get_active_adapter
from traffic_database import save_traffic_capture
from traffic_detection import evaluate_traffic

logger = logging.getLogger(__name__)

ERROR_RETRY_DELAY = 5


class MonitoringService:

    def __init__(
        self,
        scan_interval=60,
        capture_duration=30,
        max_workers=32,
        resolve_names=False
    ):
        self.scan_interval = scan_interval
        self.capture_duration = capture_duration
        self.max_workers = max_workers
        self.resolve_names = resolve_names

        self.stop_event = threading.Event()
        self.threads = []

    def active_worker(self):

        logger.info("Active monitoring worker started.")

        try:
            while not self.stop_event.is_set():

                start = time.monotonic()

                try:
                    run_scan(
                        max_workers=self.max_workers,
                        resolve_names=self.resolve_names
                    )

                except Exception:
                    logger.exception(
                        "Active monitoring cycle failed."
                    )

                    self.stop_event.wait(
                        ERROR_RETRY_DELAY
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

                    stats = capture_traffic(
                        local_ip=local_ip,
                        duration=self.capture_duration
                    )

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

                except Exception:
                    logger.exception(
                        "Passive monitoring cycle failed."
                    )

                    self.stop_event.wait(
                        ERROR_RETRY_DELAY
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

            while not self.stop_event.wait(1):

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
    scan_interval=60,
    capture_duration=30,
    max_workers=32,
    resolve_names=False
):
    service = MonitoringService(
        scan_interval=scan_interval,
        capture_duration=capture_duration,
        max_workers=max_workers,
        resolve_names=resolve_names
    )

    service.run()