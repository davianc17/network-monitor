export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '—'
  if (bytes === 0) return '0 B'

  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const index = Math.max(
    0,
    Math.min(
      Math.floor(Math.log(bytes) / Math.log(1000)),
      units.length - 1,
    ),
  )

  return `${(bytes / 1000 ** index).toFixed(2)} ${units[index]}`
}

export function formatRate(
  mbps: number | null | undefined,
): string {
  if (mbps == null || !Number.isFinite(mbps)) return '—'

  if (mbps < 1) {
    return `${(mbps * 1000).toFixed(1)} Kbps`
  }

  return `${mbps.toFixed(2)} Mbps`
}

export function formatDate(
  timestamp: string | null | undefined,
): string {
  if (!timestamp) return '—'

  const date = new Date(timestamp)
  if (Number.isNaN(date.getTime())) return '—'

  return date.toLocaleString()
}

export function formatTime(timestamp: string): string {
  const date = new Date(timestamp)
  if (Number.isNaN(date.getTime())) return '—'

  return date.toLocaleTimeString(
    [],
    {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    },
  )
}

export function formatRule(rule: string): string {
  return rule
    .toLowerCase()
    .split('_')
    .map(word =>
      word.charAt(0).toUpperCase() + word.slice(1),
    )
    .join(' ')
}