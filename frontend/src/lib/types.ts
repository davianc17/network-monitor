export interface Scan {
  id: number
  timestamp: string
  duration_seconds: number
  local_ip: string
  total_hosts: number
  responsive_hosts: number
}

export interface Capture {
  id: number
  timestamp: string
  local_ip: string
  duration_seconds: number
  packets: number
  total_bytes: number
  inbound_bytes: number
  outbound_bytes: number
  other_bytes: number
  mbps: number | null
  packets_per_second: number | null
}

export interface Asset {
  id: number
  network_scope: string
  mac_address: string
  current_ip: string
  hostname: string | null
  manufacturer: string | null
  custom_label: string | null
  locally_administered: number
  is_local: number
  first_seen: string
  last_seen: string
  observations: number
  last_scan_id: number
}

export interface Alert {
  id: number
  rule: string
  severity: string
  subject: string
  message: string
  source: 'active' | 'passive'
  status: 'open' | 'resolved'
  first_seen: string
  last_seen: string
  resolved_at: string | null
  acknowledged_at: string | null
  occurrences: number
  scan_id: number | null
  capture_id: number | null
  current_value: number | null
  baseline_value: number | null
  threshold: number | null
  unit: string | null
  baseline_samples: number | null
}

export interface Overview {
  registered_assets: number
  total_scans: number
  total_captures: number
  total_alerts: number
  open_alerts: number
  unacknowledged_alerts: number
  latest_scan: Scan | null
  latest_capture: Capture | null
}

export interface Protocol {
  protocol: string
  packets: number
}

export interface Flow {
  id: number
  capture_id: number
  source_ip: string
  destination_ip: string
  source_port: number
  destination_port: number
  protocol: string
  total_bytes: number
}

export interface ScanDevice {
  ip_address: string
  mac_address: string | null
  hostname: string | null
  arp_observed: number
  icmp_responsive: number | null
  latency_ms: number | null
}

export interface Health {
  status: string
  database: string
  version: string
}

export interface MonitorStatus {
  liveness: 'alive'
  readiness: 'ready' | 'unavailable'
  version: string
  active: CollectionStatus
  passive: CollectionStatus
}

interface CollectionStatus {
  state: 'fresh' | 'stale' | 'starting' | 'unavailable'
  last_seen: string | null
}
