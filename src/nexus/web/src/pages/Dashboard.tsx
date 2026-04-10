import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'
import { AgentList } from '@/components/dashboard/AgentList'
import { ActivityTimeline } from '@/components/dashboard/ActivityTimeline'
import { DetailPanel } from '@/components/dashboard/DetailPanel'
import { QuickStats } from '@/components/dashboard/QuickStats'
import { GlobalControls } from '@/components/dashboard/GlobalControls'
import type { Agent, Activity } from '@/types'

const mockAgents: Agent[] = [
  {
    id: '1',
    name: 'Research Agent',
    model: 'gpt-4-turbo',
    state: 'running',
    iterations: 5,
    tokens: 2340,
    cost: 0.47,
    latency: 245,
    createdAt: '2h ago',
    lastActivity: 'Searching web for "AI trends 2024"'
  },
  {
    id: '2',
    name: 'Code Assistant',
    model: 'claude-3-opus',
    state: 'running',
    iterations: 12,
    tokens: 8456,
    cost: 1.20,
    latency: 312,
    createdAt: '1h ago',
    lastActivity: 'Writing tests for auth module'
  },
  {
    id: '3',
    name: 'Summarizer',
    model: 'gpt-3.5-turbo',
    state: 'idle',
    iterations: 0,
    tokens: 0,
    cost: 0,
    latency: 0,
    createdAt: '30m ago'
  },
  {
    id: '4',
    name: 'Data Processor',
    model: 'gpt-4',
    state: 'error',
    iterations: 3,
    tokens: 890,
    cost: 0.18,
    latency: 0,
    createdAt: '45m ago',
    lastActivity: 'Rate limit exceeded'
  },
  {
    id: '5',
    name: 'Writer Bot',
    model: 'claude-3-sonnet',
    state: 'running',
    iterations: 8,
    tokens: 4210,
    cost: 0.63,
    latency: 198,
    createdAt: '15m ago',
    lastActivity: 'Drafting blog post section 3'
  },
]

const mockActivities: Activity[] = [
  { id: 'a1', timestamp: '18:42:15', agentId: '1', agentName: 'Research', type: 'action', content: 'Searching web for "AI trends 2024"', status: 'running' },
  { id: 'a2', timestamp: '18:42:10', agentId: '2', agentName: 'Code', type: 'action', content: 'Writing tests - iteration 12', status: 'running' },
  { id: 'a3', timestamp: '18:42:05', agentId: '1', agentName: 'A2A', type: 'a2a', content: 'Research → Code: "Get implementation details"', status: 'pending' },
  { id: 'a4', timestamp: '18:41:58', agentId: '4', agentName: 'DataProc', type: 'error', content: 'Rate limit exceeded - retrying', status: 'error' },
  { id: 'a5', timestamp: '18:41:45', agentId: '5', agentName: 'Writer', type: 'action', content: 'Drafting section 3...', status: 'running' },
  { id: 'a6', timestamp: '18:41:30', agentId: '0', agentName: 'System', type: 'system', content: 'Auto-checkpoint saved: 12.4K tokens', status: 'complete' },
]

export default function Dashboard() {
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null)
  const [agents] = useState(mockAgents)
  const [activities] = useState(mockActivities)

  const runningCount = agents.filter((a) => a.state === 'running').length
  const idleCount = agents.filter((a) => a.state === 'idle').length
  const errorCount = agents.filter((a) => a.state === 'error').length
  const totalTokens = agents.reduce((sum, a) => sum + a.tokens, 0)
  const totalCost = agents.reduce((sum, a) => sum + a.cost, 0)

  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header onNewAgent={() => console.log('New agent')} />
      <TabNav />
      <div className="flex-1 p-2 overflow-hidden">
        <div className="grid grid-cols-[280px_1fr_300px] gap-2 h-full">
          <AgentList agents={agents} selectedId={selectedAgent?.id} onSelect={setSelectedAgent} />
          <ActivityTimeline activities={activities} />
          <DetailPanel
            agent={selectedAgent}
            onPause={() => console.log('Pause')}
            onStop={() => console.log('Stop')}
            onChat={() => console.log('Chat')}
          />
        </div>
      </div>
      <div className="px-2 pb-2">
        <div className="bg-dark-800 border border-dark-700 rounded-lg p-2 flex items-center justify-between">
          <QuickStats
            running={runningCount}
            idle={idleCount}
            error={errorCount}
            totalTokens={totalTokens}
            totalCost={totalCost}
          />
          <GlobalControls
            onStartAll={() => console.log('Start all')}
            onPauseAll={() => console.log('Pause all')}
            onStopAll={() => console.log('Stop all')}
            onCheckpoint={() => console.log('Checkpoint')}
            onRestore={() => console.log('Restore')}
            onLogs={() => console.log('Logs')}
          />
        </div>
      </div>
    </div>
  )
}
