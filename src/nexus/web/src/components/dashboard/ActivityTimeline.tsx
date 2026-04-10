import { useState } from 'react'
import type { Activity } from '@/types'

interface ActivityTimelineProps {
  activities: Activity[]
}

type FilterType = 'all' | 'running' | 'errors'

export function ActivityTimeline({ activities }: ActivityTimelineProps) {
  const [filter, setFilter] = useState<FilterType>('all')

  const filteredActivities = activities.filter((a) => {
    if (filter === 'all') return true
    if (filter === 'running') return a.status === 'running'
    if (filter === 'errors') return a.status === 'error'
    return true
  })

  const borderColor: Record<string, string> = {
    action: 'border-green-500',
    a2a: 'border-purple-500',
    error: 'border-red-500',
    system: 'border-blue-500',
  }

  const agentColor: Record<string, string> = {
    action: 'text-blue-400',
    a2a: 'text-purple-400',
    error: 'text-red-400',
    system: 'text-blue-400',
  }

  const statusIcon: Record<string, string> = {
    running: '●',
    pending: '⏳',
    complete: '✓',
    error: '⚠',
  }

  const statusColor: Record<string, string> = {
    running: 'text-green-500',
    pending: 'text-yellow-500',
    complete: 'text-gray-500',
    error: 'text-red-500',
  }

  return (
    <div className="bg-dark-800 border border-dark-700 rounded-lg flex flex-col h-full">
      <div className="px-3 py-2 border-b border-dark-700 flex justify-between items-center">
        <span className="font-semibold text-sm">Activity Timeline</span>
        <div className="flex gap-1">
          {(['all', 'running', 'errors'] as FilterType[]).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-2 py-0.5 rounded text-xs ${
                filter === f
                  ? 'bg-blue-600 text-white'
                  : 'bg-dark-700 text-gray-400 hover:bg-dark-600'
              }`}
            >
              {f.charAt(0).toUpperCase() + f.slice(1)}
            </button>
          ))}
        </div>
      </div>
      <div className="p-2 overflow-y-auto flex-1 flex flex-col gap-1">
        {filteredActivities.map((activity) => (
          <div
            key={activity.id}
            className={`flex gap-2 p-2 bg-dark-900 rounded-md text-xs border-l-2 ${borderColor[activity.type]}`}
          >
            <span className="text-gray-500 w-14">{activity.timestamp}</span>
            <span className={`${agentColor[activity.type]} w-20`}>
              {activity.agentName}
            </span>
            <span className="flex-1 text-gray-200">{activity.content}</span>
            <span className={statusColor[activity.status]}>
              {statusIcon[activity.status]}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
