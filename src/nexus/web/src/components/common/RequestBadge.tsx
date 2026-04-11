interface RequestBadgeProps {
  from: string
  to: string
}

export function RequestBadge({ from, to }: RequestBadgeProps) {
  return (
    <span className="inline-flex items-center gap-1.5 text-sm">
      <span className="px-2 py-0.5 bg-dark-700 rounded text-indigo-400">{from}</span>
      <span className="text-gray-500">→</span>
      <span className="px-2 py-0.5 bg-dark-700 rounded text-emerald-400">{to}</span>
    </span>
  )
}
