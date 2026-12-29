export function formatBytes(bytes: number): string {
  if (bytes === 0) return '0 B'

  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const index = Math.min(
    Math.floor(Math.log(bytes) / Math.log(1000)),
    units.length - 1,
  )

  return `${(bytes / 1000 ** index).toFixed(2)} ${units[index]}`
}

export function formatRate(
  mbps: number | null | undefined,
): string {
  if (mbps == null) return '—'

  if (mbps < 1) {
    return `${(mbps * 1000).toFixed(1)} Kbps`
  }

  return `${mbps.toFixed(2)} Mbps`
}

export function formatDate(
  timestamp: string | null | undefined,
): string {
  if (!timestamp) return '—'

  return new Date(timestamp).toLocaleString()
}

export function formatTime(timestamp: string): string {
  return new Date(timestamp).toLocaleTimeString(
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