import os
import sys
import tomllib
from dataclasses import dataclass, field, fields, replace
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit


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
    history_limit: int = 20
    flow_display_limit: int = 20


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
    shutdown_timeout_seconds: int = 35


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


def _loopback(host):
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def _valid_origin(origin):
    try:
        parsed = urlsplit(origin)
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme in ("http", "https")
        and _loopback(parsed.hostname)
        and parsed.username is None
        and not parsed.path
        and not parsed.query
        and not parsed.fragment
        and port != 0
    )


def _setting_value(name, value, default):
    if isinstance(default, tuple):
        if type(value) is list and all(
            type(origin) is str and _valid_origin(origin) for origin in value
        ):
            return tuple(value)
        raise ValueError(f"{name} must be an array of localhost HTTP(S) origins.")
    if type(default) is float and type(value) in (int, float):
        if 0 <= value <= sys.float_info.max:
            return float(value)
    elif type(value) is type(default):
        if type(value) is not int or 1 <= value <= 2**63 - 1:
            return value
    raise ValueError(f"{name} must be a valid {type(default).__name__} value.")


def _validate(config):
    discovery = config.discovery
    if discovery.scan_interval < 10:
        raise ValueError("discovery.scan_interval must be at least 10 seconds.")
    for name in ("max_workers", "hostname_workers"):
        if not 1 <= getattr(discovery, name) <= 64:
            raise ValueError(f"discovery.{name} must be between 1 and 64.")
    if discovery.ping_timeout_ms > 2**31 - 1:
        raise ValueError("discovery.ping_timeout_ms exceeds the Windows ping limit.")
    if not 1 <= config.capture.duration_seconds <= 3600:
        raise ValueError("capture.duration_seconds must be between 1 and 3600.")

    passive = config.passive_detection
    if passive.min_baseline_captures > passive.max_baseline_captures:
        raise ValueError("Passive baseline minimum must not exceed its maximum.")
    if not 0 < passive.min_duration_ratio <= 1 <= passive.max_duration_ratio:
        raise ValueError("Passive duration ratios must be positive and include 1.")
    if not 0.001 <= config.service.database_timeout_seconds <= (2**31 - 1) / 1000:
        raise ValueError("service.database_timeout_seconds exceeds SQLite's timeout range.")
    if not 1 <= config.service.shutdown_timeout_seconds <= 300:
        raise ValueError("service.shutdown_timeout_seconds must be between 1 and 300.")
    if not _loopback(config.api.host):
        raise ValueError("api.host must be a localhost address.")
    if not 1 <= config.api.port <= 65535:
        raise ValueError("api.port must be between 1 and 65535.")


def load_config(path=None):
    defaults = AppConfig()
    if path is None:
        return defaults
    path = Path(path)
    try:
        with path.open("rb") as stream:
            overrides = tomllib.load(stream)
        sections = {item.name for item in fields(defaults)}
        unknown = overrides.keys() - sections
        if unknown:
            raise ValueError(f"Unknown config sections: {', '.join(sorted(unknown))}.")
        configured = {}
        for name, values in overrides.items():
            section = getattr(defaults, name)
            if not isinstance(values, dict):
                raise ValueError(f"{name} must be a TOML table.")
            unknown = values.keys() - {item.name for item in fields(section)}
            if unknown:
                raise ValueError(f"Unknown {name} settings: {', '.join(sorted(unknown))}.")
            configured[name] = replace(section, **{
                key: _setting_value(f"{name}.{key}", value, getattr(section, key))
                for key, value in values.items()
            })
        config = replace(defaults, **configured)
        _validate(config)
        return config
    except (OSError, ValueError) as error:
        raise ValueError(f"Invalid Network Monitor config {path}: {error}") from error


CONFIG = load_config(os.environ.get("NETWORK_MONITOR_CONFIG"))
