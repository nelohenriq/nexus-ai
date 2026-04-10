import { StatusDot } from '@/components/common/StatusDot'
import type { Agent } from '@/types'

interface AgentCardProps {
  agent: Agent
  onClick?: () => void
  isSelected?: boolean
}

export function AgentCard({ agent, onClick, isSelected }: AgentCardProps) {
  const borderClasses: Record<string, string> = {
    running: 'border-green-500 animate-pulse-green',
    idle: 'border-yellow-500',
    error: 'border-red-500 animate-pulse-red',
    paused: 'border-gray-500',
  }

  const stateText: Record<string, string> = {
    running: `Running • ${agent.tokens.toLocaleString()} tok`,
    idle: 'Idle',
    error: 'Error',
    paused: 'Paused',
  }

  const textColor: Record<string, string> = {
    running: 'text-green-500',
    idle: 'text-gray-500',
    error: 'text-red-500',
    paused: 'text-gray-500',
  }

  return (
    <div
      onClick={onClick}
      className={`
        bg-dark-800 rounded-lg p-3 cursor-pointer border-2
        ${borderClasses[agent.state]}
        ${isSelected ? 'ring-2 ring-blue-500' : ''}
        hover:bg-dark-700 transition-colors
      `}
    >
      <div className="flex items-center gap-2 mb-1">
        <StatusDot state={agent.state} />
        <span className="font-medium text-sm">{agent.name}</span>
      </div>
      <div className="text-xs text-gray-500">{agent.model}</div>
      <div className="text-xs mt-1">
        <span className={textColor[agent.state]}>{stateText[agent.state]}</span>
      </div>
    </div>
  )
}
