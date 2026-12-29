import { useQuery } from '@tanstack/react-query'

import {
  Network,
  Activity,
  ArrowDownUp,
  Bell,
  RefreshCw,
  AlertCircle,
} from 'lucide-react'

import {
  AreaChart,
  Area,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'

import { Link } from 'react-router-dom'

import { api } from '../lib/api'

import {
  formatDate,
  formatRate,
  formatTime,
  formatRule,
  formatBytes,
} from '../lib/format'

import MetricCard from '../components/MetricCard'
import StatusBadge from '../components/StatusBadge'

const protocolColors = [
  '#0f766e',
  '#38bdf8',
  '#f59e0b',
  '#818cf8',
  '#94a3b8',
  '#14b8a6',
  '#64748b',
  '#a3e635',
]

export default function Overview() {
  const overview = useQuery({
    queryKey: ['overview'],
    queryFn: api.overview,
    refetchInterval: 5000,
  })

  const traffic = useQuery({
    queryKey: ['traffic', 40],
    queryFn: () => api.traffic(40),
    refetchInterval: 5000,
  })

  const alerts = useQuery({
    queryKey: ['alerts', 'open'],
    queryFn: () => api.alerts('open'),
    refetchInterval: 5000,
  })

  const captureId =
    overview.data?.latest_capture?.id

  const protocols = useQuery({
    queryKey: ['protocols', captureId],
    queryFn: () => api.protocols(captureId!),
    enabled: captureId != null,
  })

  if (overview.isPending) {
    return (
      <div className="panel flex items-center gap-3">
        <RefreshCw
          className="animate-spin text-brand-700"
          size={20}
        />
        Loading network telemetry...
      </div>
    )
  }

  if (overview.isError || !overview.data) {
    return (
      <div className="panel">
        <div className="flex items-center gap-3 text-red-700">
          <AlertCircle size={20} />
          Unable to connect to the Network Monitor API.
        </div>

        <button
          className="primary-button mt-4"
          onClick={() => overview.refetch()}
        >
          Retry connection
        </button>
      </div>
    )
  }

  const data = overview.data
  const latestScan = data.latest_scan
  const latestCapture = data.latest_capture

  const chartData = [...(traffic.data ?? [])]
    .reverse()
    .map(capture => ({
      id: capture.id,
      time: formatTime(capture.timestamp),
      kbps: Number(
        ((capture.mbps ?? 0) * 1000).toFixed(2),
      ),
    }))

  const protocolData = protocols.data ?? []

  const totalProtocolPackets = protocolData.reduce(
    (sum, protocol) => sum + protocol.packets,
    0,
  )

  const recentAlerts = (alerts.data ?? []).slice(0, 5)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-brand-900">
            Network overview
          </h2>

          <p className="mt-1 text-sm text-slate-500">
            Connectivity, traffic and infrastructure events
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-500">
          <RefreshCw
            size={14}
            className={
              overview.isFetching ? 'animate-spin' : ''
            }
          />
          Refreshes every 5 seconds
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Registered assets"
          value={data.registered_assets}
          description="Discovered network inventory"
          icon={Network}
        />

        <MetricCard
          label="Responsive hosts"
          value={latestScan?.responsive_hosts ?? '—'}
          description={
            latestScan
              ? `${latestScan.total_hosts} addresses scanned`
              : 'Waiting for first scan'
          }
          icon={Activity}
          tone="green"
        />

        <MetricCard
          label="Observed throughput"
          value={formatRate(latestCapture?.mbps)}
          description="Latest capture average"
          icon={ArrowDownUp}
          tone="blue"
        />

        <MetricCard
          label="Open events"
          value={data.open_alerts}
          description={`${data.unacknowledged_alerts} unacknowledged`}
          icon={Bell}
          tone="amber"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <section className="panel xl:col-span-2">
          <div className="mb-6 flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-brand-900">
                Network activity
              </h3>

              <p className="mt-1 text-xs text-slate-500">
                Historical throughput · Kbps
              </p>
            </div>

            <span className="text-xs text-slate-400">
              Last {chartData.length} captures
            </span>
          </div>

          {traffic.isError ? (
            <p className="text-sm text-red-600">
              Unable to refresh traffic history.
            </p>
          ) : chartData.length === 0 ? (
            <p className="text-sm text-slate-500">
              No traffic captures available.
            </p>
          ) : (
            <ResponsiveContainer width="100%" height={280}>
              <AreaChart data={chartData}>
                <defs>
                  <linearGradient
                    id="trafficFill"
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >
                    <stop
                      offset="0%"
                      stopColor="#14b8a6"
                      stopOpacity={0.35}
                    />
                    <stop
                      offset="100%"
                      stopColor="#14b8a6"
                      stopOpacity={0.02}
                    />
                  </linearGradient>
                </defs>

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
                  minTickGap={35}
                />

                <YAxis
                  tick={{ fontSize: 11, fill: '#64748b' }}
                  tickLine={false}
                  axisLine={false}
                  domain={[0, 'auto']}
                />

                <Tooltip />

                <Area
                  type="linear"
                  dataKey="kbps"
                  name="Throughput (Kbps)"
                  stroke="#0f766e"
                  strokeWidth={2}
                  fill="url(#trafficFill)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </section>

        <section className="panel">
          <h3 className="font-semibold text-brand-900">
            Protocol distribution
          </h3>

          <p className="mt-1 text-xs text-slate-500">
            Latest capture · packet count
          </p>

          {protocols.isError ? (
            <p className="mt-6 text-sm text-red-600">
              Unable to load protocols.
            </p>
          ) : protocolData.length === 0 ? (
            <p className="mt-6 text-sm text-slate-500">
              No protocol data available.
            </p>
          ) : (
            <>
              <ResponsiveContainer width="100%" height={210}>
                <PieChart>
                  <Pie
                    data={protocolData}
                    dataKey="packets"
                    nameKey="protocol"
                    innerRadius={55}
                    outerRadius={82}
                    paddingAngle={2}
                    isAnimationActive={false}
                  >
                    {protocolData.map((protocol, index) => (
                      <Cell
                        key={protocol.protocol}
                        fill={
                          protocolColors[
                            index % protocolColors.length
                          ]
                        }
                      />
                    ))}
                  </Pie>

                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>

              <div className="space-y-2">
                {protocolData.map((protocol, index) => (
                  <div
                    key={protocol.protocol}
                    className="flex items-center justify-between text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 rounded-sm"
                        style={{
                          background:
                            protocolColors[
                              index % protocolColors.length
                            ],
                        }}
                      />

                      {protocol.protocol}
                    </div>

                    <span className="font-medium text-slate-600">
                      {(
                        protocol.packets /
                        Math.max(totalProtocolPackets, 1) *
                        100
                      ).toFixed(1)}%
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </section>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="panel lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="font-semibold text-brand-900">
              Recent open events
            </h3>

            <Link
              to="/alerts"
              className="text-xs font-semibold text-brand-700"
            >
              View all events
            </Link>
          </div>

          {alerts.isError ? (
            <p className="text-sm text-red-600">
              Unable to load events.
            </p>
          ) : alerts.isPending ? (
            <p className="text-sm text-slate-500">
              Loading events...
            </p>
          ) : recentAlerts.length === 0 ? (
            <p className="text-sm text-slate-500">
              No open events.
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {recentAlerts.map(alert => (
                <div
                  key={alert.id}
                  className="flex items-center gap-4 py-4"
                >
                  <div className="rounded-lg bg-amber-50 p-2.5 text-amber-700">
                    <Bell size={18} />
                  </div>

                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-semibold">
                      {formatRule(alert.rule)}
                    </p>

                    <p className="mt-1 break-all text-xs text-slate-500">
                      {alert.message}
                    </p>
                  </div>

                  <StatusBadge value={alert.severity} />
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="panel">
          <h3 className="mb-5 font-semibold text-brand-900">
            Collection statistics
          </h3>

          <div className="space-y-4 text-sm">
            {[
              ['Total scans', data.total_scans],
              ['Traffic captures', data.total_captures],
              ['Recorded events', data.total_alerts],
              [
                'Latest scan duration',
                latestScan
                  ? `${latestScan.duration_seconds.toFixed(2)} s`
                  : '—',
              ],
              [
                'Latest capture volume',
                latestCapture
                  ? formatBytes(latestCapture.total_bytes)
                  : '—',
              ],
              [
                'Latest packet count',
                latestCapture?.packets.toLocaleString() ?? '—',
              ],
            ].map(([label, value]) => (
              <div
                key={label}
                className="flex justify-between gap-3"
              >
                <span className="text-slate-500">
                  {label}
                </span>

                <span className="font-semibold">
                  {value}
                </span>
              </div>
            ))}
          </div>

          <div className="mt-6 border-t border-slate-100 pt-4">
            <p className="text-xs text-slate-400">
              Last completed scan
            </p>

            <p className="mt-1 text-xs font-medium">
              {formatDate(latestScan?.timestamp)}
            </p>
          </div>
        </section>
      </div>
    </div>
  )
}