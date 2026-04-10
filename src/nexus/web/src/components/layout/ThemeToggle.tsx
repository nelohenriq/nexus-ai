import { useTheme } from '@/hooks/useTheme'

export function ThemeToggle() {
  const { isDark, toggle } = useTheme()
  return (
    <button
      onClick={toggle}
      className="px-3 py-1.5 rounded-lg border border-gray-600 text-sm hover:bg-dark-700"
    >
      {isDark ? '☀️' : '🌙'}
    </button>
  )
}
