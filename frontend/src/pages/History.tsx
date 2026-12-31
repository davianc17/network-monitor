import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import {
  History as HistoryIcon,
  Timer,
  Activity,
  Network,
  Search,
} from 'lucide-react'

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'

import { api } from '../lib/api'
import { formatDate, formatTime } from '../lib/format'
import MetricCard from '../components/MetricCard'
import StatusBadge from '../components/StatusBadge'

export default function History() {
  const [selectedId, setSelectedId] =
    useState<number | null>(null)

  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')

  const scans = useQuery({
    queryKey: ['scans', 100],
    queryFn: () => api.scans(100),
    refetchInterval: 5000,
  })

  const overview = useQuery({
    queryKey: ['overview'],
    queryFn: api.overview,
    refetchInterval: 5000,
  })

  const scanData = scans.data ?? []

  const selectedScan =
    scanData.find(scan => scan.id === selectedId)
    ?? scanData[0]

  const scanId = selectedScan?.id

  const observations = useQuery({
    queryKey: ['scan-devices', scanId],
    queryFn: () => api.scanDevices(scanId!),
    enabled: scanId != null,
  })

  const devices = observations.data ?? []

  const averageDuration = scanData.length
    ? scanData.reduce(
        (sum, scan) => sum + scan.duration_seconds,
        0,
      ) / scanData.length
    : null

  const fastestScan = scanData.length
    ? Math.min(
        ...scanData.map(scan => scan.duration_seconds),
      )
    : null

  const chartData = [...scanData]
    .reverse()
    .map(scan => ({
      id: scan.id,
      time: formatTime(scan.timestamp),
      responsive: scan.responsive_hosts,
      duration: Number(
        scan.duration_seconds.toFixed(2),
      ),
    }))

  function getStatus(device: typeof devices[number]) {
    if (device.icmp_responsive) {
      return 'Responsive'
    }

    if (device.arp_observed) {
      return 'ARP observed'
    }

    return 'Observed'
  }

  const filteredDevices = devices
    .filter(device => {
      const query = search.trim().toLowerCase()

      const matchesSearch = [
        device.ip_address,
        device.mac_address,
        device.hostname,
      ].some(value =>
        value?.toLowerCase().includes(query),
      )

      const matchesFilter =
        filter === 'all' ||
        getStatus(device).toLowerCase() === filter

      return matchesSearch && matchesFilter
    })
    .sort((a, b) =>
      a.ip_address.localeCompare(
        b.ip_address,
        undefined,
        { numeric: true },
      ),
    )

  function selectScan(id: number | null) {
    setSelectedId(id)
    setSearch('')
    setFilter('all')
  }

  if (scans.isPending) {
    return (
      <div className="panel">
        Loading scan history...
      </div>
    )
  }

  if (scans.isError) {
    return (
      <div className="panel">
        <p className="text-sm text-red-600">
          Unable to load scan history.
        </p>

        <button
          className="primary-button mt-4"
          onClick={() => scans.refetch()}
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
          Scan history
        </h2>

        <p className="mt-1 text-sm text-slate-500">
          Historical discovery results and scanning performance
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Total scans"
          value={
            overview.isError
              ? '—'
              : overview.data?.total_scans ?? '—'
          }
          description="Completed discovery scans"
          icon={HistoryIcon}
        />

        <MetricCard
          label="Average scan duration"
          value={
            averageDuration == null
              ? '—'
              : `${averageDuration.toFixed(2)} s`
          }
          description={`Across ${scanData.length} recent scans`}
          icon={Timer}
          tone="blue"
        />

        <MetricCard
          label="Fastest recent scan"
          value={
            fastestScan == null
              ? '—'
              : `${fastestScan.toFixed(2)} s`
          }
          description="Minimum recorded scan duration in loaded history"
          icon={Activity}
          tone="green"
        />

        <MetricCard
          label="Latest responsive hosts"
          value={scanData[0]?.responsive_hosts ?? '—'}
          description="Latest completed scan"
          icon={Network}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <section className="panel">
          <h3 className="font-semibold text-brand-900">
            Host responsiveness
          </h3>

          <p className="mb-6 mt-1 text-xs text-slate-500">
            ICMP-responsive hosts per completed scan
          </p>

          {chartData.length === 0 ? (
            <p className="text-sm text-slate-500">
              No scan history available.
            </p>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={chartData}>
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
                  allowDecimals={false}
                  domain={[0, 'auto']}
                  tick={{ fontSize: 11, fill: '#64748b' }}
                  tickLine={false}
                  axisLine={false}
                />

                <Tooltip />

                <Line
                  type="linear"
                  dataKey="responsive"
                  name="Responsive hosts"
                  stroke="#0d9488"
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 5 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </section>

        <section className="panel">
          <h3 className="font-semibold text-brand-900">
            Scan performance
          </h3>

          <p className="mb-6 mt-1 text-xs text-slate-500">
            Recorded scan duration in seconds
          </p>

          {chartData.length === 0 ? (
            <p className="text-sm text-slate-500">
              No scan history available.
            </p>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={chartData}>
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
                  domain={[0, 'auto']}
                  tick={{ fontSize: 11, fill: '#64748b' }}
                  tickLine={false}
                  axisLine={false}
                />

                <Tooltip />

                <Line
                  type="linear"
                  dataKey="duration"
                  name="Duration (seconds)"
                  stroke="#0284c7"
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 5 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </section>
      </div>

      <section className="panel">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h3 className="font-semibold text-brand-900">
              Completed scans
            </h3>

            <p className="mt-1 text-xs text-slate-500">
              Latest {scanData.length} scans · Select a row to inspect
            </p>
          </div>

          <button
            className="primary-button"
            onClick={() => selectScan(null)}
          >
            Follow latest scan
          </button>
        </div>

        <div className="max-h-[400px] overflow-auto">
          <table className="data-table">
            <thead className="sticky top-0">
              <tr>
                <th>Scan ID</th>
                <th>Completed at</th>
                <th>Monitoring host</th>
                <th>Addresses scanned</th>
                <th>Responsive hosts</th>
                <th>Response rate</th>
                <th>Duration</th>
              </tr>
            </thead>

            <tbody>
              {scanData.map(scan => (
                <tr
                  key={scan.id}
                  className={`cursor-pointer ${
                    scan.id === scanId
                      ? 'bg-brand-50'
                      : ''
                  }`}
                  onClick={() => selectScan(scan.id)}
                >
                  <td>
                    <button
                      className="font-semibold text-brand-700"
                      aria-pressed={scan.id === scanId}
                      onClick={event => {
                        event.stopPropagation()
                        selectScan(scan.id)
                      }}
                    >
                      #{scan.id}
                    </button>
                  </td>

                  <td className="whitespace-nowrap">
                    {formatDate(scan.timestamp)}
                  </td>

                  <td className="font-mono">
                    {scan.local_ip}
                  </td>

                  <td>{scan.total_hosts}</td>

                  <td>{scan.responsive_hosts}</td>

                  <td>
                    {scan.total_hosts > 0
                      ? `${(
                          scan.responsive_hosts /
                          scan.total_hosts * 100
                        ).toFixed(1)}%`
                      : '—'}
                  </td>

                  <td className="whitespace-nowrap">
                    {scan.duration_seconds.toFixed(2)} s
                  </td>
                </tr>
              ))}

              {scanData.length === 0 && (
                <tr>
                  <td
                    colSpan={7}
                    className="text-center text-slate-500"
                  >
                    No completed scans.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {selectedScan && (
        <section className="panel">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h3 className="font-semibold text-brand-900">
                Scan #{selectedScan.id} — Device observations
              </h3>

              <p className="mt-1 text-xs text-slate-500">
                {formatDate(selectedScan.timestamp)}
                {' · '}
                {observations.isSuccess && !observations.isError
                  ? `${devices.length} observed devices`
                  : 'Observation count unavailable'}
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
                  className="field w-56 pl-9"
                  placeholder="Search observations..."
                  aria-label="Search historical observations"
                  value={search}
                  onChange={event =>
                    setSearch(event.target.value)
                  }
                />
              </div>

              <select
                className="field"
                aria-label="Filter observation status"
                value={filter}
                onChange={event =>
                  setFilter(event.target.value)
                }
              >
                <option value="all">All statuses</option>
                <option value="responsive">Responsive</option>
                <option value="arp observed">ARP observed</option>
                <option value="observed">Observed</option>
              </select>
            </div>
          </div>

          {observations.isPending ? (
            <p className="text-sm text-slate-500">
              Loading device observations...
            </p>
          ) : observations.isError ? (
            <p className="text-sm text-red-600">
              Unable to load scan observations.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>IP address</th>
                    <th>MAC address</th>
                    <th>Hostname</th>
                    <th>Status</th>
                    <th>ICMP latency</th>
                    <th>ARP observed</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredDevices.map(device => (
                    <tr key={device.ip_address}>
                      <td className="font-mono">
                        {device.ip_address}
                      </td>

                      <td className="font-mono text-xs">
                        {device.mac_address ?? '—'}
                      </td>

                      <td>{device.hostname ?? 'Unknown'}</td>

                      <td>
                        <StatusBadge
                          value={getStatus(device)}
                        />
                      </td>

                      <td>
                        {device.latency_ms == null
                          ? '—'
                          : `${device.latency_ms.toFixed(1)} ms`}
                      </td>

                      <td>
                        {device.arp_observed ? 'Yes' : 'No'}
                      </td>
                    </tr>
                  ))}

                  {filteredDevices.length === 0 && (
                    <tr>
                      <td
                        colSpan={6}
                        className="text-center text-slate-500"
                      >
                        No matching observations.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      <p className="text-xs leading-relaxed text-slate-500">
        Historical observations represent conditions at the
        time of each scan. ICMP response rates do not measure
        network availability, and ARP observations do not
        guarantee device connectivity.
      </p>
    </div>
  )
}