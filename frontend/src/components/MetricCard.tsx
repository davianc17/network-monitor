import type { LucideIcon } from 'lucide-react'

interface MetricCardProps {
  label: string
  value: string | number
  description: string
  icon: LucideIcon
  tone?: 'teal' | 'green' | 'amber' | 'blue'
}

const colors = {
  teal: 'bg-teal-50 text-teal-700',
  green: 'bg-emerald-50 text-emerald-700',
  amber: 'bg-amber-50 text-amber-700',
  blue: 'bg-sky-50 text-sky-700',
}

export default function MetricCard({
  label,
  value,
  description,
  icon: Icon,
  tone = 'teal',
}: MetricCardProps) {
  return (
    <div className="panel">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-slate-500">
          {label}
        </span>

        <div className={`rounded-lg p-2.5 ${colors[tone]}`}>
          <Icon size={20} />
        </div>
      </div>

      <div className="mt-4 text-3xl font-bold tracking-tight text-brand-900">
        {value}
      </div>

      <p className="mt-2 text-xs text-slate-500">
        {description}
      </p>
    </div>
  )
}