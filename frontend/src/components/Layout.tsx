import { NavLink, Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'

import {
  Network,
  LayoutDashboard,
  Monitor,
  Activity,
  Bell,
  History,
  Workflow,
} from 'lucide-react'

import { api } from '../lib/api'

const navigation = [
  {
    label: 'Overview',
    path: '/',
    icon: LayoutDashboard,
  },
  {
    label: 'Devices',
    path: '/devices',
    icon: Monitor,
  },
  {
    label: 'Topology',
    path: '/topology',
    icon: Workflow,
  },
  {
    label: 'Traffic',
    path: '/traffic',
    icon: Activity,
  },
  {
    label: 'Events',
    path: '/alerts',
    icon: Bell,
  },
  {
    label: 'History',
    path: '/history',
    icon: History,
  },
]

export default function Layout() {
  const health = useQuery({
    queryKey: ['monitor-status'],
    queryFn: api.status,
    refetchInterval: 10000,
    retry: 1,
  })

  const status = health.isError ? undefined : health.data
  const connected = status?.readiness === 'ready'

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-brand-800 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>

      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-[1600px] px-6">
          <div className="flex flex-wrap items-center justify-between gap-4 py-5">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-brand-800 p-3 text-white">
                <Network size={24} />
              </div>

              <div>
                <h1 className="text-xl font-bold text-brand-900">
                  Network Monitor
                </h1>

                <p className="text-xs text-slate-500">
                  Network discovery and observability
                </p>
              </div>
            </div>

            <div
              className="flex items-center gap-2 rounded-full border border-slate-200 px-3 py-2"
              role="status"
              aria-live="polite"
            >
              <span
                aria-hidden="true"
                className={`h-2 w-2 rounded-full ${
                  connected
                    ? 'bg-emerald-500'
                    : health.isPending
                      ? 'bg-amber-500'
                      : 'bg-red-500'
                }`}
              />

              <span className="text-xs font-medium text-slate-600">
                {connected
                  ? 'API connected'
                  : health.isPending
                    ? 'Connecting'
                    : status
                      ? 'Storage unavailable'
                      : 'API unavailable'}
              </span>
              {connected && status && (
                <span className="border-l border-slate-200 pl-2 text-xs text-slate-600">
                  Scan {status.active.state} · Capture {status.passive.state}
                </span>
              )}
            </div>
          </div>

          <nav
            className="flex gap-1 overflow-x-auto"
            aria-label="Primary navigation"
          >
            {navigation.map(item => {
              const Icon = item.icon

              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  end={item.path === '/'}
                  className={({ isActive }) =>
                    `flex shrink-0 items-center gap-2 border-b-2 px-4 py-4 text-sm font-medium transition-colors ${
                      isActive
                        ? 'border-brand-600 text-brand-800'
                        : 'border-transparent text-slate-500 hover:text-brand-700'
                    }`
                  }
                >
                  <Icon size={17} />
                  {item.label}
                </NavLink>
              )
            })}
          </nav>
        </div>
      </header>

      <main
        id="main-content"
        className="mx-auto w-full max-w-[1600px] flex-1 px-6 py-8"
      >
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-[1600px] flex-wrap justify-between gap-3 px-6 py-4 text-xs text-slate-500">
          <span>
            Network Monitor · Local network observability
          </span>

          <span>
            {status?.version
              ? `API v${status.version}`
              : 'Local monitoring platform'}
          </span>
        </div>
      </footer>
    </div>
  )
}
