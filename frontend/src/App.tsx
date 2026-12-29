
import { lazy, Suspense } from 'react'
import { Routes, Route, Link } from 'react-router-dom'
import { LoaderCircle } from 'lucide-react'

import Layout from './components/Layout'

const Overview = lazy(() => import('./pages/Overview'))
const Devices = lazy(() => import('./pages/Devices'))
const Topology = lazy(() => import('./pages/Topology'))
const Traffic = lazy(() => import('./pages/Traffic'))
const Alerts = lazy(() => import('./pages/Alerts'))
const History = lazy(() => import('./pages/History'))

function PageLoading() {
  return (
    <div
      className="panel flex min-h-80 flex-col items-center justify-center"
      role="status"
      aria-live="polite"
    >
      <LoaderCircle
        size={32}
        className="animate-spin text-brand-600"
      />

      <p className="mt-4 text-sm font-medium text-slate-600">
        Loading dashboard...
      </p>

      <p className="mt-1 text-xs text-slate-400">
        Preparing the requested page
      </p>
    </div>
  )
}

function NotFound() {
  return (
    <div className="panel">
      <h2 className="text-xl font-bold text-brand-900">
        Page not found
      </h2>

      <p className="mt-2 text-sm text-slate-500">
        The requested page does not exist.
      </p>

      <Link
        to="/"
        className="mt-4 inline-block font-medium text-brand-700"
      >
        Return to overview
      </Link>
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route
          index
          element={
            <Suspense fallback={<PageLoading />}>
              <Overview />
            </Suspense>
          }
        />

        <Route
          path="devices"
          element={
            <Suspense fallback={<PageLoading />}>
              <Devices />
            </Suspense>
          }
        />

        <Route
          path="topology"
          element={
            <Suspense fallback={<PageLoading />}>
              <Topology />
            </Suspense>
          }
        />

        <Route
          path="traffic"
          element={
            <Suspense fallback={<PageLoading />}>
              <Traffic />
            </Suspense>
          }
        />

        <Route
          path="alerts"
          element={
            <Suspense fallback={<PageLoading />}>
              <Alerts />
            </Suspense>
          }
        />

        <Route
          path="history"
          element={
            <Suspense fallback={<PageLoading />}>
              <History />
            </Suspense>
          }
        />

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
