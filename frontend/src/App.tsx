
import { lazy, Suspense } from 'react'
import { Routes, Route, Link, useLocation } from 'react-router-dom'
import { LoaderCircle } from 'lucide-react'

import Layout from './components/Layout'
import ErrorBoundary from './components/ErrorBoundary'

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
  const { pathname } = useLocation()

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route
          index
          element={
            <ErrorBoundary key={pathname}>
              <Suspense fallback={<PageLoading />}>
                <Overview />
              </Suspense>
            </ErrorBoundary>
          }
        />

        <Route
          path="devices"
          element={
            <ErrorBoundary key={pathname}>
              <Suspense fallback={<PageLoading />}>
                <Devices />
              </Suspense>
            </ErrorBoundary>
          }
        />

        <Route
          path="topology"
          element={
            <ErrorBoundary key={pathname}>
              <Suspense fallback={<PageLoading />}>
                <Topology />
              </Suspense>
            </ErrorBoundary>
          }
        />

        <Route
          path="traffic"
          element={
            <ErrorBoundary key={pathname}>
              <Suspense fallback={<PageLoading />}>
                <Traffic />
              </Suspense>
            </ErrorBoundary>
          }
        />

        <Route
          path="alerts"
          element={
            <ErrorBoundary key={pathname}>
              <Suspense fallback={<PageLoading />}>
                <Alerts />
              </Suspense>
            </ErrorBoundary>
          }
        />

        <Route
          path="history"
          element={
            <ErrorBoundary key={pathname}>
              <Suspense fallback={<PageLoading />}>
                <History />
              </Suspense>
            </ErrorBoundary>
          }
        />

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
