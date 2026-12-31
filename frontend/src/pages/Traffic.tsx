import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import {
  Activity,
  ArrowDownUp,
  Database,
  Layers,
  Search,
  ArrowDown,
  ArrowUp,
} from 'lucide-react'

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'

import { api } from '../lib/api'

import {
  formatBytes,
  formatDate,
  formatRate,
  formatTime,
} from '../lib/format'

import MetricCard from '../components/MetricCard'
import StatusBadge from '../components/StatusBadge'

type SortField =
  | 'source_ip'
  | 'destination_ip'
  | 'protocol'
  | 'total_bytes'

function SortHeader({
  field,
  label,
  sortField,
  ascending,
  onSort,
}: {
  field: SortField
  label: string
  sortField: SortField
  ascending: boolean
  onSort: (field: SortField) => void
}) {
  return (
    <button
      className="flex items-center gap-2"
      onClick={() => onSort(field)}
    >
      {label}

      {sortField === field && (
        ascending
          ? <ArrowUp size={12} />
          : <ArrowDown size={12} />
      )}
    </button>
  )
}

export default function Traffic() {
  const [selectedId, setSelectedId] =
    useState<number | null>(null)

  const [search, setSearch] = useState('')
  const [protocolFilter, setProtocolFilter] =
    useState('all')

  const [sortField, setSortField] =
    useState<SortField>('total_bytes')

  const [ascending, setAscending] = useState(false)

  const traffic = useQuery({
    queryKey: ['traffic', 100],
    queryFn: () => api.traffic(100),
    refetchInterval: 5000,
  })

  const captures = traffic.data ?? []

  const selectedCapture =
    captures.find(capture => capture.id === selectedId)
    ?? captures[0]

  const captureId = selectedCapture?.id

  const protocols = useQuery({
    queryKey: ['protocols', captureId],
    queryFn: () => api.protocols(captureId!),
    enabled: captureId != null,
  })

  const flows = useQuery({
    queryKey: ['flows', captureId],
    queryFn: () => api.flows(captureId!),
    enabled: captureId != null,
  })

  const chartData = [...captures]
    .reverse()
    .map(capture => {
      const duration = capture.duration_seconds

      return {
        id: capture.id,
        time: formatTime(capture.timestamp),
        inbound: duration > 0
          ? capture.inbound_bytes * 8 / duration / 1000
          : null,
        outbound: duration > 0
          ? capture.outbound_bytes * 8 / duration / 1000
          : null,
        other: duration > 0
          ? capture.other_bytes * 8 / duration / 1000
          : null,
      }
    })

  const protocolData = protocols.data ?? []

  const totalProtocolPackets = protocolData.reduce(
    (sum, protocol) => sum + protocol.packets,
    0,
  )

  const flowData = flows.data ?? []

  const availableProtocols = [
    ...new Set(flowData.map(flow => flow.protocol)),
  ].sort()

  const filteredFlows = flowData
    .filter(flow => {
      const query = search.trim().toLowerCase()

      const matchesSearch = [
        flow.source_ip,
        flow.destination_ip,
        String(flow.source_port),
        String(flow.destination_port),
        flow.protocol,
      ].some(value =>
        value.toLowerCase().includes(query),
      )

      return matchesSearch && (
        protocolFilter === 'all' ||
        flow.protocol === protocolFilter
      )
    })
    .sort((a, b) => {
      const first = a[sortField]
      const second = b[sortField]

      const comparison =
        typeof first === 'number' &&
        typeof second === 'number'
          ? first - second
          : String(first).localeCompare(
              String(second),
              undefined,
              { numeric: true },
            )

      return ascending ? comparison : -comparison
    })

  function changeSort(field: SortField) {
    if (field === sortField) {
      setAscending(!ascending)
    } else {
      setSortField(field)
      setAscending(field !== 'total_bytes')
    }
  }

  function selectCapture(id: number | null) {
    setSelectedId(id)
    setProtocolFilter('all')
    setSearch('')
  }

  if (traffic.isPending) {
    return (
      <div className="panel">
        Loading traffic telemetry...
      </div>
    )
  }

  if (traffic.isError) {
    return (
      <div className="panel">
        <p className="text-sm text-red-600">
          Unable to load traffic telemetry.
        </p>

        <button
          className="primary-button mt-4"
          onClick={() => traffic.refetch()}
        >
          Retry
        </button>
      </div>
    )
  }

  if (!selectedCapture) {
    return (
      <div className="panel">
        No traffic captures available.
      </div>
    )
  }

  const directions = [
    {
      name: 'Inbound',
      bytes: selectedCapture.inbound_bytes,
      color: '#0d9488',
    },
    {
      name: 'Outbound',
      bytes: selectedCapture.outbound_bytes,
      color: '#64748b',
    },
    {
      name: 'Other',
      bytes: selectedCapture.other_bytes,
      color: '#f59e0b',
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-brand-900">
            Traffic analysis
          </h2>

          <p className="mt-1 text-sm text-slate-500">
            Bandwidth, protocols and observed network flows
          </p>
        </div>

        <select
          className="field"
          aria-label="Select traffic capture"
          value={
            selectedId != null &&
            captures.some(c => c.id === selectedId)
              ? selectedId
              : 'latest'
          }
          onChange={event =>
            selectCapture(
              event.target.value === 'latest'
                ? null
                : Number(event.target.value),
            )
          }
        >
          <option value="latest">
            Follow latest capture
          </option>

          {captures.map(capture => (
            <option
              key={capture.id}
              value={capture.id}
            >
              #{capture.id} · {formatDate(capture.timestamp)}
            </option>
          ))}
        </select>
      </div>

      <div className="rounded-lg border border-brand-200 bg-brand-50 px-4 py-3 text-xs text-brand-800">
        Capture #{selectedCapture.id}
        {' · '}
        {formatDate(selectedCapture.timestamp)}
        {' · '}
        {selectedCapture.duration_seconds.toFixed(2)} seconds
        {' · '}
        Monitoring host: {selectedCapture.local_ip}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Average throughput"
          value={formatRate(selectedCapture.mbps)}
          description="Selected capture"
          icon={ArrowDownUp}
        />

        <MetricCard
          label="Packet rate"
          value={
            selectedCapture.packets_per_second == null
              ? '—'
              : `${selectedCapture.packets_per_second.toFixed(1)} pps`
          }
          description="Average packets per second"
          icon={Activity}
          tone="green"
        />

        <MetricCard
          label="Data captured"
          value={formatBytes(selectedCapture.total_bytes)}
          description="Observed packet bytes"
          icon={Database}
          tone="blue"
        />

        <MetricCard
          label="Total packets"
          value={selectedCapture.packets.toLocaleString()}
          description="Packets in selected capture"
          icon={Layers}
        />
      </div>

      <section className="panel">
        <div className="mb-6">
          <h3 className="font-semibold text-brand-900">
            Historical network throughput
          </h3>

          <p className="mt-1 text-xs text-slate-500">
            Average Kbps per capture · Last {captures.length} captures
          </p>
        </div>

        <ResponsiveContainer width="100%" height={320}>
          <AreaChart data={chartData}>
            <CartesianGrid
              stroke="#e2e8f0"
              vertical={false}
              strokeDasharray="3 3"
            />

            <XAxis
              dataKey="time"
              tick={{ fontSize: 11, fill: '#64748b' }}
              tickLine={false}
              axisLine={false}
              minTickGap={40}
            />

            <YAxis
              tick={{ fontSize: 11, fill: '#64748b' }}
              tickLine={false}
              axisLine={false}
              domain={[0, 'auto']}
            />

            <Tooltip />
            <Legend />

            <Area
              type="linear"
              dataKey="inbound"
              name="Inbound Kbps"
              stackId="traffic"
              stroke="#0d9488"
              fill="#14b8a6"
              fillOpacity={0.65}
              isAnimationActive={false}
            />

            <Area
              type="linear"
              dataKey="outbound"
              name="Outbound Kbps"
              stackId="traffic"
              stroke="#64748b"
              fill="#94a3b8"
              fillOpacity={0.65}
              isAnimationActive={false}
            />

            <Area
              type="linear"
              dataKey="other"
              name="Other Kbps"
              stackId="traffic"
              stroke="#d97706"
              fill="#f59e0b"
              fillOpacity={0.65}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="panel">
          <h3 className="font-semibold text-brand-900">
            Traffic direction
          </h3>

          <p className="mt-1 text-xs text-slate-500">
            Relative to the monitoring host
          </p>

          <div className="mt-6 flex h-5 overflow-hidden rounded-full bg-slate-100">
            {directions.map(direction => (
              <div
                key={direction.name}
                style={{
                  background: direction.color,
                  width: `${
                    direction.bytes /
                    Math.max(selectedCapture.total_bytes, 1)
                    * 100
                  }%`,
                }}
              />
            ))}
          </div>

          <div className="mt-6 space-y-5">
            {directions.map(direction => {
              const percentage =
                direction.bytes /
                Math.max(selectedCapture.total_bytes, 1)
                * 100

              return (
                <div
                  key={direction.name}
                  className="flex items-center justify-between"
                >
                  <div className="flex items-center gap-3">
                    <span
                      className="h-3 w-3 rounded-sm"
                      style={{ background: direction.color }}
                    />

                    <span className="text-sm">
                      {direction.name}
                    </span>
                  </div>

                  <div className="text-right">
                    <p className="text-sm font-semibold">
                      {formatBytes(direction.bytes)}
                    </p>

                    <p className="text-xs text-slate-500">
                      {percentage.toFixed(1)}%
                    </p>
                  </div>
                </div>
              )
            })}
          </div>
        </section>

        <section className="panel">
          <h3 className="font-semibold text-brand-900">
            Protocol distribution
          </h3>

          <p className="mt-1 text-xs text-slate-500">
            Packet classification
          </p>

          <div className="mt-6 space-y-4">
            {protocols.isPending ? (
              <p className="text-sm text-slate-500">
                Loading protocols...
              </p>
            ) : protocols.isError ? (
              <p className="text-sm text-red-600">
                Unable to load protocols.
              </p>
            ) : protocolData.length === 0 ? (
              <p className="text-sm text-slate-500">
                No protocols recorded.
              </p>
            ) : protocolData.map(protocol => {
              const percentage =
                protocol.packets /
                Math.max(totalProtocolPackets, 1)
                * 100

              return (
                <div key={protocol.protocol}>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="font-medium">
                      {protocol.protocol}
                    </span>

                    <span className="text-slate-500">
                      {protocol.packets.toLocaleString()}
                      {' · '}
                      {percentage.toFixed(1)}%
                    </span>
                  </div>

                  <div className="h-2 rounded-full bg-slate-100">
                    <div
                      className="h-2 rounded-full bg-brand-600"
                      style={{ width: `${percentage}%` }}
                    />
                  </div>
                </div>
              )
            })}
          </div>
        </section>
      </div>

      <section className="panel">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h3 className="font-semibold text-brand-900">
              Top network flows
            </h3>

            <p className="mt-1 text-xs text-slate-500">
              Showing {filteredFlows.length} of {flowData.length}
              {' '}returned flows · Maximum 50 per capture
            </p>
          </div>

          <div className="flex flex-wrap gap-3">
            <div className="relative">
              <Search
                size={16}
                aria-hidden="true"
                className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
              />

              <input
                className="field w-64 pl-9"
                aria-label="Search network flows"
                placeholder="Search IP, port, protocol..."
                value={search}
                onChange={event =>
                  setSearch(event.target.value)
                }
              />
            </div>

            <select
              className="field"
              aria-label="Filter flow protocol"
              value={protocolFilter}
              onChange={event =>
                setProtocolFilter(event.target.value)
              }
            >
              <option value="all">All protocols</option>

              {protocolFilter !== 'all' &&
                !availableProtocols.includes(protocolFilter) && (
                  <option value={protocolFilter}>
                    {protocolFilter} (0)
                  </option>
                )}

              {availableProtocols.map(protocol => (
                <option
                  key={protocol}
                  value={protocol}
                >
                  {protocol}
                </option>
              ))}
            </select>
          </div>
        </div>

        {flows.isPending ? (
          <p className="text-sm text-slate-500">
            Loading network flows...
          </p>
        ) : flows.isError ? (
          <p className="text-sm text-red-600">
            Unable to load network flows.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th
                    aria-sort={
                      sortField === 'source_ip'
                        ? ascending
                          ? 'ascending'
                          : 'descending'
                        : 'none'
                    }
                  >
                    <SortHeader
                      field="source_ip"
                      label="Source address"
                      sortField={sortField}
                      ascending={ascending}
                      onSort={changeSort}
                    />
                  </th>

                  <th>Source port</th>

                  <th
                    aria-sort={
                      sortField === 'destination_ip'
                        ? ascending
                          ? 'ascending'
                          : 'descending'
                        : 'none'
                    }
                  >
                    <SortHeader
                      field="destination_ip"
                      label="Destination address"
                      sortField={sortField}
                      ascending={ascending}
                      onSort={changeSort}
                    />
                  </th>

                  <th>Destination port</th>

                  <th
                    aria-sort={
                      sortField === 'protocol'
                        ? ascending
                          ? 'ascending'
                          : 'descending'
                        : 'none'
                    }
                  >
                    <SortHeader
                      field="protocol"
                      label="Protocol"
                      sortField={sortField}
                      ascending={ascending}
                      onSort={changeSort}
                    />
                  </th>

                  <th
                    aria-sort={
                      sortField === 'total_bytes'
                        ? ascending
                          ? 'ascending'
                          : 'descending'
                        : 'none'
                    }
                  >
                    <SortHeader
                      field="total_bytes"
                      label="Data transferred"
                      sortField={sortField}
                      ascending={ascending}
                      onSort={changeSort}
                    />
                  </th>
                </tr>
              </thead>

              <tbody>
                {filteredFlows.map(flow => (
                  <tr key={flow.id}>
                    <td className="whitespace-nowrap font-mono">
                      {flow.source_ip}
                    </td>

                    <td className="font-mono">
                      {flow.source_port || '—'}
                    </td>

                    <td className="whitespace-nowrap font-mono">
                      {flow.destination_ip}
                    </td>

                    <td className="font-mono">
                      {flow.destination_port || '—'}
                    </td>

                    <td>
                      <StatusBadge value={flow.protocol} />
                    </td>

                    <td className="whitespace-nowrap font-semibold">
                      {formatBytes(flow.total_bytes)}
                    </td>
                  </tr>
                ))}

                {filteredFlows.length === 0 && (
                  <tr>
                    <td
                      colSpan={6}
                      className="py-8 text-center text-slate-500"
                    >
                      No matching flows found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <p className="text-xs leading-relaxed text-slate-500">
        Traffic statistics represent packets visible to the
        monitoring adapter, not necessarily all traffic across
        the network. Flows are directional observations rather
        than complete network sessions. Throughput values are
        capture-window averages.
      </p>
    </div>
  )
}