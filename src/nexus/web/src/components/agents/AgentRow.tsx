import { StatusDot } from '@/components/common/StatusDot'
import type { Agent, AgentState } from '@/types'

interface AgentRowProps {
  agent: Agent
  onClick: () => void
}

export function AgentRow({ agent, onClick }: AgentRowProps) {
  const formatTokens = (tokens: number) => {
    if (tokens >= 1000) return `${(tokens / 1000).toFixed(1)}K`
    return tokens.toString()
  }

  const stateColors: Record<AgentState, string> = {
    running: 'text-emerald-500',
    idle: 'text-yellow-500',
    error: 'text-red-500',
    paused: 'text-gray-500',
  }

  return (
    <div
      onClick={onClick}
      className="flex items-center justify-between p-4 bg-dark-800 border border-dark-600 rounded-lg cursor-pointer hover:bg-dark-750 hover:border-dark-500 transition-all"
    >
      <div className="flex items-center gap-3">
        <StatusDot state={agent.state} size="md" />
        <div>
          <p className="font-medium">{agent.name}</p>
          <p className="text-sm text-gray-500">{agent.model}</p>
        </div>
      </div>
      <div className="text-sm text-gray-400">
        {agent.state === 'error' ? (
          <span className={stateColors[agent.state]}>error</span>
        ) : (
          <span>
            {agent.iterations} iter &bull; {formatTokens(agent.tokens)} tok
          </span>
        )}
      </div>
    </div>
  )
}
