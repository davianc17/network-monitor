import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api'
import type { Asset, Overview, ScanDevice } from '../lib/types'
import { renderWithQueryClient } from '../test/utils'
import Devices from './Devices'

const baseAsset: Asset = {
  id: 1,
  network_scope: '192.0.2.10',
  mac_address: '02:00:00:00:00:01',
  current_ip: '192.0.2.1',
  hostname: 'router.example.invalid',
  manufacturer: 'Synthetic Net',
  custom_label: 'Edge Gateway',
  locally_administered: 0,
  is_local: 0,
  first_seen: '2026-12-31T10:00:00Z',
  last_seen: '2026-12-31T10:05:00Z',
  observations: 3,
  last_scan_id: 1,
}

const baseOverview: Overview = {
  registered_assets: 1,
  total_scans: 1,
  total_captures: 0,
  total_alerts: 0,
  open_alerts: 0,
  unacknowledged_alerts: 0,
  latest_scan: {
    id: 1,
    timestamp: '2026-12-31T10:05:00Z',
    duration_seconds: 1.2,
    local_ip: '192.0.2.10',
    total_hosts: 4,
    responsive_hosts: 1,
  },
  latest_capture: null,
}

const baseScanDevices: ScanDevice[] = [
  {
    ip_address: '192.0.2.1',
    mac_address: '02:00:00:00:00:01',
    hostname: 'router.example.invalid',
    arp_observed: 1,
    icmp_responsive: 1,
    latency_ms: 1.5,
  },
]

describe('Devices label editing', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('clears stale mutation error when canceling with Cancel or Escape', async () => {
    vi.spyOn(api, 'assets').mockResolvedValue([baseAsset])
    vi.spyOn(api, 'overview').mockResolvedValue(baseOverview)
    vi.spyOn(api, 'scanDevices').mockResolvedValue(baseScanDevices)
    vi.spyOn(api, 'labelAsset').mockRejectedValue(new Error('API request failed: 500'))

    renderWithQueryClient(<Devices />)

    const editButton = await screen.findByRole('button', { name: 'Edit label for Edge Gateway' })
    fireEvent.click(editButton)

    const input = screen.getByRole('textbox', { name: 'Custom device label' })
    fireEvent.change(input, { target: { value: 'Core Router' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save label for Edge Gateway' }))

    expect(await screen.findByText('Unable to save device label. Try again.')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Cancel editing label for Edge Gateway' }))
    expect(screen.queryByText('Unable to save device label. Try again.')).not.toBeInTheDocument()

    // Re-open, fail again, and dismiss with Escape.
    fireEvent.click(screen.getByRole('button', { name: 'Edit label for Edge Gateway' }))
    fireEvent.change(screen.getByRole('textbox', { name: 'Custom device label' }), {
      target: { value: 'Backup Router' },
    })
    fireEvent.keyDown(screen.getByRole('textbox', { name: 'Custom device label' }), {
      key: 'Enter',
    })

    expect(await screen.findByText('Unable to save device label. Try again.')).toBeInTheDocument()

    fireEvent.keyDown(screen.getByRole('textbox', { name: 'Custom device label' }), {
      key: 'Escape',
    })

    await waitFor(() => {
      expect(screen.queryByText('Unable to save device label. Try again.')).not.toBeInTheDocument()
    })
  })

  it('prevents saving whitespace-only labels and saves trimmed labels', async () => {
    let currentAsset = { ...baseAsset }
    vi.spyOn(api, 'assets').mockImplementation(async () => [currentAsset])
    vi.spyOn(api, 'overview').mockResolvedValue(baseOverview)
    vi.spyOn(api, 'scanDevices').mockResolvedValue(baseScanDevices)
    const labelSpy = vi.spyOn(api, 'labelAsset').mockImplementation(async (_id, label) => {
      currentAsset = { ...currentAsset, custom_label: label }
      return currentAsset
    })

    renderWithQueryClient(<Devices />)

    fireEvent.click(await screen.findByRole('button', { name: 'Edit label for Edge Gateway' }))
    const input = screen.getByRole('textbox', { name: 'Custom device label' })
    const saveButton = screen.getByRole('button', { name: 'Save label for Edge Gateway' })

    fireEvent.change(input, { target: { value: '   ' } })
    expect(saveButton).toBeDisabled()

    fireEvent.change(input, { target: { value: '  Main Gateway  ' } })
    expect(saveButton).toBeEnabled()
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(labelSpy).toHaveBeenCalledWith(1, 'Main Gateway')
    })

    expect(await screen.findByText('Main Gateway')).toBeInTheDocument()
  })
})
