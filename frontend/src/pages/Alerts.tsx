import { useState } from 'react'
import {
  useQuery,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'

import {
  Bell,
  AlertTriangle,
  CheckCircle,
  ShieldCheck,
  Search,
  ChevronDown,
  ChevronUp,
  Check,
} from 'lucide-react'

import { api } from '../lib/api'
import type { Alert } from '../lib/types'
import { formatDate, formatRule } from '../lib/format'
import MetricCard from '../components/MetricCard'
import StatusBadge from '../components/StatusBadge'

export default function Alerts() {
  const queryClient = useQueryClient()

  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('all')
  const [severity, setSeverity] = useState('all')
  const [source, setSource] = useState('all')
  const [expandedId, setExpandedId] =
    useState<number | null>(null)

  const alerts = useQuery({
    queryKey: ['alerts', 'all'],
    queryFn: () => api.alerts(),
    refetchInterval: 5000,
  })

  const overview = useQuery({
    queryKey: ['overview'],
    queryFn: api.overview,
    refetchInterval: 5000,
  })

  const acknowledge = useMutation({
    mutationFn: (id: number) => api.acknowledge(id),

    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ['alerts'],
        }),
        queryClient.invalidateQueries({
          queryKey: ['overview'],
        }),
      ])
    },
  })

  const events = alerts.data ?? []

  const filteredEvents = events.filter(event => {
    const query = search.trim().toLowerCase()

    const matchesSearch = [
      event.rule,
      formatRule(event.rule),
      event.subject,
      event.message,
    ].some(value =>
      value.toLowerCase().includes(query),
    )

    return (
      matchesSearch &&
      (status === 'all' || event.status === status) &&
      (severity === 'all' || event.severity === severity) &&
      (source === 'all' || event.source === source)
    )
  })

  function formatEvidence(
    value: number | null,
    unit: string | null,
  ) {
    if (value == null) return '—'

    return `${Number(value.toFixed(2))}${unit ? ` ${unit}` : ''}`
  }

  function renderDetails(event: Alert) {
    const evidence = [
      ['First detected', formatDate(event.first_seen)],
      ['Last detected', formatDate(event.last_seen)],
      ['Resolved at', formatDate(event.resolved_at)],
      ['Acknowledged at', formatDate(event.acknowledged_at)],
      ['Occurrences', event.occurrences],
      [
        'Evidence reference',
        event.scan_id != null
          ? `Scan #${event.scan_id}`
          : event.capture_id != null
            ? `Capture #${event.capture_id}`
            : '—',
      ],
      [
        'Observed value',
        formatEvidence(event.current_value, event.unit),
      ],
      [
        'Historical baseline',
        formatEvidence(event.baseline_value, event.unit),
      ],
      [
        'Detection threshold',
        formatEvidence(event.threshold, event.unit),
      ],
      ['Baseline samples', event.baseline_samples ?? '—'],
    ]

    return (
      <div className="border-t border-slate-200 bg-slate-50 p-5">
        <h4 className="mb-4 text-sm font-semibold text-brand-900">
          Detection evidence
        </h4>

        <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          {evidence.map(([label, value]) => (
            <div key={label}>
              <p className="text-xs text-slate-500">
                {label}
              </p>

              <p className="mt-1 break-words text-sm font-medium">
                {value}
              </p>
            </div>
          ))}
        </div>

        <div className="mt-5 rounded-lg border border-slate-200 bg-white p-4">
          <p className="mb-1 text-xs font-semibold text-slate-500">
            Detection message
          </p>

          <p className="text-sm leading-relaxed">
            {event.message}
          </p>
        </div>
      </div>
    )
  }

  if (alerts.isPending) {
    return (
      <div className="panel">
        Loading network events...
      </div>
    )
  }

  if (alerts.isError) {
    return (
      <div className="panel">
        <p className="text-sm text-red-600">
          Unable to load network events.
        </p>

        <button
          className="primary-button mt-4"
          onClick={() => alerts.refetch()}
        >
          Retry
        </button>
      </div>
    )
  }

  const totals = overview.isError
    ? undefined
    : overview.data

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-brand-900">
          Network events
        </h2>

        <p className="mt-1 text-sm text-slate-500">
          Anomaly detection, connectivity events and investigation
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Total events"
          value={totals?.total_alerts ?? '—'}
          description="Recorded detection events"
          icon={Bell}
        />

        <MetricCard
          label="Open events"
          value={totals?.open_alerts ?? '—'}
          description="Conditions not yet resolved"
          icon={AlertTriangle}
          tone="amber"
        />

        <MetricCard
          label="Unacknowledged"
          value={totals?.unacknowledged_alerts ?? '—'}
          description="Open events awaiting review"
          icon={ShieldCheck}
          tone="blue"
        />

        <MetricCard
          label="Resolved events"
          value={
            totals
              ? totals.total_alerts - totals.open_alerts
              : '—'
          }
          description="Previously resolved conditions"
          icon={CheckCircle}
          tone="green"
        />
      </div>

      <section className="panel">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h3 className="font-semibold text-brand-900">
              Event history
            </h3>

            <p className="mt-1 text-xs text-slate-500">
              {filteredEvents.length} of {events.length} returned events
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
                placeholder="Search events..."
                aria-label="Search events"
                value={search}
                onChange={event =>
                  setSearch(event.target.value)
                }
              />
            </div>

            <select
              className="field"
              aria-label="Filter event status"
              value={status}
              onChange={event =>
                setStatus(event.target.value)
              }
            >
              <option value="all">All statuses</option>
              <option value="open">Open</option>
              <option value="resolved">Resolved</option>
            </select>

            <select
              className="field"
              aria-label="Filter event severity"
              value={severity}
              onChange={event =>
                setSeverity(event.target.value)
              }
            >
              <option value="all">All severities</option>
              <option value="info">Info</option>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>

            <select
              className="field"
              aria-label="Filter detection source"
              value={source}
              onChange={event =>
                setSource(event.target.value)
              }
            >
              <option value="all">All sources</option>
              <option value="active">Active discovery</option>
              <option value="passive">Passive traffic</option>
            </select>
          </div>
        </div>

        {acknowledge.isError && (
          <p className="mb-4 text-sm text-red-600">
            Unable to acknowledge event. Try again.
          </p>
        )}

        <div className="space-y-3">
          {filteredEvents.map(event => {
            const expanded = expandedId === event.id

            return (
              <article
                key={event.id}
                className="overflow-hidden rounded-lg border border-slate-200"
              >
                <div className="flex flex-wrap items-center gap-4 p-4">
                  <div className={`rounded-lg p-3 ${
                    event.status === 'resolved'
                      ? 'bg-emerald-50 text-emerald-700'
                      : 'bg-amber-50 text-amber-700'
                  }`}>
                    {event.status === 'resolved'
                      ? <CheckCircle size={21} />
                      : <AlertTriangle size={21} />}
                  </div>

                  <div className="min-w-[180px] flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h4 className="text-sm font-semibold">
                        {formatRule(event.rule)}
                      </h4>

                      <StatusBadge value={event.severity} />
                    </div>

                    <p className="mt-1 text-xs text-slate-500">
                      #{event.id} · {event.subject}
                    </p>

                    <p className="mt-2 break-words text-xs text-slate-600">
                      {event.message}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge value={event.source} />
                    <StatusBadge value={event.status} />
                  </div>

                  <div className="min-w-[120px]">
                    <p className="text-xs text-slate-400">
                      Last detected
                    </p>

                    <p className="mt-1 text-xs font-medium">
                      {formatDate(event.last_seen)}
                    </p>
                  </div>

                  {event.acknowledged_at ? (
                    <span className="flex items-center gap-1 text-xs font-medium text-brand-700">
                      <Check size={15} />
                      Acknowledged
                    </span>
                  ) : (
                    <button
                      className="rounded-md border border-brand-200 px-3 py-2 text-xs font-semibold text-brand-700 hover:bg-brand-50"
                      aria-label={`Acknowledge event #${event.id}`}
                      disabled={acknowledge.isPending}
                      onClick={() => acknowledge.mutate(event.id)}
                    >
                      {acknowledge.isPending &&
                      acknowledge.variables === event.id
                        ? 'Saving...'
                        : 'Acknowledge'}
                    </button>
                  )}

                  <button
                    className="rounded-md p-2 text-slate-500 hover:bg-slate-100"
                    aria-label={
                      expanded
                        ? `Collapse event #${event.id} details`
                        : `Expand event #${event.id} details`
                    }
                    aria-expanded={expanded}
                    onClick={() =>
                      setExpandedId(expanded ? null : event.id)
                    }
                  >
                    {expanded
                      ? <ChevronUp size={18} />
                      : <ChevronDown size={18} />}
                  </button>
                </div>

                {expanded && renderDetails(event)}
              </article>
            )
          })}

          {filteredEvents.length === 0 && (
            <div className="py-12 text-center">
              <Bell
                size={30}
                className="mx-auto mb-3 text-slate-300"
              />

              <p className="text-sm text-slate-500">
                No matching events found.
              </p>
            </div>
          )}
        </div>
      </section>

      <p className="text-xs leading-relaxed text-slate-500">
        Events represent detected network conditions and behavioral
        anomalies, not confirmed security incidents.
        Acknowledging an event records its review but does not
        resolve the underlying condition.
      </p>
    </div>
  )
}