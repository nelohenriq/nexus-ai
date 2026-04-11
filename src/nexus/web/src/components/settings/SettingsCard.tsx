import type { ReactNode } from 'react'

interface SettingsCardProps {
  icon: string
  title: string
  description: string
  status: string
  statusVariant?: 'default' | 'warning' | 'error' | 'success'
  isExpanded: boolean
  onClick: () => void
  children: ReactNode
}

export function SettingsCard({
  icon,
  title,
  description,
  status,
  statusVariant = 'default',
  isExpanded,
  onClick,
  children,
}: SettingsCardProps) {
  const statusColors = {
    default: 'text-indigo-400',
    warning: 'text-yellow-500',
    error: 'text-red-500',
    success: 'text-emerald-500',
  }

  if (isExpanded) {
    return (
      <div className="col-span-3 bg-dark-800 border border-indigo-500 rounded-xl p-6">
        <div className="flex items-center justify-between mb-6">
          <h3 className="text-lg font-semibold flex items-center gap-2">
            <span>{icon}</span>
            {title}
          </h3>
          <button
            onClick={onClick}
            className="text-sm text-gray-400 hover:text-gray-200 transition-colors"
          >
            Close
          </button>
        </div>
        <div className="space-y-4">{children}</div>
      </div>
    )
  }

  return (
    <div
      onClick={onClick}
      className="bg-dark-800 border border-dark-600 rounded-xl p-5 cursor-pointer hover:border-dark-500 hover:bg-dark-750 transition-all"
    >
      <div className="w-10 h-10 bg-dark-700 rounded-lg flex items-center justify-center mb-3 text-xl">
        {icon}
      </div>
      <h3 className="font-semibold mb-1">{title}</h3>
      <p className="text-sm text-gray-500 mb-3">{description}</p>
      <p className={`text-sm ${statusColors[statusVariant]}`}>{status}</p>
    </div>
  )
}
