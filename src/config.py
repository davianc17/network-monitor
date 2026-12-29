from dataclasses import dataclass, field


@dataclass(frozen=True)
class DiscoveryConfig:
    scan_interval: int = 60
    max_workers: int = 32
    ping_timeout_ms: int = 1000
    resolve_names: bool = False
    hostname_workers: int = 8


@dataclass(frozen=True)
class CaptureConfig:
    duration_seconds: int = 30
    history_limit: int = 100
    flow_display_limit: int = 50


@dataclass(frozen=True)
class ActiveDetectionConfig:
    latency_threshold_ms: float = 150.0
    latency_confirmation_scans: int = 3
    latency_recovery_scans: int = 2

    unresponsive_confirmation_scans: int = 3
    responsive_recovery_scans: int = 2

    detect_new_devices: bool = True
    detect_mac_changes: bool = True
    detect_high_latency: bool = True
    detect_unresponsive_hosts: bool = True


@dataclass(frozen=True)
class PassiveDetectionConfig:
    min_baseline_captures: int = 10
    max_baseline_captures: int = 30

    spike_multiplier: float = 3.0
    mad_multiplier: float = 6.0

    confirmation_captures: int = 2
    recovery_captures: int = 3

    min_bandwidth_mbps: float = 1.0
    min_packet_rate: float = 100.0
    min_outbound_mbps: float = 0.5
    min_flow_rate: float = 2.0

    min_duration_ratio: float = 0.8
    max_duration_ratio: float = 1.2

    detect_bandwidth_spikes: bool = True
    detect_packet_rate_spikes: bool = True
    detect_outbound_spikes: bool = True
    detect_flow_count_spikes: bool = True


@dataclass(frozen=True)
class ServiceConfig:
    retry_delay_seconds: int = 5
    health_check_interval_seconds: int = 1
    database_timeout_seconds: float = 30.0


@dataclass(frozen=True)
class APIConfig:
    host: str = "127.0.0.1"
    port: int = 8000

    allowed_origins: tuple[str, ...] = (
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    )

    max_query_limit: int = 500


@dataclass(frozen=True)
class AppConfig:
    discovery: DiscoveryConfig = field(
        default_factory=DiscoveryConfig
    )

    capture: CaptureConfig = field(
        default_factory=CaptureConfig
    )

    active_detection: ActiveDetectionConfig = field(
        default_factory=ActiveDetectionConfig
    )

    passive_detection: PassiveDetectionConfig = field(
        default_factory=PassiveDetectionConfig
    )

    service: ServiceConfig = field(
        default_factory=ServiceConfig
    )

    api: APIConfig = field(
        default_factory=APIConfig
    )


CONFIG = AppConfig()