import { Handle, Position } from '@xyflow/react'
import type { NodeProps } from '@xyflow/react'
import {
  Network,
  Monitor,
  Smartphone,
  Router,
  Cpu,
  Tv,
  Laptop,
} from 'lucide-react'

import {
  statusColors,
  type DeviceNode,
  type NetworkNode,
} from './deviceClassification'

function renderDeviceIcon(type: string) {
  switch (type) {
    case 'router':
      return <Router size={25} />
    case 'phone':
      return <Smartphone size={25} />
    case 'tv':
      return <Tv size={25} />
    case 'laptop':
      return <Laptop size={25} />
    case 'desktop':
      return <Monitor size={25} />
    default:
      return <Cpu size={25} />
  }
}

export function DeviceNodeComponent({
  data,
  selected,
}: NodeProps<DeviceNode>) {
  const color = data.isLocal
    ? '#0284c7'
    : statusColors[data.status]

  return (
    <div
      className="relative w-45 rounded-xl border-2 bg-white px-4 py-4 text-center transition-shadow"
      style={{
        borderColor: selected
          ? color
          : '#dce4e7',
        boxShadow: selected
          ? `0 0 0 4px ${color}25`
          : '0 3px 10px rgba(15,23,42,0.06)',
      }}
    >
      <Handle
        type="target"
        position={data.handlePosition}
        style={{
          opacity: 0,
          pointerEvents: 'none',
        }}
        isConnectable={false}
      />

      <div
        className="absolute right-3 top-3 h-3 w-3 rounded-full border-2 border-white"
        style={{
          background: statusColors[data.status],
          boxShadow: `0 0 0 2px ${statusColors[data.status]}25`,
        }}
      />

      <div
        className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl"
        style={{
          background: `${color}12`,
          color,
        }}
      >
        {renderDeviceIcon(data.deviceType)}
      </div>

      <p
        className="truncate text-sm font-semibold text-slate-700"
        title={data.label}
      >
        {data.label}
      </p>

      <p className="mt-1 font-mono text-xs text-slate-500">
        {data.ip}
      </p>

      <p
        className="mt-2 text-[11px] font-semibold"
        style={{ color }}
      >
        {data.status}
      </p>

      {data.isLocal && (
        <p className="mt-1 text-[10px] font-medium text-sky-600">
          Monitoring host
        </p>
      )}
    </div>
  )
}

export function NetworkNodeComponent({
  data,
}: NodeProps<NetworkNode>) {
  const handles = [
    {
      id: 'top',
      position: Position.Top,
    },
    {
      id: 'bottom',
      position: Position.Bottom,
    },
    {
      id: 'left',
      position: Position.Left,
    },
    {
      id: 'right',
      position: Position.Right,
    },
  ]

  return (
    <div className="w-52.5 rounded-2xl border-2 border-brand-700 bg-brand-800 px-5 py-6 text-center text-white shadow-lg">
      <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-xl bg-white/10">
        <Network size={32} />
      </div>

      <p className="text-base font-bold">
        {data.label}
      </p>

      <p className="mt-2 text-xs text-teal-100">
        {data.description}
      </p>

      {handles.map(handle => (
        <Handle
          key={handle.id}
          id={handle.id}
          type="source"
          position={handle.position}
          style={{
            opacity: 0,
            pointerEvents: 'none',
          }}
          isConnectable={false}
        />
      ))}
    </div>
  )
}
