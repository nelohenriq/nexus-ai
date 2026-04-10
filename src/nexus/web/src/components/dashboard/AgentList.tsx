import { AgentCard } from './AgentCard'
import type { Agent } from '@/types'

interface AgentListProps {
  agents: Agent[]
  selectedId?: string
  onSelect?: (agent: Agent) => void
}

export function AgentList({ agents, selectedId, onSelect }: AgentListProps) {
  return (
    <div className="bg-dark-800 border border-dark-700 rounded-lg flex flex-col h-full">
      <div className="px-3 py-2 border-b border-dark-700 flex justify-between items-center">
        <span className="font-semibold text-sm">Agents</span>
        <span className="text-xs text-gray-500">{agents.length} total</span>
      </div>
      <div className="p-2 overflow-y-auto flex-1 flex flex-col gap-1">
        {agents.map((agent) => (
          <AgentCard
            key={agent.id}
            agent={agent}
            isSelected={agent.id === selectedId}
            onClick={() => onSelect?.(agent)}
          />
        ))}
      </div>
    </div>
  )
}
