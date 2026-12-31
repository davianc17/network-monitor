from config import CONFIG
from database import get_connection
from alerts import create_alert, record_resolved_scan_event, resolve_alert


def detect_device_changes(scan_id, local_ip, devices):
    settings = CONFIG.active_detection
    connection = get_connection()

    try:
        previous_scan = connection.execute("""
            SELECT id
            FROM scans
            WHERE id < ?
            AND local_ip = ?
            ORDER BY id DESC
            LIMIT 1
        """, (scan_id, local_ip)).fetchone()

        # Establish an initial discovery baseline.
        if previous_scan is None:
            return

        with connection:
            for device in devices:
                if not device.mac:
                    continue

                mac = device.mac.lower()

                if settings.detect_new_devices:
                    known_mac = connection.execute("""
                        SELECT 1
                        FROM device_observations d
                        JOIN scans s ON s.id = d.scan_id
                        WHERE LOWER(d.mac_address) = ?
                        AND d.scan_id < ?
                        AND s.local_ip = ?
                        LIMIT 1
                    """, (
                        mac,
                        scan_id,
                        local_ip
                    )).fetchone()

                    if known_mac is None:
                        subject = f"{local_ip}:{mac}"

                        record_resolved_scan_event(
                            "NEW_DEVICE",
                            "info",
                            subject,
                            f"Previously unseen MAC {mac} "
                            f"observed at {device.ip}. "
                            f"This does not establish that "
                            f"the device is unauthorized.",
                            scan_id,
                            connection=connection
                        )

                if settings.detect_mac_changes:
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
                        device.ip,
                        scan_id,
                        local_ip
                    )).fetchone()

                    if previous and previous[0].lower() != mac:
                        subject = f"{local_ip}:{device.ip}"

                        record_resolved_scan_event(
                            "MAC_CHANGED",
                            "medium",
                            subject,
                            f"{device.ip} changed MAC from "
                            f"{previous[0]} to {mac}. "
                            f"Possible causes include DHCP "
                            f"reassignment, device replacement, "
                            f"MAC randomization, or spoofing.",
                            scan_id,
                            connection=connection
                        )

    finally:
        connection.close()


def get_recent_observations(
    connection,
    ip,
    scan_id,
    local_ip,
    limit
):
    return connection.execute("""
        SELECT
            p.responsive,
            p.latency_ms
        FROM scans s
        LEFT JOIN ping_observations p
            ON p.scan_id = s.id
            AND p.ip_address = ?
        WHERE s.id <= ?
        AND s.local_ip = ?
        ORDER BY s.id DESC
        LIMIT ?
    """, (
        ip,
        scan_id,
        local_ip,
        limit
    )).fetchall()


def has_consecutive_observations(
    observations,
    count,
    predicate
):
    if count < 1:
        raise ValueError(
            "Observation count must be positive."
        )

    if len(observations) < count:
        return False

    return all(
        predicate(responsive, latency)
        for responsive, latency in observations[:count]
    )


def was_previously_responsive(
    connection,
    ip,
    scan_id,
    local_ip
):
    row = connection.execute("""
        SELECT 1
        FROM ping_observations p
        JOIN scans s ON s.id = p.scan_id
        WHERE p.ip_address = ?
        AND p.responsive = 1
        AND p.scan_id < ?
        AND s.local_ip = ?
        LIMIT 1
    """, (
        ip,
        scan_id,
        local_ip
    )).fetchone()

    return row is not None


