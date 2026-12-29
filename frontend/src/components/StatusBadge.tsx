interface StatusBadgeProps {
  value: string
}

const styles: Record<string, string> = {
  open: 'bg-amber-50 text-amber-700',
  resolved: 'bg-emerald-50 text-emerald-700',
  responsive: 'bg-emerald-50 text-emerald-700',
  low: 'bg-sky-50 text-sky-700',
  medium: 'bg-amber-50 text-amber-700',
  high: 'bg-red-50 text-red-700',
  critical: 'bg-red-100 text-red-800',
  info: 'bg-slate-100 text-slate-600',
  active: 'bg-teal-50 text-teal-700',
  passive: 'bg-indigo-50 text-indigo-700',
}

export default function StatusBadge({
  value,
}: StatusBadgeProps) {
  const style =
    styles[value.toLowerCase()] ||
    'bg-slate-100 text-slate-600'

  return (
    <span
      className={`inline-flex rounded-md px-2.5 py-1
        text-xs font-semibold capitalize ${style}`}
    >
      {value}
    </span>
  )
}