import { describe, expect, it } from 'vitest'
import {
  formatBytes,
  formatDate,
  formatRate,
  formatRule,
  formatTime,
} from './format'

describe('format helpers', () => {
  it('formats valid byte counts and guards invalid values', () => {
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(0.5)).toBe('0.50 B')
    expect(formatBytes(512)).toBe('512.00 B')
    expect(formatBytes(1500)).toBe('1.50 KB')
    expect(formatBytes(2_500_000)).toBe('2.50 MB')
    expect(formatBytes(-1)).toBe('—')
    expect(formatBytes(Number.NaN)).toBe('—')
    expect(formatBytes(Number.POSITIVE_INFINITY)).toBe('—')
  })

  it('formats valid throughput rates and guards non-finite values', () => {
    expect(formatRate(null)).toBe('—')
    expect(formatRate(undefined)).toBe('—')
    expect(formatRate(Number.NaN)).toBe('—')
    expect(formatRate(Number.POSITIVE_INFINITY)).toBe('—')
    expect(formatRate(0.25)).toBe('250.0 Kbps')
    expect(formatRate(2.5)).toBe('2.50 Mbps')
  })

  it('returns an em dash for missing or malformed timestamps', () => {
    expect(formatDate(null)).toBe('—')
    expect(formatDate(undefined)).toBe('—')
    expect(formatDate('not-a-date')).toBe('—')
    expect(formatTime('not-a-date')).toBe('—')
    expect(formatDate('2026-12-31T12:00:00Z')).not.toBe('Invalid Date')
    expect(formatTime('2026-12-31T12:00:00Z')).not.toBe('Invalid Date')
  })

  it('formats snake_case rule names for display', () => {
    expect(formatRule('HIGH_LATENCY')).toBe('High Latency')
    expect(formatRule('PACKET_RATE_SPIKE')).toBe('Packet Rate Spike')
  })
})