def evaluate_latency(
    result,
    recent,
    subject,
    scan_id,
    *,
    connection=None
):
    settings = CONFIG.active_detection

    if not settings.detect_high_latency:
        return

    threshold = settings.latency_threshold_ms

    confirmation_count = (
        settings.latency_confirmation_scans
    )

    recovery_count = (
        settings.latency_recovery_scans
    )

    # Latency is no longer measurable when a host
    # fails to respond.
    if not result.responsive:
        resolve_alert(
            "HIGH_LATENCY",
            subject,
            connection=connection
        )
        return

    high_latency = has_consecutive_observations(
        recent,
        confirmation_count,
        lambda responsive, latency: (
            responsive == 1
            and latency is not None
            and latency >= threshold
        )
    )

    if high_latency:
        samples = recent[:confirmation_count]

        average = sum(
            latency
            for _, latency in samples
        ) / confirmation_count

        create_alert(
            "HIGH_LATENCY",
            "low",
            subject,
            f"{result.ip} sustained high latency "
            f"across {confirmation_count} scans. "
            f"Average: {average:.1f} ms. "
            f"Threshold: {threshold:.1f} ms. "
            f"This is an operational anomaly, "
            f"not evidence of an attack.",
            scan_id,
            current_value=average,
            threshold=threshold,
            unit="ms",
            connection=connection
        )

        return

    recovered = has_consecutive_observations(
        recent,
        recovery_count,
        lambda responsive, latency: (
            responsive == 1
            and latency is not None
            and latency < threshold
        )
    )

    if recovered:
        resolve_alert(
            "HIGH_LATENCY",
            subject,
            connection=connection
        )


def evaluate_reachability(
    connection,
    result,
    recent,
    subject,
    scan_id,
    local_ip,
    gateway
):
    settings = CONFIG.active_detection

    if not settings.detect_unresponsive_hosts:
        return

    is_gateway = result.ip == gateway

    rule = (
        "GATEWAY_UNRESPONSIVE"
        if is_gateway
        else "HOST_UNRESPONSIVE"
    )

    confirmation_count = (
        settings.unresponsive_confirmation_scans
    )

    recovery_count = (
        settings.responsive_recovery_scans
    )

    recovered = has_consecutive_observations(
        recent,
        recovery_count,
        lambda responsive, latency: responsive == 1
    )

    if recovered:
        resolve_alert(
            rule,
            subject,
            connection=connection
        )
        return

    unresponsive = has_consecutive_observations(
        recent,
        confirmation_count,
        lambda responsive, latency: responsive == 0
    )

    if not unresponsive:
        return

    if not is_gateway:
        previously_responsive = was_previously_responsive(
            connection,
            result.ip,
            scan_id,
            local_ip
        )

        if not previously_responsive:
            return

    severity = "high" if is_gateway else "low"

    description = (
        "Default gateway"
        if is_gateway
        else "Previously responsive host"
    )

    create_alert(
        rule,
        severity,
        subject,
        f"{description} {result.ip} missed "
        f"{confirmation_count} consecutive pings. "
        f"ICMP failure does not necessarily mean "
        f"the device is offline.",
        scan_id,
        current_value=float(confirmation_count),
        threshold=float(confirmation_count),
        unit="observations",
        connection=connection
    )


def detect_network_conditions(
    scan_id,
    local_ip,
    results,
    gateway
):
    if not results:
        return
    settings = CONFIG.active_detection

    history_limit = max(
        settings.latency_confirmation_scans,
        settings.latency_recovery_scans,
        settings.unresponsive_confirmation_scans,
        settings.responsive_recovery_scans
    )

    connection = get_connection()

    try:
        with connection:
            # Historical scans can produce device-change events, but cannot
            # alter current alert state. Reserve the write lock before checking.
            connection.execute("BEGIN IMMEDIATE")
            latest_scan = connection.execute("""
                SELECT MAX(id) FROM scans WHERE local_ip = ?
            """, (local_ip,)).fetchone()[0]
            if scan_id != latest_scan:
                return

            for result in results:
                # Preserve existing network-scoped alert identities.
                subject = f"{local_ip}:{result.ip}"

                recent = get_recent_observations(
                    connection,
                    result.ip,
                    scan_id,
                    local_ip,
                    history_limit
                )

                if not recent:
                    continue

                evaluate_latency(
                    result,
                    recent,
                    subject,
                    scan_id,
                    connection=connection
                )

                evaluate_reachability(
                    connection,
                    result,
                    recent,
                    subject,
                    scan_id,
                    local_ip,
                    gateway
                )

    finally:
        connection.close()


def evaluate_scan(
    scan_id,
    local_ip,
    results,
    devices,
    gateway
):
    detect_device_changes(
        scan_id,
        local_ip,
        devices
    )

    detect_network_conditions(
        scan_id,
        local_ip,
        results,
        gateway
    )
