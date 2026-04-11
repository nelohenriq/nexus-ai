import { Button } from '@/components/common/Button'

interface AppearanceFormProps {
  theme: 'dark' | 'light'
  onThemeChange: (theme: 'dark' | 'light') => void
}

export function AppearanceForm({ theme, onThemeChange }: AppearanceFormProps) {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between py-3 border-b border-dark-600">
        <div>
          <p className="font-medium">Theme</p>
          <p className="text-sm text-gray-500">Choose your preferred color scheme</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => onThemeChange('dark')}
            className={`px-4 py-2 rounded-lg ${theme === 'dark' ? 'bg-indigo-600 text-white' : 'bg-dark-700 text-gray-400'}`}
          >
            Dark
          </button>
          <button
            onClick={() => onThemeChange('light')}
            className={`px-4 py-2 rounded-lg ${theme === 'light' ? 'bg-indigo-600 text-white' : 'bg-dark-700 text-gray-400'}`}
          >
            Light
          </button>
        </div>
      </div>
      <div className="flex items-center justify-between py-3 border-b border-dark-600">
        <div>
          <p className="font-medium">Animations</p>
          <p className="text-sm text-gray-500">Enable UI animations</p>
        </div>
        <div className="w-11 h-6 bg-indigo-600 rounded-full relative cursor-pointer">
          <div className="w-5 h-5 bg-white rounded-full absolute right-0.5 top-0.5" />
        </div>
      </div>
    </div>
  )
}
