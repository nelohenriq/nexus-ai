import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'
import { SettingsCard } from '@/components/settings/SettingsCard'
import { APIKeysForm } from '@/components/settings/APIKeysForm'
import { ModelDefaultsForm } from '@/components/settings/ModelDefaultsForm'
import { AppearanceForm } from '@/components/settings/AppearanceForm'
import { Button } from '@/components/common/Button'

type SettingsCategory = 'api' | 'models' | 'templates' | 'appearance' | 'storage' | 'advanced' | null

const settingsCards = [
  {
    id: 'api' as const,
    icon: '🔑',
    title: 'API Keys',
    description: 'Manage API keys for LLM providers',
    status: '2 keys configured',
    statusVariant: 'success' as const
  },
  {
    id: 'models' as const,
    icon: '🤖',
    title: 'Model Defaults',
    description: 'Default models and parameters',
    status: 'gpt-4-turbo'
  },
  {
    id: 'templates' as const,
    icon: '📋',
    title: 'Agent Templates',
    description: 'Create and manage agent presets',
    status: '3 templates',
    statusVariant: 'warning' as const
  },
  {
    id: 'appearance' as const,
    icon: '🎨',
    title: 'Appearance',
    description: 'Theme and display options',
    status: 'Dark mode'
  },
  {
    id: 'storage' as const,
    icon: '💾',
    title: 'Storage',
    description: 'Data persistence and export',
    status: 'Local storage'
  },
  {
    id: 'advanced' as const,
    icon: '⚙️',
    title: 'Advanced',
    description: 'Experimental features',
    status: 'Debug off',
    statusVariant: 'error' as const
  },
]

export default function Settings() {
  const [expandedCard, setExpandedCard] = useState<SettingsCategory>(null)
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')

  const renderExpandedContent = (id: SettingsCategory) => {
    switch (id) {
      case 'api':
        return <APIKeysForm />
      case 'models':
        return <ModelDefaultsForm />
      case 'appearance':
        return <AppearanceForm theme={theme} onThemeChange={setTheme} />
      default:
        return <div className="text-gray-500">Settings coming soon...</div>
    }
  }

  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 p-6 overflow-auto">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-bold">Settings</h1>
          <div className="flex gap-2">
            <Button variant="secondary">Reset to Defaults</Button>
            <Button variant="primary">Save All</Button>
          </div>
        </div>
        <div className="grid grid-cols-3 gap-4">
          {settingsCards.map((card) => (
            <SettingsCard
              key={card.id}
              icon={card.icon}
              title={card.title}
              description={card.description}
              status={card.status}
              statusVariant={card.statusVariant}
              isExpanded={expandedCard === card.id}
              onClick={() => setExpandedCard(expandedCard === card.id ? null : card.id)}
            >
              {renderExpandedContent(card.id)}
            </SettingsCard>
          ))}
        </div>
      </div>
    </div>
  )
}
