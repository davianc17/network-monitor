import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api'
import type { Alert, Overview } from '../lib/types'
import { renderWithQueryClient } from '../test/utils'
import Alerts from './Alerts'

const alertOne: Alert = {
  id: 101,
  rule: 'HIGH_LATENCY',
  severity: 'medium',
  subject: '192.0.2.10:192.0.2.20',
  message: 'Latency exceeded threshold.',
  source: 'active',
  status: 'open',
  first_seen: '2026-12-31T10:00:00Z',
  last_seen: '2026-12-31T10:05:00Z',
  resolved_at: null,
  acknowledged_at: null,
  occurrences: 3,
  scan_id: 5,
  capture_id: null,
  current_value: 185.2,
  baseline_value: 12.0,
  threshold: 150.0,
  unit: 'ms',
  baseline_samples: 10,
}

const alertTwo: Alert = {
  ...alertOne,
  id: 102,
  rule: 'PACKET_RATE_SPIKE',
  source: 'passive',
  subject: '192.0.2.10',
  message: 'Packet rate exceeded baseline.',
  scan_id: null,
  capture_id: 9,
}

const baseOverview: Overview = {
  registered_assets: 2,
  total_scans: 5,
  total_captures: 9,
  total_alerts: 2,
  open_alerts: 2,
  unacknowledged_alerts: 2,
  latest_scan: null,
  latest_capture: null,
}

describe('Alerts acknowledgment feedback', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows Saving... only on the acknowledged alert and updates after resolution', async () => {
    let alertsState = [alertOne, alertTwo]
    let resolveAck!: (value: Alert) => void

    vi.spyOn(api, 'alerts').mockImplementation(async () => alertsState)
    vi.spyOn(api, 'overview').mockResolvedValue(baseOverview)
    vi.spyOn(api, 'acknowledge').mockImplementation(
      () =>
        new Promise<Alert>(resolve => {
          resolveAck = resolve
        }),
    )

    renderWithQueryClient(<Alerts />)

    const ackFirst = await screen.findByRole('button', { name: 'Acknowledge event #101' })
    const ackSecond = screen.getByRole('button', { name: 'Acknowledge event #102' })

    fireEvent.click(ackFirst)

    await waitFor(() => {
      expect(ackFirst).toHaveTextContent('Saving...')
      expect(ackFirst).toBeDisabled()
      expect(ackSecond).toHaveTextContent('Acknowledge')
      expect(ackSecond).toBeDisabled()
    })

    const acknowledged = { ...alertOne, acknowledged_at: '2026-12-31T10:06:00Z' }
    alertsState = [acknowledged, alertTwo]
    resolveAck(acknowledged)

    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Acknowledge event #101' })).not.toBeInTheDocument()
    })

    expect(screen.getByText('Acknowledged')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Acknowledge event #102' })).toBeEnabled()
  })

  it('shows an error message when acknowledgment fails', async () => {
    vi.spyOn(api, 'alerts').mockResolvedValue([alertOne])
    vi.spyOn(api, 'overview').mockResolvedValue(baseOverview)
    vi.spyOn(api, 'acknowledge').mockRejectedValue(new Error('API request failed: 500'))

    renderWithQueryClient(<Alerts />)

    fireEvent.click(await screen.findByRole('button', { name: 'Acknowledge event #101' }))

    expect(await screen.findByText('Unable to acknowledge event. Try again.')).toBeInTheDocument()
  })
})
