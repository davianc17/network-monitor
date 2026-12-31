import { useState } from 'react'
import {
  useQuery,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'

import {
  Monitor,
  Network,
  Search,
  Pencil,
  Check,
  X,
  Fingerprint,
  Activity,
} from 'lucide-react'

import { api } from '../lib/api'
import type { Asset } from '../lib/types'
import { formatDate } from '../lib/format'
import MetricCard from '../components/MetricCard'
import StatusBadge from '../components/StatusBadge'

export default function Devices() {
  const queryClient = useQueryClient()

  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [editingId, setEditingId] = useState<number | null>(null)
  const [label, setLabel] = useState('')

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

  const scanId = overview.data?.latest_scan?.id

  const observations = useQuery({
    queryKey: ['scan-devices', scanId],
    queryFn: () => api.scanDevices(scanId!),
    enabled: scanId != null,
  })

  const labelMutation = useMutation({
    mutationFn: ({
      id,
      value,
    }: {
      id: number
      value: string
    }) => api.labelAsset(id, value),

    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ['assets'],
      })

      setEditingId(null)
      setLabel('')
    },
  })

  const devices = assets.data ?? []

  const observationMap = new Map(
    (observations.data ?? [])
      .filter(device => device.mac_address)
      .map(device => [
        device.mac_address!.toLowerCase(),
        device,
      ]),
  )

  function getStatus(asset: Asset): string {
    if (
      scanId == null ||
      !observations.isSuccess ||
      observations.isError ||
      asset.network_scope !== overview.data?.latest_scan?.local_ip
    ) {
      return 'Unknown'
    }

    const observation = observationMap.get(
      asset.mac_address.toLowerCase(),
    )

    if (!observation) return 'Not observed'

    if (observation.icmp_responsive) {
      return 'Responsive'
    }

    if (observation.arp_observed) {
      return 'ARP observed'
    }

    return 'Observed'
  }

  const responsiveCount = devices.filter(
    device => getStatus(device) === 'Responsive',
  ).length

  const arpOnlyCount = devices.filter(
    device => getStatus(device) === 'ARP observed',
  ).length

  const identifiedCount = devices.filter(
    device =>
      device.hostname ||
      device.manufacturer ||
      device.custom_label,
  ).length

  const filteredDevices = devices
    .filter(device => {
      const query = search.trim().toLowerCase()

      const matchesSearch = [
        device.current_ip,
        device.mac_address,
        device.hostname,
        device.manufacturer,
        device.custom_label,
      ].some(value =>
        value?.toLowerCase().includes(query),
      )

      const status = getStatus(device)

      const matchesFilter =
        filter === 'all' ||
        status.toLowerCase() === filter

      return matchesSearch && matchesFilter
    })
    .sort((a, b) =>
      a.current_ip.localeCompare(
        b.current_ip,
        undefined,
        { numeric: true },
      ),
    )

  function startEditing(asset: Asset) {
    labelMutation.reset()
    setEditingId(asset.id)
    setLabel(asset.custom_label ?? '')
  }

  function cancelEditing() {
    labelMutation.reset()
    setEditingId(null)
    setLabel('')
  }

  function saveLabel(id: number) {
    const value = label.trim()

    if (!value || value.length > 100) return

    labelMutation.mutate({ id, value })
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-brand-900">
          Device inventory
        </h2>

        <p className="mt-1 text-sm text-slate-500">
          Discovered assets and network identity
        </p>
      </div>

      {assets.isPending ? (
        <div className="panel">
          Loading device inventory...
        </div>
      ) : assets.isError ? (
        <div className="panel">
          <p className="text-sm text-red-600">
            Unable to load device inventory.
          </p>

          <button
            className="primary-button mt-4"
            onClick={() => assets.refetch()}
          >
            Retry
          </button>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Registered assets"
              value={devices.length}
              description="Persistent device inventory"
              icon={Network}
            />

            <MetricCard
              label="ICMP responsive"
              value={
                observations.isSuccess &&
                !observations.isError &&
                !overview.isError
                  ? responsiveCount
                  : '—'
              }
              description="Registered assets responding in latest scan"
              icon={Activity}
              tone="green"
            />

            <MetricCard
              label="ARP only"
              value={
                observations.isSuccess &&
                !observations.isError &&
                !overview.isError
                  ? arpOnlyCount
                  : '—'
              }
              description="ARP observed without ICMP response"
              icon={Monitor}
              tone="blue"
            />

            <MetricCard
              label="Identified assets"
              value={identifiedCount}
              description="Known name, vendor or custom label"
              icon={Fingerprint}
              tone="teal"
            />
          </div>

          <section className="panel">
            <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <h3 className="font-semibold text-brand-900">
                  Network assets
                </h3>

                <p className="mt-1 text-xs text-slate-500">
                  {filteredDevices.length} of {devices.length} assets
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <div className="relative">
                  <Search
                    size={16}
                    aria-hidden="true"
                    className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                  />

                  <input
                    className="field w-64 pl-9"
                    placeholder="Search devices..."
                    aria-label="Search devices"
                    value={search}
                    onChange={event =>
                      setSearch(event.target.value)
                    }
                  />
                </div>

                <select
                  className="field"
                  aria-label="Filter device status"
                  value={filter}
                  onChange={event =>
                    setFilter(event.target.value)
                  }
                >
                  <option value="all">All statuses</option>
                  <option value="responsive">Responsive</option>
                  <option value="arp observed">ARP observed</option>
                  <option value="observed">Observed</option>
                  <option value="not observed">Not observed</option>
                  <option value="unknown">Unknown</option>
                </select>
              </div>
            </div>

            {labelMutation.isError && (
              <p className="mb-4 text-sm text-red-600">
                Unable to save device label. Try again.
              </p>
            )}

            {(observations.isError || overview.isError) && (
              <p className="mb-4 text-sm text-amber-700">
                Latest scan data is unavailable.
                Device status may be incomplete.
              </p>
            )}

            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Device</th>
                    <th>IP address</th>
                    <th>MAC address</th>
                    <th>Manufacturer</th>
                    <th>Status</th>
                    <th>Last seen</th>
                    <th>Observations</th>
                    <th>Actions</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredDevices.map(asset => (
                    <tr key={asset.id}>
                      <td>
                        <div className="flex items-center gap-3">
                          <div className="rounded-lg bg-brand-50 p-2 text-brand-700">
                            <Monitor size={18} />
                          </div>

                          <div>
                            <div className="font-semibold">
                              {asset.custom_label ||
                                asset.hostname ||
                                'Unknown device'}
                            </div>

                            {asset.custom_label &&
                              asset.hostname && (
                                <div className="mt-1 text-xs text-slate-400">
                                  {asset.hostname}
                                </div>
                              )}

                            {!!asset.is_local && (
                              <div className="mt-1 text-xs font-medium text-brand-700">
                                Monitoring host
                              </div>
                            )}
                          </div>
                        </div>
                      </td>

                      <td className="whitespace-nowrap font-mono">
                        {asset.current_ip}
                      </td>

                      <td>
                        <div className="whitespace-nowrap font-mono text-xs">
                          {asset.mac_address}
                        </div>

                        {!!asset.locally_administered && (
                          <div className="mt-1 text-xs text-slate-400">
                            Locally administered
                          </div>
                        )}
                      </td>

                      <td>
                        {asset.manufacturer || 'Unknown'}
                      </td>

                      <td>
                        <StatusBadge value={getStatus(asset)} />
                      </td>

                      <td className="whitespace-nowrap text-xs">
                        {formatDate(asset.last_seen)}
                      </td>

                      <td>{asset.observations}</td>

                      <td>
                        {editingId === asset.id ? (
                          <div className="flex items-center gap-2">
                            <input
                              className="field w-36"
                              aria-label="Custom device label"
                              value={label}
                              maxLength={100}
                              autoFocus
                              disabled={labelMutation.isPending}
                              onChange={event =>
                                setLabel(event.target.value)
                              }
                              onKeyDown={event => {
                                if (
                                  event.key === 'Enter' &&
                                  !labelMutation.isPending
                                ) {
                                  saveLabel(asset.id)
                                }

                                if (
                                  event.key === 'Escape' &&
                                  !labelMutation.isPending
                                ) {
                                  cancelEditing()
                                }
                              }}
                            />

                            <button
                              className="text-brand-700"
                              aria-label={`Save label for ${asset.custom_label || asset.hostname || asset.current_ip}`}
                              disabled={
                                labelMutation.isPending ||
                                !label.trim()
                              }
                              onClick={() =>
                                saveLabel(asset.id)
                              }
                            >
                              <Check size={18} />
                            </button>

                            <button
                              className="text-slate-400"
                              aria-label={`Cancel editing label for ${asset.custom_label || asset.hostname || asset.current_ip}`}
                              disabled={labelMutation.isPending}
                              onClick={cancelEditing}
                            >
                              <X size={18} />
                            </button>
                          </div>
                        ) : (
                          <button
                            className="rounded-md p-2 text-slate-400 hover:bg-brand-50 hover:text-brand-700"
                            aria-label={`Edit label for ${asset.custom_label || asset.hostname || asset.current_ip}`}
                            disabled={labelMutation.isPending}
                            onClick={() =>
                              startEditing(asset)
                            }
                          >
                            <Pencil size={16} />
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}

                  {filteredDevices.length === 0 && (
                    <tr>
                      <td
                        colSpan={8}
                        className="py-8 text-center text-slate-500"
                      >
                        No matching devices found.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <p className="text-xs text-slate-500">
            Device status reflects the latest completed scan.
            ARP observations do not guarantee that a device
            is currently online.
          </p>
        </>
      )}
    </div>
  )
}