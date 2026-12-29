from database import get_connection
from alerts import create_alert, resolve_alert


LATENCY_THRESHOLD = 150
CONSECUTIVE_SCANS = 3


def detect_device_changes(scan_id, local_ip, devices):
    connection = get_connection()

    try:
        previous_scan = connection.execute("""
            SELECT id
            FROM scans
            WHERE id < ? AND local_ip = ?
            ORDER BY id DESC
            LIMIT 1
        """, (scan_id, local_ip)).fetchone()

        # Establish an initial baseline.
        if previous_scan is None:
            return

        for device in devices:
            if not device.mac:
                continue

            known_mac = connection.execute("""
                SELECT 1
                FROM device_observations d
                JOIN scans s ON s.id = d.scan_id
                WHERE d.mac_address = ?
                AND d.scan_id < ?
                AND s.local_ip = ?
                LIMIT 1
            """, (
                device.mac, scan_id, local_ip
            )).fetchone()

            if known_mac is None:
                subject = f"{local_ip}:{device.mac}"

                create_alert(
                    "NEW_DEVICE",
                    "info",
                    subject,
                    f"Previously unseen MAC {device.mac} "
                    f"observed at {device.ip}",
                    scan_id
                )

                # Discovery is a one-time event.
                resolve_alert("NEW_DEVICE", subject)

            previous = connection.execute("""
                SELECT d.mac_address
                FROM device_observations d
                JOIN scans s ON s.id = d.scan_id
                WHERE d.ip_address = ?
                AND d.scan_id < ?
                AND s.local_ip = ?
                AND d.mac_address IS NOT NULL
                ORDER BY d.scan_id DESC
                LIMIT 1
            """, (
                device.ip, scan_id, local_ip
            )).fetchone()

            if previous and previous[0] != device.mac:
                subject = f"{local_ip}:{device.ip}"

                create_alert(
                    "MAC_CHANGED",
                    "medium",
                    subject,
                    f"{device.ip} changed MAC from "
                    f"{previous[0]} to {device.mac}",
                    scan_id
                )

                # Preserve this as a completed event.
                resolve_alert("MAC_CHANGED", subject)

    finally:
        connection.close()


def get_recent_observations(
    connection, ip, scan_id, local_ip
):
    return connection.execute("""
        SELECT p.responsive, p.latency_ms
        FROM ping_observations p
        JOIN scans s ON s.id = p.scan_id
        WHERE p.ip_address = ?
        AND p.scan_id <= ?
        AND s.local_ip = ?
        ORDER BY p.scan_id DESC
        LIMIT ?
    """, (
        ip,
        scan_id,
        local_ip,
        CONSECUTIVE_SCANS
    )).fetchall()


def detect_network_conditions(
    scan_id, local_ip, results, gateway
):
    connection = get_connection()

    try:
        for result in results:
            subject = f"{local_ip}:{result.ip}"

            recent = get_recent_observations(
                connection,
                result.ip,
                scan_id,
                local_ip
            )

            if len(recent) < CONSECUTIVE_SCANS:
                continue

            high_latency = all(
                responsive
                and latency is not None
                and latency >= LATENCY_THRESHOLD
                for responsive, latency in recent
            )

            if high_latency:
                average = sum(
                    row[1] for row in recent
                ) / len(recent)

                create_alert(
                    "HIGH_LATENCY",
                    "low",
                    subject,
                    f"{result.ip} sustained high latency. "
                    f"Recent average: {average:.1f} ms",
                    scan_id
                )

            elif (
                result.responsive
                and result.latency_ms is not None
                and result.latency_ms < LATENCY_THRESHOLD
            ):
                resolve_alert("HIGH_LATENCY", subject)

            rule = (
                "GATEWAY_UNRESPONSIVE"
                if result.ip == gateway
                else "HOST_UNRESPONSIVE"
            )

            if result.responsive:
                resolve_alert(rule, subject)
                continue

            if not all(
                not row[0] for row in recent
            ):
                continue

            previously_responsive = connection.execute("""
                SELECT 1
                FROM ping_observations p
                JOIN scans s ON s.id = p.scan_id
                WHERE p.ip_address = ?
                AND p.responsive = 1
                AND p.scan_id < ?
                AND s.local_ip = ?
                LIMIT 1
            """, (
                result.ip, scan_id, local_ip
            )).fetchone()

            if previously_responsive or result.ip == gateway:
                create_alert(
                    rule,
                    "high" if result.ip == gateway else "low",
                    subject,
                    f"{result.ip} missed "
                    f"{CONSECUTIVE_SCANS} consecutive pings",
                    scan_id
                )

    finally:
        connection.close()


def evaluate_scan(
    scan_id, local_ip, results, devices, gateway
):
    detect_device_changes(
        scan_id, local_ip, devices
    )

    detect_network_conditions(
        scan_id, local_ip, results, gateway
    )