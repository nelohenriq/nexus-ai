import { Button } from '@/components/common/Button'

interface GlobalControlsProps {
  onStartAll?: () => void
  onPauseAll?: () => void
  onStopAll?: () => void
  onCheckpoint?: () => void
  onRestore?: () => void
  onLogs?: () => void
}

export function GlobalControls({
  onStartAll,
  onPauseAll,
  onStopAll,
  onCheckpoint,
  onRestore,
  onLogs,
}: GlobalControlsProps) {
  return (
    <div className="flex gap-1.5">
      <Button variant="success" size="sm" onClick={onStartAll}>▶ Start All</Button>
      <Button variant="warning" size="sm" onClick={onPauseAll}>⏸ Pause</Button>
      <Button variant="danger" size="sm" onClick={onStopAll}>⏹ Stop</Button>
      <Button variant="primary" size="sm" onClick={onCheckpoint}>💾 Checkpoint</Button>
      <Button variant="secondary" size="sm" className="!bg-purple-600" onClick={onRestore}>↩ Restore</Button>
      <Button variant="secondary" size="sm" onClick={onLogs}>📋 Logs</Button>
    </div>
  )
}
