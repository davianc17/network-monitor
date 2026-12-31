import { Position } from '@xyflow/react'
import type { Node } from '@xyflow/react'
import type { Asset } from '../../lib/types'

export type DeviceStatus =
  | 'Responsive'
  | 'ARP observed'
  | 'Observed'
  | 'Not observed'
  | 'Unknown'

export type DeviceNodeData = {
  label: string
  ip: string
  status: DeviceStatus
  isLocal: boolean
  deviceType: string
  assetId: number
  handlePosition: Position
}

export type DeviceNode = Node<DeviceNodeData, 'device'>

export type NetworkNode = Node<
  {
    label: string
    description: string
  },
  'network'
>

export type TopologyNode = DeviceNode | NetworkNode

export const statusColors: Record<DeviceStatus, string> = {
  Responsive: '#0d9488',
  'ARP observed': '#d97706',
  Observed: '#64748b',
  'Not observed': '#94a3b8',
  Unknown: '#94a3b8',
}

export function getDeviceName(asset: Asset) {
  return (
    asset.custom_label ||
    asset.hostname ||
    asset.current_ip
  )
}

export function getDeviceType(asset: Asset) {
  const name = [
    asset.hostname,
    asset.custom_label,
    asset.manufacturer,
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()

  if (asset.is_local) return 'desktop'

  if (/router|gateway|gt-ax|rt-ax/.test(name)) {
    return 'router'
  }

  if (/iphone|android|phone|pixel/.test(name)) {
    return 'phone'
  }

  if (/roku|television|smart.?tv/.test(name)) {
    return 'tv'
  }

  if (/macbook|laptop|notebook/.test(name)) {
    return 'laptop'
  }

  if (/desktop|gamingpc|gaming.?pc/.test(name)) {
    return 'desktop'
  }

  if (/ring|purifier|iot|sensor/.test(name)) {
    return 'iot'
  }

  return 'unknown'
}

export function getHandlePosition(
  x: number,
  y: number,
): Position {
  if (Math.abs(x) > Math.abs(y)) {
    return x > 0
      ? Position.Left
      : Position.Right
  }

  return y > 0
    ? Position.Top
    : Position.Bottom
}

export function getSourceHandle(position: Position) {
  switch (position) {
    case Position.Top:
      return 'bottom'
    case Position.Bottom:
      return 'top'
    case Position.Left:
      return 'right'
    case Position.Right:
      return 'left'
  }
}
