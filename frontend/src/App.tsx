import { Routes, Route, Link } from 'react-router-dom'

import Layout from './components/Layout'
import Overview from './pages/Overview'
import Devices from './pages/Devices'
import Traffic from './pages/Traffic'
import Alerts from './pages/Alerts'
import History from './pages/History'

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
        <Route index element={<Overview />} />
        <Route path="devices" element={<Devices />} />
        <Route path="traffic" element={<Traffic />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="history" element={<History />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}