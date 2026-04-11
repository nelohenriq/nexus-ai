import { StatusDot } from './StatusDot'
import type { AgentState } from '@/types'

interface AgentBadgeProps {
  name: string
  state: AgentState
  showDot?: boolean
}

export function AgentBadge({ name, state, showDot = true }: AgentBadgeProps) {
  return (
    <span className="inline-flex items-center gap-1.5 px-2 py-0.5 bg-dark-700 rounded text-sm">
      {showDot && <StatusDot state={state} size="sm" />}
      <span className="text-gray-200">{name}</span>
    </span>
  )
}
