import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api'
import type { Capture, Flow, Protocol } from '../lib/types'
import { renderWithQueryClient } from '../test/utils'
import Traffic from './Traffic'

const captures: Capture[] = [
  {
    id: 2,
    timestamp: '2026-12-31T10:05:00Z',
    local_ip: '192.0.2.10',
    duration_seconds: 30,
    packets: 200,
    total_bytes: 100000,
    inbound_bytes: 60000,
    outbound_bytes: 30000,
    other_bytes: 10000,
    mbps: 0.026,
    packets_per_second: 6.7,
  },
  {
    id: 1,
    timestamp: '2026-12-31T10:04:00Z',
    local_ip: '192.0.2.10',
    duration_seconds: 30,
    packets: 180,
    total_bytes: 90000,
    inbound_bytes: 50000,
    outbound_bytes: 30000,
    other_bytes: 10000,
    mbps: 0.024,
    packets_per_second: 6.0,
  },
]

const protocolsByCapture: Record<number, Protocol[]> = {
  2: [
    { protocol: 'TCP', packets: 140 },
    { protocol: 'ICMP', packets: 60 },
  ],
  1: [
    { protocol: 'TCP', packets: 180 },
  ],
}

const flowsByCapture: Record<number, Flow[]> = {
  2: [
    {
      id: 20,
      capture_id: 2,
      source_ip: '192.0.2.10',
      destination_ip: '192.0.2.1',
      source_port: 0,
      destination_port: 0,
      protocol: 'ICMP',
      total_bytes: 2000,
    },
    {
      id: 21,
      capture_id: 2,
      source_ip: '192.0.2.10',
      destination_ip: '198.51.100.5',
      source_port: 51234,
      destination_port: 443,
      protocol: 'TCP',
      total_bytes: 98000,
    },
  ],
  1: [
    {
      id: 10,
      capture_id: 1,
      source_ip: '192.0.2.10',
      destination_ip: '198.51.100.5',
      source_port: 51235,
      destination_port: 443,
      protocol: 'TCP',
      total_bytes: 90000,
    },
  ],
}

describe('Traffic protocol filter consistency', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('keeps the selected protocol visible when refreshed capture data omits it', async () => {
    let latestFlows = flowsByCapture[2]
    let latestProtocols = protocolsByCapture[2]

    vi.spyOn(api, 'traffic').mockResolvedValue(captures)
    vi.spyOn(api, 'protocols').mockImplementation(async id =>
      id === 2 ? latestProtocols : protocolsByCapture[id] ?? [],
    )
    vi.spyOn(api, 'flows').mockImplementation(async id =>
      id === 2 ? latestFlows : flowsByCapture[id] ?? [],
    )

    const { queryClient } = renderWithQueryClient(<Traffic />)

    const protocolSelect = await screen.findByRole('combobox', {
      name: 'Filter flow protocol',
    })

    await screen.findByText('192.0.2.1')
    fireEvent.change(protocolSelect, { target: { value: 'ICMP' } })

    expect(protocolSelect).toHaveValue('ICMP')
    expect(screen.getByText('192.0.2.1')).toBeInTheDocument()
    expect(screen.queryByText('198.51.100.5')).not.toBeInTheDocument()

    // Simulate refreshed data for the followed capture without ICMP flows.
    latestProtocols = protocolsByCapture[1]
    latestFlows = flowsByCapture[1]
    await queryClient.invalidateQueries({ queryKey: ['flows', 2] })
    await queryClient.invalidateQueries({ queryKey: ['protocols', 2] })

    await waitFor(() => {
      expect(screen.getByText('No matching flows found.')).toBeInTheDocument()
    })

    expect(protocolSelect).toHaveValue('ICMP')
    expect(screen.getByRole('option', { name: 'ICMP (0)' })).toBeInTheDocument()
  })
})
