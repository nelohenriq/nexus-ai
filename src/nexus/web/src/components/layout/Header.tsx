import { ThemeToggle } from './ThemeToggle'

interface HeaderProps {
  onNewAgent?: () => void
}

export function Header({ onNewAgent }: HeaderProps) {
  return (
    <header className="flex justify-between items-center px-4 py-3 bg-dark-800 border-b border-dark-700">
      <div className="flex items-center gap-4">
        <span className="font-bold text-lg">NEXUS</span>
        <span className="px-2 py-0.5 rounded text-xs bg-blue-600">v2.0</span>
      </div>
      <div className="flex gap-2 items-center">
        <ThemeToggle />
        <button
          onClick={onNewAgent}
          className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-sm hover:bg-blue-700"
        >
          + Agent
        </button>
      </div>
    </header>
  )
}
