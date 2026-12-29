import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  Handle,
  Position,
  Panel,
  useNodesState,
} from '@xyflow/react'

import type {
  Node,
  Edge,
  NodeProps,
} from '@xyflow/react'

import '@xyflow/react/dist/style.css'

import {
  Network,
  Monitor,
  Smartphone,
  Router,
  Cpu,
  Tv,
  Laptop,
  Search,
  Activity,
  Radio,
  RotateCcw,
  X,
  Map as MapIcon,
  Maximize,
} from 'lucide-react'

import { api } from '../lib/api'
import type { Asset, ScanDevice } from '../lib/types'
import { formatDate } from '../lib/format'
import MetricCard from '../components/MetricCard'
import StatusBadge from '../components/StatusBadge'

type DeviceStatus =
  | 'Responsive'
  | 'ARP observed'
  | 'Observed'
  | 'Not observed'
  | 'Unknown'

type DeviceNodeData = {
  label: string
  ip: string
  status: DeviceStatus
  isLocal: boolean
  deviceType: string
  assetId: number
  handlePosition: Position
}

type DeviceNode = Node<DeviceNodeData, 'device'>

type NetworkNode = Node<
  {
    label: string
    description: string
  },
  'network'
>

type TopologyNode = DeviceNode | NetworkNode

const statusColors: Record<DeviceStatus, string> = {
  Responsive: '#0d9488',
  'ARP observed': '#d97706',
  Observed: '#64748b',
  'Not observed': '#94a3b8',
  Unknown: '#94a3b8',
}

function getDeviceName(asset: Asset) {
  return (
    asset.custom_label ||
    asset.hostname ||
    asset.current_ip
  )
}

