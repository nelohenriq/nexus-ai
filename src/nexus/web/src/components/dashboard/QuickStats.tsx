import { StatusDot } from '@/components/common/StatusDot'

interface QuickStatsProps {
  running: number
  idle: number
  error: number
  totalTokens: number
  totalCost: number
}

export function QuickStats({ running, idle, error, totalTokens, totalCost }: QuickStatsProps) {
  return (
    <div className="flex items-center gap-6">
      <div className="flex items-center gap-2">
        <StatusDot state="running" />
        <span className="text-sm"><span className="font-semibold">{running}</span> <span className="text-gray-500">running</span></span>
      </div>
      <div className="flex items-center gap-2">
        <StatusDot state="idle" />
        <span className="text-sm"><span className="font-semibold">{idle}</span> <span className="text-gray-500">idle</span></span>
      </div>
      <div className="flex items-center gap-2">
        <StatusDot state="error" />
        <span className="text-sm"><span className="font-semibold">{error}</span> <span className="text-gray-500">error</span></span>
      </div>
      <span className="text-gray-600">|</span>
      <span className="text-sm"><span className="text-gray-500">Tokens:</span> <span className="font-semibold text-blue-400">{totalTokens.toLocaleString()}</span></span>
      <span className="text-sm"><span className="text-gray-500">Cost:</span> <span className="font-semibold text-yellow-400">${totalCost.toFixed(2)}</span></span>
    </div>
  )
}
