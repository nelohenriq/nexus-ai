import type { AgentState } from '@/types'

interface StatusDotProps {
  state: AgentState
  size?: 'sm' | 'md' | 'lg'
}

export function StatusDot({ state, size = 'md' }: StatusDotProps) {
  const sizeClasses = {
    sm: 'w-2 h-2',
    md: 'w-2.5 h-2.5',
    lg: 'w-4 h-4',
  }

  const colorClasses = {
    running: 'bg-green-500 shadow-[0_0_8px_#10b981]',
    idle: 'bg-yellow-500',
    error: 'bg-red-500 shadow-[0_0_8px_#ef4444]',
    paused: 'bg-gray-500',
  }

  const animationClasses = {
    running: 'animate-blink',
    idle: '',
    error: 'animate-fast-blink',
    paused: '',
  }

  return (
    <div
      className={`${sizeClasses[size]} ${colorClasses[state]} ${animationClasses[state]} rounded-full`}
    />
  )
}