function getDeviceType(asset: Asset) {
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

function getDeviceIcon(type: string) {
  switch (type) {
    case 'router':
      return Router
    case 'phone':
      return Smartphone
    case 'tv':
      return Tv
    case 'laptop':
      return Laptop
    case 'desktop':
      return Monitor
    default:
      return Cpu
  }
}

function getHandlePosition(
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

function getSourceHandle(position: Position) {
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

function DeviceNodeComponent({
  data,
  selected,
}: NodeProps<DeviceNode>) {
  const Icon = getDeviceIcon(data.deviceType)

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
        <Icon size={25} />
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

function NetworkNodeComponent({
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

const nodeTypes = {
  device: DeviceNodeComponent,
  network: NetworkNodeComponent,
}

export default function Topology() {
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')

  const [selectedAssetId, setSelectedAssetId] =
    useState<number | null>(null)

  const [layoutVersion, setLayoutVersion] =
    useState(0)

  const [showMiniMap, setShowMiniMap] =
    useState(false)

  const assets = useQuery({
    queryKey: ['assets'],
    queryFn: api.assets,
    refetchInterval: 5000,
  })

  const overview = useQuery({
    queryKey: ['overview'],
    queryFn: api.overview,
    refetchInterval: 5000,
  })

  const latestScan = overview.data?.latest_scan
  const scanId = latestScan?.id

  const observations = useQuery({
    queryKey: ['scan-devices', scanId],
    queryFn: () => api.scanDevices(scanId!),
    enabled: scanId != null,
  })

  const statusAvailable =
    Boolean(latestScan) &&
    !overview.isError &&
    observations.isSuccess &&
    !observations.isError

  const observationMap = useMemo(() => {
    const map = new Map<string, ScanDevice>()

    for (const device of observations.data ?? []) {
      if (device.mac_address) {
        map.set(
          device.mac_address.toLowerCase(),
          device,
        )
      }
    }

    return map
  }, [observations.data])

  const deviceRecords = useMemo(() => {
    return (assets.data ?? [])
      .filter(asset =>
        latestScan
          ? asset.network_scope === latestScan.local_ip
          : true,
      )
      .map(asset => {
        const observation = observationMap.get(
          asset.mac_address.toLowerCase(),
        )

        let status: DeviceStatus = 'Unknown'

        if (statusAvailable) {
          if (!observation) {
            status = 'Not observed'
          } else if (observation.icmp_responsive) {
            status = 'Responsive'
          } else if (observation.arp_observed) {
            status = 'ARP observed'
          } else {
            status = 'Observed'
          }
        }

        return {
          asset,
          observation,
          status,
          name: getDeviceName(asset),
          type: getDeviceType(asset),
        }
      })
      .sort((a, b) =>
        a.asset.id - b.asset.id,
      )
  }, [
    assets.data,
    latestScan,
    observationMap,
    statusAvailable,
  ])

  const visibleDevices = useMemo(() => {
    const query = search.trim().toLowerCase()

    return deviceRecords.filter(device => {
      const matchesSearch = [
        device.name,
        device.asset.current_ip,
        device.asset.mac_address,
        device.asset.manufacturer,
        device.asset.hostname,
      ].some(value =>
        value?.toLowerCase().includes(query),
      )

      const matchesFilter =
        filter === 'all' ||
        device.status === filter

      return matchesSearch && matchesFilter
    })
  }, [deviceRecords, search, filter])

  const graph = useMemo(() => {
    const networkId = 'local-network'

    const graphNodes: TopologyNode[] = [
      {
        id: networkId,
        type: 'network',
        position: {
          x: -105,
          y: -85,
        },
        data: {
          label: 'Local network',
          description: latestScan
            ? `Monitor: ${latestScan.local_ip}`
            : 'Discovery group',
        },
        draggable: true,
        selectable: false,
      },
    ]

    const graphEdges: Edge[] = []

    const count = visibleDevices.length

    const radius = Math.max(
      340,
      count * 245 / (2 * Math.PI),
    )

    visibleDevices.forEach((device, index) => {
      const angle =
        (index / Math.max(count, 1)) *
        2 *
        Math.PI -
        Math.PI / 2

      const x = Math.cos(angle) * radius
      const y = Math.sin(angle) * radius

      const handlePosition =
        getHandlePosition(x, y)

      const id = `asset-${device.asset.id}`

      graphNodes.push({
        id,
        type: 'device',
        position: {
          x: x - 90,
          y: y - 80,
        },
        data: {
          label: device.name,
          ip: device.asset.current_ip,
          status: device.status,
          isLocal: Boolean(device.asset.is_local),
          deviceType: device.type,
          assetId: device.asset.id,
          handlePosition,
        },
      })

      graphEdges.push({
        id: `membership-${device.asset.id}`,
        source: networkId,
        sourceHandle: getSourceHandle(
          handlePosition,
        ),
        target: id,
        type: 'straight',
        selectable: false,
        animated: false,
        style: {
          stroke: statusColors[device.status],
          strokeWidth: 1.5,
          strokeDasharray: '6 5',
          opacity: 0.45,
        },
      })
    })

    return {
      nodes: graphNodes,
      edges: graphEdges,
    }
  }, [visibleDevices, latestScan])

  const [nodes, setNodes, onNodesChange] =
    useNodesState<TopologyNode>([])

  const [flowInstance, setFlowInstance] =
    useState<{
      fitView: (
        options?: {
          padding?: number
          duration?: number
        },
      ) => Promise<boolean>
    } | null>(null)

  useEffect(() => {
    setNodes(previous => {
      const positions = new Map(
        previous.map(node => [
          node.id,
          node.position,
        ]),
      )

      return graph.nodes.map(node => ({
        ...node,
        position:
          positions.get(node.id) ??
          node.position,
        selected:
          node.type === 'device' &&
          node.data.assetId === selectedAssetId,
      }))
    })
  }, [graph, selectedAssetId, setNodes])

  useEffect(() => {
    setNodes(
      graph.nodes.map(node => ({
        ...node,
        selected:
          node.type === 'device' &&
          node.data.assetId === selectedAssetId,
      })),
    )

    setLayoutVersion(version => version + 1)

    // Reset the layout only when search or filtering changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, filter])

  function resetLayout() {
    setNodes(
      graph.nodes.map(node => ({
        ...node,
        selected:
          node.type === 'device' &&
          node.data.assetId === selectedAssetId,
      })),
    )

    setLayoutVersion(version => version + 1)
  }

  function fitNetwork() {
    void flowInstance?.fitView({
      padding: 0.15,
      duration: 350,
    })
  }

  const selectedDevice = deviceRecords.find(
    device => device.asset.id === selectedAssetId,
  )

  const responsiveCount = deviceRecords.filter(
    device => device.status === 'Responsive',
  ).length

  const arpCount = deviceRecords.filter(
    device => device.status === 'ARP observed',
  ).length

  const missingCount = deviceRecords.filter(
    device => device.status === 'Not observed',
  ).length

  if (assets.isPending) {
    return (
      <div className="panel">
        Loading network topology...
      </div>
    )
  }

  if (assets.isError) {
    return (
      <div className="panel">
        <p className="text-sm text-red-600">
          Unable to load network assets.
        </p>

        <button
          className="primary-button mt-4"
          onClick={() => assets.refetch()}
        >
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-brand-900">
          Network topology
        </h2>

        <p className="mt-1 text-sm text-slate-500">
          Interactive logical map of discovered network assets
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Registered devices"
          value={deviceRecords.length}
          description="Assets in discovery scope"
          icon={Network}
        />

        <MetricCard
          label="Responsive"
          value={
            statusAvailable
              ? responsiveCount
              : '—'
          }
          description="Responded to latest ICMP scan"
          icon={Activity}
          tone="green"
        />

        <MetricCard
          label="ARP observed"
          value={
            statusAvailable
              ? arpCount
              : '—'
          }
          description="ARP evidence without ICMP response"
          icon={Radio}
          tone="amber"
        />

        <MetricCard
          label="Not observed"
          value={
            statusAvailable
              ? missingCount
              : '—'
          }
          description="Absent from latest observations"
          icon={Monitor}
          tone="blue"
        />
      </div>

      <section className="panel">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h3 className="font-semibold text-brand-900">
              Logical discovery map
            </h3>

            <p className="mt-1 text-xs text-slate-500">
              {visibleDevices.length} visible devices
              {' · '}
              {latestScan
                ? `Scan #${latestScan.id}`
                : 'No completed scan'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="relative">
              <Search
                size={16}
                className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
              />

              <input
                className="field w-56"
                style={{ paddingLeft: '36px' }}
                placeholder="Find a device..."
                aria-label="Search topology"
                value={search}
                onChange={event =>
                  setSearch(event.target.value)
                }
              />
            </div>

            <select
              className="field"
              aria-label="Filter topology status"
              value={filter}
              onChange={event =>
                setFilter(event.target.value)
              }
            >
              <option value="all">
                All devices
              </option>

              <option value="Responsive">
                Responsive
              </option>

              <option value="ARP observed">
                ARP observed
              </option>

              <option value="Observed">
                Observed
              </option>

              <option value="Not observed">
                Not observed
              </option>

              <option value="Unknown">
                Unknown
              </option>
            </select>

            <button
              className="field flex items-center gap-2"
              onClick={resetLayout}
            >
              <RotateCcw size={15} />
              Reset layout
            </button>
          </div>
        </div>

        {!statusAvailable && (
          <p className="mb-4 text-xs text-amber-700">
            Latest observation status is unavailable.
          </p>
        )}

        <div className="grid grid-cols-1 gap-4 2xl:grid-cols-[minmax(0,1fr)_300px]">
          <div
            className="h-180 min-w-0 overflow-hidden rounded-xl border border-slate-200"
            style={{
              backgroundColor: '#f8fafc',
              colorScheme: 'light',
            }}
          >
            <ReactFlow<TopologyNode>
              key={layoutVersion}
              nodes={nodes}
              edges={graph.edges}
              nodeTypes={nodeTypes}
              onNodesChange={onNodesChange}
              onInit={instance =>
                setFlowInstance(instance)
              }
              onNodeClick={(_, node) => {
                if (node.type === 'device') {
                  setSelectedAssetId(
                    node.data.assetId,
                  )
                }
              }}
              onPaneClick={() =>
                setSelectedAssetId(null)
              }
              nodesConnectable={false}
              nodesDraggable
              edgesFocusable={false}
              deleteKeyCode={null}
              minZoom={0.08}
              maxZoom={2.5}
              fitView
              fitViewOptions={{
                padding: 0.15,
              }}
              style={{
                backgroundColor: '#f8fafc',
                colorScheme: 'light',
              }}
            >
              <Background
                gap={24}
                size={1.2}
                color="#cbd5e1"
                style={{
                  backgroundColor: '#f8fafc',
                }}
              />

              <Controls
                showInteractive={false}
              />

              {showMiniMap && (
                <MiniMap<TopologyNode>
                  pannable
                  zoomable
                  maskColor="rgba(148,163,184,0.15)"
                  style={{
                    backgroundColor: '#ffffff',
                    border: '1px solid #dce4e7',
                    borderRadius: '8px',
                    width: 150,
                    height: 110,
                  }}
                  nodeColor={node => {
                    if (node.type === 'network') {
                      return '#115e59'
                    }

                    if (node.type === 'device') {
                      return statusColors[
                        node.data.status
                      ]
                    }

                    return '#94a3b8'
                  }}
                />
              )}

              <Panel position="top-left">
                <div className="rounded-md border border-slate-200 bg-white px-3 py-2 text-[11px] text-slate-500 shadow-sm">
                  Scroll to zoom · Drag to reposition
                </div>
              </Panel>

              <Panel position="top-right">
                <div className="flex gap-2">
                  <button
                    onClick={fitNetwork}
                    title="Fit network to viewport"
                    aria-label="Fit network to viewport"
                    className="flex items-center gap-2 rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600 shadow-sm hover:bg-slate-50"
                  >
                    <Maximize size={14} />
                    Fit
                  </button>

                  <button
                    onClick={() =>
                      setShowMiniMap(value => !value)
                    }
                    aria-pressed={showMiniMap}
                    className={`flex items-center gap-2 rounded-md border px-3 py-2 text-xs shadow-sm ${
                      showMiniMap
                        ? 'border-brand-200 bg-brand-50 text-brand-700'
                        : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    <MapIcon size={14} />
                    Minimap
                  </button>
                </div>
              </Panel>

              {visibleDevices.length === 0 && (
                <Panel position="bottom-center">
                  <div className="rounded-lg border border-slate-200 bg-white px-5 py-3 text-sm text-slate-500 shadow-sm">
                    No devices match the current filters.
                  </div>
                </Panel>
              )}
            </ReactFlow>
          </div>

          <aside className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-brand-900">
                Device inspector
              </h3>

              {selectedDevice && (
                <button
                  aria-label="Close device inspector"
                  onClick={() =>
                    setSelectedAssetId(null)
                  }
                  className="text-slate-400 hover:text-slate-700"
                >
                  <X size={17} />
                </button>
              )}
            </div>

            {!selectedDevice ? (
              <div className="py-10 text-center">
                <Monitor
                  size={36}
                  className="mx-auto mb-4 text-slate-300"
                />

                <p className="text-sm text-slate-500">
                  Select a device on the map to inspect its details.
                </p>
              </div>
            ) : (
              <div className="mt-5">
                <div className="mb-5 rounded-lg border border-brand-100 bg-brand-50 p-4">
                  <p className="wrap-break-word text-sm font-semibold text-brand-900">
                    {selectedDevice.name}
                  </p>

                  <p className="mt-1 font-mono text-xs text-brand-700">
                    {selectedDevice.asset.current_ip}
                  </p>

                  <div className="mt-3 flex flex-wrap gap-2">
                    <StatusBadge
                      value={selectedDevice.status}
                    />

                    {Boolean(
                      selectedDevice.asset.is_local,
                    ) && (
                      <span className="rounded-full bg-sky-100 px-2 py-1 text-[10px] font-semibold text-sky-700">
                        Monitoring host
                      </span>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4 2xl:grid-cols-1">
                  {[
                    [
                      'Asset ID',
                      `#${selectedDevice.asset.id}`,
                    ],
                    [
                      'MAC address',
                      selectedDevice.asset.mac_address,
                    ],
                    [
                      'Hostname',
                      selectedDevice.asset.hostname ??
                        'Unknown',
                    ],
                    [
                      'Manufacturer',
                      selectedDevice.asset.manufacturer ??
                        'Unknown',
                    ],
                    [
                      'Inferred device type',
                      selectedDevice.type,
                    ],
                    [
                      'First observed',
                      formatDate(
                        selectedDevice.asset.first_seen,
                      ),
                    ],
                    [
                      'Last observed',
                      formatDate(
                        selectedDevice.asset.last_seen,
                      ),
                    ],
                    [
                      'Total observations',
                      selectedDevice.asset.observations,
                    ],
                    [
                      'Latest ICMP latency',
                      statusAvailable &&
                      selectedDevice.observation
                        ?.latency_ms != null
                        ? `${
                            selectedDevice.observation
                              .latency_ms
                              .toFixed(1)
                          } ms`
                        : '—',
                    ],
                    [
                      'Locally administered MAC',
                      selectedDevice.asset
                        .locally_administered
                        ? 'Yes'
                        : 'No',
                    ],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <p className="text-xs text-slate-500">
                        {label}
                      </p>

                      <p className="mt-1 wrap-break-word text-sm font-medium">
                        {value}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </aside>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-5">
          {Object.entries(statusColors).map(
            ([status, color]) => (
              <div
                key={status}
                className="flex items-center gap-2"
              >
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{
                    background: color,
                  }}
                />

                <span className="text-xs text-slate-500">
                  {status}
                </span>
              </div>
            ),
          )}

          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-sky-600" />

            <span className="text-xs text-slate-500">
              Monitoring host
            </span>
          </div>
        </div>
      </section>

      <p className="text-xs leading-relaxed text-slate-500">
        Dashed edges represent logical discovery-group
        membership, not verified physical network links.
        Device types are inferred from available metadata.
        ARP observations do not guarantee current connectivity.
      </p>
    </div>
  )
}