import {
  Network,
  LayoutDashboard,
  Monitor,
  Activity,
  Bell,
  History,
} from 'lucide-react'

import { NavLink, Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'

const navigation = [
  { name: 'Overview', path: '/', icon: LayoutDashboard },
  { name: 'Devices', path: '/devices', icon: Monitor },
  { name: 'Traffic', path: '/traffic', icon: Activity },
  { name: 'Events', path: '/alerts', icon: Bell },
  { name: 'History', path: '/history', icon: History },
]

export default function Layout() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: api.health,
    refetchInterval: 10000,
    retry: 1,
  })

  const connected =
    health.isSuccess &&
    !health.isError &&
    health.data.status === 'healthy'

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-[1600px] px-6">
          <div className="flex items-center justify-between py-6">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-brand-800 p-3 text-white">
                <Network size={26} />
              </div>

              <div>
                <h1 className="text-xl font-bold text-brand-900">
                  Network Monitor
                </h1>

                <p className="text-xs text-slate-500">
                  Infrastructure observability
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 text-sm">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  connected
                    ? 'bg-emerald-500'
                    : 'bg-red-500'
                }`}
              />

              <span className="text-slate-600">
                {health.isPending
                  ? 'Connecting...'
                  : connected
                    ? 'API connected'
                    : 'API unavailable'}
              </span>
            </div>
          </div>

          <nav className="flex gap-6 overflow-x-auto">
            {navigation.map(item => (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-2 whitespace-nowrap
                  border-b-2 px-1 pb-4 text-sm font-medium
                  transition-colors ${
                    isActive
                      ? 'border-brand-700 text-brand-700'
                      : 'border-transparent text-slate-500 hover:text-brand-700'
                  }`
                }
              >
                <item.icon size={17} />
                {item.name}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-[1600px] px-6 py-8">
        <Outlet />
      </main>

      <footer className="mx-auto max-w-[1600px] px-6 py-6 text-xs text-slate-400">
        Network Monitor · Local infrastructure telemetry
      </footer>
    </div>
  )
}