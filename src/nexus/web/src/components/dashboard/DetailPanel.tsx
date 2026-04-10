import { StatusDot } from '@/components/common/StatusDot'
import { Button } from '@/components/common/Button'
import type { Agent } from '@/types'

interface DetailPanelProps {
  agent: Agent | null
  onPause?: () => void
  onStop?: () => void
  onChat?: () => void
}

export function DetailPanel({ agent, onPause, onStop, onChat }: DetailPanelProps) {
  if (!agent) {
    return (
      <div className="bg-dark-800 border border-dark-700 rounded-lg h-full flex items-center justify-center">
        <p className="text-gray-500 text-sm">Select an agent to view details</p>
      </div>
    )
  }

  return (
    <div className="bg-dark-800 border border-dark-700 rounded-lg flex flex-col h-full">
      <div className="px-3 py-2 border-b border-dark-700 flex justify-between items-center">
        <span className="font-semibold text-sm">Agent Details</span>
        <button className="text-gray-500 hover:text-gray-300 text-xs">⋮</button>
      </div>
      <div className="p-3 overflow-y-auto flex-1">
        <div className="mb-3">
          <div className="flex items-center gap-2 mb-1">
            <StatusDot state={agent.state} size="lg" />
            <span className="font-semibold">{agent.name}</span>
          </div>
          <p className="text-xs text-gray-500">
            {agent.model} • Created {agent.createdAt}
          </p>
        </div>
        <div className="grid grid-cols-2 gap-2 mb-3">
          <div className="bg-dark-900 rounded-md p-2 text-center">
            <div className="text-xs text-gray-500">Iterations</div>
            <div className="text-lg font-semibold text-blue-400">{agent.iterations}</div>
          </div>
          <div className="bg-dark-900 rounded-md p-2 text-center">
            <div className="text-xs text-gray-500">Tokens</div>
            <div className="text-lg font-semibold text-green-400">{agent.tokens.toLocaleString()}</div>
          </div>
          <div className="bg-dark-900 rounded-md p-2 text-center">
            <div className="text-xs text-gray-500">Cost</div>
            <div className="text-lg font-semibold text-yellow-400">${agent.cost.toFixed(2)}</div>
          </div>
          <div className="bg-dark-900 rounded-md p-2 text-center">
            <div className="text-xs text-gray-500">Latency</div>
            <div className="text-lg font-semibold text-purple-400">{agent.latency}ms</div>
          </div>
        </div>
        {agent.lastActivity && (
          <div className="mb-3">
            <div className="text-xs font-medium text-gray-400 mb-1">Current Activity</div>
            <div className="bg-dark-900 rounded-md p-2 text-xs">
              <div className="text-green-400">→ {agent.lastActivity}</div>
            </div>
          </div>
        )}
        <div className="flex gap-2 flex-wrap">
          <Button variant="warning" size="sm" onClick={onPause}>⏸ Pause</Button>
          <Button variant="danger" size="sm" onClick={onStop}>⏹ Stop</Button>
          <Button variant="primary" size="sm" onClick={onChat}>💬 Chat</Button>
        </div>
      </div>
    </div>
  )
}
