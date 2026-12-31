import type {
  Overview,
  Asset,
  Alert,
  Scan,
  Capture,
  Protocol,
  Flow,
  ScanDevice,
  Health,
  MonitorStatus,
} from './types'

const BASE_URL =
  import.meta.env.VITE_API_URL ||
  'http://127.0.0.1:8000/api'

async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const response = await fetch(
    `${BASE_URL}${path}`,
    {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
    },
  )

  if (!response.ok) {
    let detail = ''

    try {
      const payload = (await response.json()) as {
        detail?: unknown
      }

      if (typeof payload.detail === 'string' && payload.detail.trim()) {
        detail = `: ${payload.detail.trim()}`
      }
    } catch {
      // Response body may not be JSON; keep the HTTP status message.
    }

    throw new Error(
      `API request failed: ${response.status}${detail}`,
    )
  }

  return response.json() as Promise<T>
}

export const api = {
  health: () =>
    request<Health>('/health'),

  status: () =>
    request<MonitorStatus>('/status'),

  overview: () =>
    request<Overview>('/overview'),

  assets: () =>
    request<Asset[]>('/assets'),

  scans: (limit = 100) =>
    request<Scan[]>(`/scans?limit=${limit}`),

  scanDevices: (id: number) =>
    request<ScanDevice[]>(
      `/scans/${id}/devices`,
    ),

  traffic: (limit = 100) =>
    request<Capture[]>(
      `/traffic?limit=${limit}`,
    ),

  protocols: (id: number) =>
    request<Protocol[]>(
      `/traffic/${id}/protocols`,
    ),

  flows: (id: number) =>
    request<Flow[]>(
      `/traffic/${id}/flows?limit=50`,
    ),

  alerts: (status?: string) =>
    request<Alert[]>(
      `/alerts?limit=200${
        status ? `&status=${encodeURIComponent(status)}` : ''
      }`,
    ),

  acknowledge: (id: number) =>
    request<Alert>(
      `/alerts/${id}/acknowledge`,
      { method: 'PATCH' },
    ),

  labelAsset: (id: number, label: string) =>
    request<Asset>(
      `/assets/${id}/label`,
      {
        method: 'PATCH',
        body: JSON.stringify({ label }),
      },
    ),
}
