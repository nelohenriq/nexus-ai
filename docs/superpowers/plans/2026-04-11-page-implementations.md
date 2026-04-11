# NEXUS Web Gateway - Page Implementations

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement 5 placeholder pages for the NEXUS Web Gateway: Settings, Agents, Chat, A2A Requests, and Knowledge Graph.

**Architecture:** React components using existing design system (TailwindCSS, dark theme). Each page is self-contained with its own components directory. Shared components use existing common components (StatusDot, Button).

**Tech Stack:** React 18, TypeScript, TailwindCSS 3.4, Vite 5

---

## File Structure

```
src/nexus/web/src/
├── components/
│   ├── common/
│   │   ├── StatusDot.tsx        (existing)
│   │   ├── Button.tsx           (existing)
│   │   ├── AgentBadge.tsx       (NEW - Task 1)
│   │   ├── RequestBadge.tsx     (NEW - Task 2)
│   │   └── Input.tsx            (NEW - Task 3)
│   ├── settings/
│   │   ├── SettingsCard.tsx     (NEW - Task 4)
│   │   └── SettingsModal.tsx    (NEW - Task 5)
│   ├── agents/
│   │   ├── AgentRow.tsx         (NEW - Task 9)
│   │   └── AgentDetailModal.tsx (NEW - Task 10)
│   ├── chat/
│   │   ├── AgentSidebar.tsx     (NEW - Task 13)
│   │   ├── ChatHeader.tsx       (NEW - Task 14)
│   │   ├── ChatMessages.tsx     (NEW - Task 15)
│   │   └── ChatInput.tsx        (NEW - Task 16)
│   ├── a2a/
│   │   ├── TimelineTabBar.tsx   (NEW - Task 19)
│   │   └── TimelineItem.tsx     (NEW - Task 20)
│   └── knowledge/
│       ├── GraphCanvas.tsx      (NEW - Task 23)
│       ├── KnowledgeDetail.tsx  (NEW - Task 24)
│       └── KnowledgeList.tsx    (NEW - Task 25)
├── pages/
│   ├── Settings.tsx             (MODIFY - Task 6-8)
│   ├── Agents.tsx               (MODIFY - Task 11-12)
│   ├── Chat.tsx                 (MODIFY - Task 17-18)
│   ├── A2ARequests.tsx          (MODIFY - Task 21-22)
│   └── KnowledgeGraph.tsx       (MODIFY - Task 26-28)
└── types/
    └── index.ts                 (MODIFY - Task 29)
```

---

## Phase 1: Shared Components (Tasks 1-3)

### Task 1: AgentBadge Component

**Files:**
- Create: `src/nexus/web/src/components/common/AgentBadge.tsx`

- [ ] **Step 1: Create AgentBadge component**
```tsx
import { StatusDot } from './StatusDot'
import type { AgentState } from '@/types'

interface AgentBadgeProps {
  name: string
  state: AgentState
  showDot?: boolean
}

export function AgentBadge({ name, state, showDot = true }: AgentBadgeProps) {
  return (
    <span className="inline-flex items-center gap-1.5 px-2 py-0.5 bg-dark-700 rounded text-sm">
      {showDot && <StatusDot state={state} size="sm" />}
      <span className="text-gray-200">{name}</span>
    </span>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/common/AgentBadge.tsx
git commit -m "feat(web): add AgentBadge component"
```

---

### Task 2: RequestBadge Component

**Files:**
- Create: `src/nexus/web/src/components/common/RequestBadge.tsx`

- [ ] **Step 1: Create RequestBadge component**
```tsx
interface RequestBadgeProps {
  from: string
  to: string
}

export function RequestBadge({ from, to }: RequestBadgeProps) {
  return (
    <span className="inline-flex items-center gap-1.5 text-sm">
      <span className="px-2 py-0.5 bg-dark-700 rounded text-indigo-400">{from}</span>
      <span className="text-gray-500">→</span>
      <span className="px-2 py-0.5 bg-dark-700 rounded text-emerald-400">{to}</span>
    </span>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/common/RequestBadge.tsx
git commit -m "feat(web): add RequestBadge component"
```

---

### Task 3: Input Component

**Files:**
- Create: `src/nexus/web/src/components/common/Input.tsx`

- [ ] **Step 1: Create Input component**
```tsx
import type { InputHTMLAttributes } from 'react'

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string
}

export function Input({ label, className = '', ...props }: InputProps) {
  return (
    <div className="flex flex-col gap-1.5">
      {label && <label className="text-xs text-gray-400 uppercase">{label}</label>}
      <input
        className={`px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-indigo-500 transition-colors ${className}`}
        {...props}
      />
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/common/Input.tsx
git commit -m "feat(web): add Input component"
```

---

## Phase 2: Settings Page (Tasks 4-8)

### Task 4: SettingsCard Component

**Files:**
- Create: `src/nexus/web/src/components/settings/SettingsCard.tsx`

- [ ] **Step 1: Create SettingsCard component**
```tsx
import type { ReactNode } from 'react'

interface SettingsCardProps {
  icon: string
  title: string
  description: string
  status: string
  statusVariant?: 'default' | 'warning' | 'error' | 'success'
  isExpanded: boolean
  onClick: () => void
  children: ReactNode
}

export function SettingsCard({
  icon,
  title,
  description,
  status,
  statusVariant = 'default',
  isExpanded,
  onClick,
  children,
}: SettingsCardProps) {
  const statusColors = {
    default: 'text-indigo-400',
    warning: 'text-yellow-500',
    error: 'text-red-500',
    success: 'text-emerald-500',
  }

  if (isExpanded) {
    return (
      <div className="col-span-3 bg-dark-800 border border-indigo-500 rounded-xl p-6">
        <div className="flex items-center justify-between mb-6">
          <h3 className="text-lg font-semibold flex items-center gap-2">
            <span>{icon}</span>
            {title}
          </h3>
          <button
            onClick={onClick}
            className="text-sm text-gray-400 hover:text-gray-200 transition-colors"
          >
            Close
          </button>
        </div>
        <div className="space-y-4">{children}</div>
      </div>
    )
  }

  return (
    <div
      onClick={onClick}
      className="bg-dark-800 border border-dark-600 rounded-xl p-5 cursor-pointer hover:border-dark-500 hover:bg-dark-750 transition-all"
    >
      <div className="w-10 h-10 bg-dark-700 rounded-lg flex items-center justify-center mb-3 text-xl">
        {icon}
      </div>
      <h3 className="font-semibold mb-1">{title}</h3>
      <p className="text-sm text-gray-500 mb-3">{description}</p>
      <p className={`text-sm ${statusColors[statusVariant]}`}>{status}</p>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/settings/SettingsCard.tsx
git commit -m "feat(web): add SettingsCard component"
```

---

### Task 5: Settings Category Forms

**Files:**
- Create: `src/nexus/web/src/components/settings/APIKeysForm.tsx`
- Create: `src/nexus/web/src/components/settings/ModelDefaultsForm.tsx`
- Create: `src/nexus/web/src/components/settings/AppearanceForm.tsx`

- [ ] **Step 1: Create APIKeysForm**
```tsx
import { useState } from 'react'
import { Input } from '@/components/common/Input'
import { Button } from '@/components/common/Button'

export function APIKeysForm() {
  const [openaiKey, setOpenaiKey] = useState('sk-****')
  const [anthropicKey, setAnthropicKey] = useState('')
  const [provider, setProvider] = useState('openai')

  return (
    <div className="space-y-4">
      <Input
        label="OpenAI API Key"
        type="password"
        value={openaiKey}
        onChange={(e) => setOpenaiKey(e.target.value)}
        placeholder="sk-..."
      />
      <Input
        label="Anthropic API Key"
        type="password"
        value={anthropicKey}
        onChange={(e) => setAnthropicKey(e.target.value)}
        placeholder="sk-ant-..."
      />
      <div className="flex flex-col gap-1.5">
        <label className="text-xs text-gray-400 uppercase">Default Provider</label>
        <select
          value={provider}
          onChange={(e) => setProvider(e.target.value)}
          className="px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-gray-200 focus:outline-none focus:border-indigo-500"
        >
          <option value="openai">OpenAI</option>
          <option value="anthropic">Anthropic</option>
          <option value="local">Local (Ollama)</option>
        </select>
      </div>
      <div className="flex justify-end pt-2">
        <Button variant="primary">Save Keys</Button>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Create ModelDefaultsForm**
```tsx
import { useState } from 'react'
import { Input } from '@/components/common/Input'
import { Button } from '@/components/common/Button'

export function ModelDefaultsForm() {
  const [model, setModel] = useState('gpt-4-turbo')
  const [temperature, setTemperature] = useState('0.7')
  const [maxTokens, setMaxTokens] = useState('4096')

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-1.5">
        <label className="text-xs text-gray-400 uppercase">Default Model</label>
        <select
          value={model}
          onChange={(e) => setModel(e.target.value)}
          className="px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-gray-200 focus:outline-none focus:border-indigo-500"
        >
          <option value="gpt-4-turbo">GPT-4 Turbo</option>
          <option value="gpt-4">GPT-4</option>
          <option value="gpt-3.5-turbo">GPT-3.5 Turbo</option>
          <option value="claude-3-opus">Claude 3 Opus</option>
          <option value="claude-3-sonnet">Claude 3 Sonnet</option>
        </select>
      </div>
      <Input
        label="Temperature"
        type="number"
        min="0"
        max="2"
        step="0.1"
        value={temperature}
        onChange={(e) => setTemperature(e.target.value)}
      />
      <Input
        label="Max Tokens"
        type="number"
        value={maxTokens}
        onChange={(e) => setMaxTokens(e.target.value)}
      />
      <div className="flex justify-end pt-2">
        <Button variant="primary">Save Defaults</Button>
      </div>
    </div>
  )
}
```

- [ ] **Step 3: Create AppearanceForm**
```tsx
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
```

- [ ] **Step 4: Commit**
```bash
git add src/nexus/web/src/components/settings/
git commit -m "feat(web): add settings form components"
```

---

### Task 6: Settings Page Implementation

**Files:**
- Modify: `src/nexus/web/src/pages/Settings.tsx`

- [ ] **Step 1: Implement Settings page**
```tsx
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
  { id: 'api' as const, icon: '🔑', title: 'API Keys', description: 'Manage API keys for LLM providers', status: '2 keys configured', statusVariant: 'success' as const },
  { id: 'models' as const, icon: '🤖', title: 'Model Defaults', description: 'Default models and parameters', status: 'gpt-4-turbo' },
  { id: 'templates' as const, icon: '📋', title: 'Agent Templates', description: 'Create and manage agent presets', status: '3 templates', statusVariant: 'warning' as const },
  { id: 'appearance' as const, icon: '🎨', title: 'Appearance', description: 'Theme and display options', status: 'Dark mode' },
  { id: 'storage' as const, icon: '💾', title: 'Storage', description: 'Data persistence and export', status: 'Local storage' },
  { id: 'advanced' as const, icon: '⚙️', title: 'Advanced', description: 'Experimental features', status: 'Debug off', statusVariant: 'error' as const },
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
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/pages/Settings.tsx
git commit -m "feat(web): implement Settings page with expandable cards"
```

---

### Task 7: Add Settings Index Export

**Files:**
- Create: `src/nexus/web/src/components/settings/index.ts`

- [ ] **Step 1: Create index export**
```tsx
export { SettingsCard } from './SettingsCard'
export { APIKeysForm } from './APIKeysForm'
export { ModelDefaultsForm } from './ModelDefaultsForm'
export { AppearanceForm } from './AppearanceForm'
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/settings/index.ts
git commit -m "feat(web): add settings components index"
```

---

### Task 8: Verify Settings Page

- [ ] **Step 1: Build frontend**
Run: `cd src/nexus/web && npm run build`
Expected: Build succeeds without errors

- [ ] **Step 2: Visual check (optional)**
Run: `cd src/nexus/web && npm run dev`
Open: http://localhost:5173/settings
Expected: Settings page with 6 cards, clicking expands/collapses

---

## Phase 3: Agents Page (Tasks 9-12)

### Task 9: AgentRow Component

**Files:**
- Create: `src/nexus/web/src/components/agents/AgentRow.tsx`

- [ ] **Step 1: Create AgentRow component**
```tsx
import { StatusDot } from '@/components/common/StatusDot'
import type { Agent, AgentState } from '@/types'

interface AgentRowProps {
  agent: Agent
  onClick: () => void
}

export function AgentRow({ agent, onClick }: AgentRowProps) {
  const formatTokens = (tokens: number) => {
    if (tokens >= 1000) return `${(tokens / 1000).toFixed(1)}K`
    return tokens.toString()
  }

  const stateColors: Record<AgentState, string> = {
    running: 'text-emerald-500',
    idle: 'text-yellow-500',
    error: 'text-red-500',
    paused: 'text-gray-500',
  }

  return (
    <div
      onClick={onClick}
      className="flex items-center justify-between p-4 bg-dark-800 border border-dark-600 rounded-lg cursor-pointer hover:bg-dark-750 hover:border-dark-500 transition-all"
    >
      <div className="flex items-center gap-3">
        <StatusDot state={agent.state} size="md" />
        <div>
          <p className="font-medium">{agent.name}</p>
          <p className="text-sm text-gray-500">{agent.model}</p>
        </div>
      </div>
      <div className="text-sm text-gray-400">
        {agent.state === 'error' ? (
          <span className={stateColors[agent.state]}>error</span>
        ) : (
          <span>
            {agent.iterations} iter • {formatTokens(agent.tokens)} tok
          </span>
        )}
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/agents/AgentRow.tsx
git commit -m "feat(web): add AgentRow component"
```

---

### Task 10: AgentDetailModal Component

**Files:**
- Create: `src/nexus/web/src/components/agents/AgentDetailModal.tsx`

- [ ] **Step 1: Create AgentDetailModal component**
```tsx
import { Button } from '@/components/common/Button'
import { StatusDot } from '@/components/common/StatusDot'
import type { Agent } from '@/types'

interface AgentDetailModalProps {
  agent: Agent
  isOpen: boolean
  onClose: () => void
  onPause: () => void
  onStop: () => void
  onChat: () => void
  onDelete: () => void
}

export function AgentDetailModal({
  agent,
  isOpen,
  onClose,
  onPause,
  onStop,
  onChat,
  onDelete,
}: AgentDetailModalProps) {
  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={onClose}>
      <div
        className="bg-dark-800 border border-dark-600 rounded-xl p-6 w-full max-w-md"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-3">
            <StatusDot state={agent.state} size="lg" />
            <h2 className="text-xl font-bold">{agent.name}</h2>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-200 text-2xl">
            ×
          </button>
        </div>

        <div className="space-y-3 mb-6">
          <div className="flex justify-between py-2 border-b border-dark-600">
            <span className="text-gray-400">Model</span>
            <span>{agent.model}</span>
          </div>
          <div className="flex justify-between py-2 border-b border-dark-600">
            <span className="text-gray-400">State</span>
            <span className="capitalize">{agent.state}</span>
          </div>
          <div className="flex justify-between py-2 border-b border-dark-600">
            <span className="text-gray-400">Iterations</span>
            <span>{agent.iterations}</span>
          </div>
          <div className="flex justify-between py-2 border-b border-dark-600">
            <span className="text-gray-400">Tokens</span>
            <span>{agent.tokens.toLocaleString()}</span>
          </div>
          <div className="flex justify-between py-2 border-b border-dark-600">
            <span className="text-gray-400">Cost</span>
            <span>${agent.cost.toFixed(2)}</span>
          </div>
          <div className="flex justify-between py-2 border-b border-dark-600">
            <span className="text-gray-400">Created</span>
            <span>{agent.createdAt}</span>
          </div>
          {agent.lastActivity && (
            <div className="py-2">
              <span className="text-gray-400">Last Activity</span>
              <p className="text-sm text-gray-300 mt-1">{agent.lastActivity}</p>
            </div>
          )}
        </div>

        <div className="flex gap-2">
          {agent.state === 'running' && (
            <Button variant="warning" onClick={onPause} className="flex-1">
              Pause
            </Button>
          )}
          <Button variant="danger" onClick={onStop} className="flex-1">
            Stop
          </Button>
          <Button variant="primary" onClick={onChat} className="flex-1">
            Chat
          </Button>
        </div>
        <Button variant="secondary" onClick={onDelete} className="w-full mt-2">
          Delete Agent
        </Button>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/agents/AgentDetailModal.tsx
git commit -m "feat(web): add AgentDetailModal component"
```

---

### Task 11: Agents Page Implementation

**Files:**
- Modify: `src/nexus/web/src/pages/Agents.tsx`

- [ ] **Step 1: Implement Agents page**
```tsx
import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'
import { AgentRow } from '@/components/agents/AgentRow'
import { AgentDetailModal } from '@/components/agents/AgentDetailModal'
import { Button } from '@/components/common/Button'
import { Input } from '@/components/common/Input'
import type { Agent } from '@/types'

const mockAgents: Agent[] = [
  { id: '1', name: 'Research Agent', model: 'gpt-4-turbo', state: 'running', iterations: 5, tokens: 2340, cost: 0.47, latency: 245, createdAt: '2h ago', lastActivity: 'Searching web for "AI trends 2024"' },
  { id: '2', name: 'Code Assistant', model: 'claude-3-opus', state: 'running', iterations: 12, tokens: 8456, cost: 1.20, latency: 312, createdAt: '1h ago', lastActivity: 'Writing tests for auth module' },
  { id: '3', name: 'Summarizer', model: 'gpt-3.5-turbo', state: 'idle', iterations: 0, tokens: 0, cost: 0, latency: 0, createdAt: '30m ago' },
  { id: '4', name: 'Data Processor', model: 'gpt-4', state: 'error', iterations: 3, tokens: 890, cost: 0.18, latency: 0, createdAt: '45m ago', lastActivity: 'Rate limit exceeded' },
  { id: '5', name: 'Writer Bot', model: 'claude-3-sonnet', state: 'running', iterations: 8, tokens: 4210, cost: 0.63, latency: 198, createdAt: '15m ago', lastActivity: 'Drafting blog post section 3' },
]

export default function Agents() {
  const [agents] = useState(mockAgents)
  const [search, setSearch] = useState('')
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null)

  const filteredAgents = agents.filter((a) =>
    a.name.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 p-6 overflow-auto">
        <div className="flex items-center gap-4 mb-6">
          <Button variant="primary">+ New Agent</Button>
          <input
            type="text"
            placeholder="Search agents..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="flex-1 max-w-md px-4 py-2 bg-dark-800 border border-dark-600 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-indigo-500"
          />
        </div>
        <div className="space-y-2">
          {filteredAgents.map((agent) => (
            <AgentRow
              key={agent.id}
              agent={agent}
              onClick={() => setSelectedAgent(agent)}
            />
          ))}
        </div>
      </div>

      <AgentDetailModal
        agent={selectedAgent!}
        isOpen={selectedAgent !== null}
        onClose={() => setSelectedAgent(null)}
        onPause={() => console.log('Pause', selectedAgent?.id)}
        onStop={() => console.log('Stop', selectedAgent?.id)}
        onChat={() => console.log('Chat', selectedAgent?.id)}
        onDelete={() => console.log('Delete', selectedAgent?.id)}
      />
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/pages/Agents.tsx
git commit -m "feat(web): implement Agents page with table list"
```

---

### Task 12: Add Agents Index Export

**Files:**
- Create: `src/nexus/web/src/components/agents/index.ts`

- [ ] **Step 1: Create index export**
```tsx
export { AgentRow } from './AgentRow'
export { AgentDetailModal } from './AgentDetailModal'
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/agents/index.ts
git commit -m "feat(web): add agents components index"
```

---

## Phase 4: Chat Page (Tasks 13-18)

### Task 13: AgentSidebar Component

**Files:**
- Create: `src/nexus/web/src/components/chat/AgentSidebar.tsx`

- [ ] **Step 1: Create AgentSidebar component**
```tsx
import { StatusDot } from '@/components/common/StatusDot'
import type { Agent } from '@/types'

interface AgentSidebarProps {
  agents: Agent[]
  selectedId: string | null
  onSelect: (agent: Agent) => void
}

export function AgentSidebar({ agents, selectedId, onSelect }: AgentSidebarProps) {
  return (
    <div className="w-48 bg-dark-800 border-r border-dark-600 flex flex-col">
      <div className="p-3 border-b border-dark-600">
        <h3 className="text-xs text-gray-500 uppercase font-semibold">Agents</h3>
      </div>
      <div className="flex-1 overflow-auto p-2 space-y-1">
        {agents.map((agent) => (
          <button
            key={agent.id}
            onClick={() => onSelect(agent)}
            className={`w-full flex items-center gap-2 px-3 py-2 rounded-lg text-left transition-colors ${
              selectedId === agent.id
                ? 'bg-indigo-600 text-white'
                : 'hover:bg-dark-700 text-gray-300'
            }`}
          >
            <StatusDot state={agent.state} size="sm" />
            <span className="truncate text-sm">{agent.name}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/chat/AgentSidebar.tsx
git commit -m "feat(web): add AgentSidebar component"
```

---

### Task 14: ChatHeader Component

**Files:**
- Create: `src/nexus/web/src/components/chat/ChatHeader.tsx`

- [ ] **Step 1: Create ChatHeader component**
```tsx
import { StatusDot } from '@/components/common/StatusDot'
import { Button } from '@/components/common/Button'
import type { Agent } from '@/types'

interface ChatHeaderProps {
  agent: Agent | null
  onClearHistory: () => void
}

export function ChatHeader({ agent, onClearHistory }: ChatHeaderProps) {
  if (!agent) {
    return (
      <div className="h-14 px-4 flex items-center border-b border-dark-600">
        <span className="text-gray-500">Select an agent to start chatting</span>
      </div>
    )
  }

  return (
    <div className="h-14 px-4 flex items-center justify-between border-b border-dark-600">
      <div className="flex items-center gap-3">
        <StatusDot state={agent.state} size="md" />
        <div>
          <h2 className="font-semibold">{agent.name}</h2>
          <p className="text-xs text-gray-500">{agent.model}</p>
        </div>
      </div>
      <Button variant="secondary" size="sm" onClick={onClearHistory}>
        Clear History
      </Button>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/chat/ChatHeader.tsx
git commit -m "feat(web): add ChatHeader component"
```

---

### Task 15: ChatMessages Component

**Files:**
- Create: `src/nexus/web/src/components/chat/ChatMessages.tsx`

- [ ] **Step 1: Create ChatMessages component**
```tsx
import { useEffect, useRef } from 'react'
import type { ChatMessage } from '@/types'

interface ChatMessagesProps {
  messages: ChatMessage[]
  agentName: string
}

export function ChatMessages({ messages, agentName }: ChatMessagesProps) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (messages.length === 0) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <p className="text-gray-500">No messages yet. Start a conversation!</p>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-auto p-4 space-y-4">
      {messages.map((msg) => (
        <div
          key={msg.id}
          className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
        >
          <div
            className={`max-w-[70%] px-4 py-2 rounded-2xl ${
              msg.role === 'user'
                ? 'bg-indigo-600 text-white rounded-br-md'
                : 'bg-dark-700 text-gray-200 rounded-bl-md'
            }`}
          >
            {msg.role === 'assistant' && (
              <p className="text-xs text-indigo-400 mb-1">{agentName}</p>
            )}
            <p className="text-sm">{msg.content}</p>
            {msg.isStreaming && (
              <span className="inline-block w-2 h-4 ml-1 bg-indigo-400 animate-pulse" />
            )}
          </div>
        </div>
      ))}
      <div ref={bottomRef} />
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/chat/ChatMessages.tsx
git commit -m "feat(web): add ChatMessages component"
```

---

### Task 16: ChatInput Component

**Files:**
- Create: `src/nexus/web/src/components/chat/ChatInput.tsx`

- [ ] **Step 1: Create ChatInput component**
```tsx
import { useState, KeyboardEvent } from 'react'
import { Button } from '@/components/common/Button'

interface ChatInputProps {
  onSend: (message: string) => void
  disabled?: boolean
}

export function ChatInput({ onSend, disabled = false }: ChatInputProps) {
  const [value, setValue] = useState('')

  const handleSend = () => {
    if (value.trim() && !disabled) {
      onSend(value.trim())
      setValue('')
    }
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div className="h-16 px-4 flex items-center gap-3 border-t border-dark-600">
      <input
        type="text"
        placeholder="Type a message..."
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        className="flex-1 px-4 py-2 bg-dark-700 border border-dark-600 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
      />
      <Button variant="primary" onClick={handleSend} disabled={!value.trim() || disabled}>
        Send
      </Button>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/chat/ChatInput.tsx
git commit -m "feat(web): add ChatInput component"
```

---

### Task 17: Chat Page Implementation

**Files:**
- Modify: `src/nexus/web/src/pages/Chat.tsx`

- [ ] **Step 1: Implement Chat page**
```tsx
import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'
import { AgentSidebar } from '@/components/chat/AgentSidebar'
import { ChatHeader } from '@/components/chat/ChatHeader'
import { ChatMessages } from '@/components/chat/ChatMessages'
import { ChatInput } from '@/components/chat/ChatInput'
import type { Agent, ChatMessage } from '@/types'

const mockAgents: Agent[] = [
  { id: '1', name: 'Research Agent', model: 'gpt-4-turbo', state: 'running', iterations: 5, tokens: 2340, cost: 0.47, latency: 245, createdAt: '2h ago' },
  { id: '2', name: 'Code Assistant', model: 'claude-3-opus', state: 'running', iterations: 12, tokens: 8456, cost: 1.20, latency: 312, createdAt: '1h ago' },
  { id: '3', name: 'Summarizer', model: 'gpt-3.5-turbo', state: 'idle', iterations: 0, tokens: 0, cost: 0, latency: 0, createdAt: '30m ago' },
]

const mockMessages: Record<string, ChatMessage[]> = {
  '1': [
    { id: 'm1', role: 'assistant', content: 'Hello! How can I help you today?', timestamp: '18:40:00' },
    { id: 'm2', role: 'user', content: 'Search for AI trends 2024', timestamp: '18:40:30' },
    { id: 'm3', role: 'assistant', content: 'I found several articles on AI trends for 2024. Key themes include: multimodal AI, agentic workflows, and AI safety. Would you like me to summarize the main findings?', timestamp: '18:41:00' },
  ],
  '2': [
    { id: 'm4', role: 'assistant', content: 'Ready to help with coding tasks!', timestamp: '18:42:00' },
  ],
}

export default function Chat() {
  const [agents] = useState(mockAgents)
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])

  const handleSelectAgent = (agent: Agent) => {
    setSelectedAgent(agent)
    setMessages(mockMessages[agent.id] || [])
  }

  const handleSend = (content: string) => {
    if (!selectedAgent) return
    const newMessage: ChatMessage = {
      id: `m${Date.now()}`,
      role: 'user',
      content,
      timestamp: new Date().toLocaleTimeString(),
    }
    setMessages((prev) => [...prev, newMessage])
    // TODO: Send to backend via WebSocket
  }

  const handleClearHistory = () => {
    setMessages([])
  }

  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 flex overflow-hidden">
        <AgentSidebar
          agents={agents}
          selectedId={selectedAgent?.id || null}
          onSelect={handleSelectAgent}
        />
        <div className="flex-1 flex flex-col">
          <ChatHeader agent={selectedAgent} onClearHistory={handleClearHistory} />
          <ChatMessages messages={messages} agentName={selectedAgent?.name || 'Agent'} />
          <ChatInput onSend={handleSend} disabled={!selectedAgent} />
        </div>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/pages/Chat.tsx
git commit -m "feat(web): implement Chat page with sidebar"
```

---

### Task 18: Add Chat Index Export

**Files:**
- Create: `src/nexus/web/src/components/chat/index.ts`

- [ ] **Step 1: Create index export**
```tsx
export { AgentSidebar } from './AgentSidebar'
export { ChatHeader } from './ChatHeader'
export { ChatMessages } from './ChatMessages'
export { ChatInput } from './ChatInput'
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/chat/index.ts
git commit -m "feat(web): add chat components index"
```

---

## Phase 5: A2A Requests Page (Tasks 19-22)

### Task 19: TimelineTabBar Component

**Files:**
- Create: `src/nexus/web/src/components/a2a/TimelineTabBar.tsx`

- [ ] **Step 1: Create TimelineTabBar component**
```tsx
interface TimelineTabBarProps {
  activeTab: 'live' | 'history'
  onTabChange: (tab: 'live' | 'history') => void
  pendingCount: number
}

export function TimelineTabBar({ activeTab, onTabChange, pendingCount }: TimelineTabBarProps) {
  return (
    <div className="flex gap-1 border-b border-dark-600 pb-3 mb-4">
      <button
        onClick={() => onTabChange('live')}
        className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
          activeTab === 'live'
            ? 'bg-indigo-600 text-white'
            : 'text-gray-400 hover:text-gray-200'
        }`}
      >
        Live Feed
        {pendingCount > 0 && (
          <span className="ml-2 px-1.5 py-0.5 bg-red-500 text-white text-xs rounded-full">
            {pendingCount}
          </span>
        )}
      </button>
      <button
        onClick={() => onTabChange('history')}
        className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
          activeTab === 'history'
            ? 'bg-indigo-600 text-white'
            : 'text-gray-400 hover:text-gray-200'
        }`}
      >
        History
      </button>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/a2a/TimelineTabBar.tsx
git commit -m "feat(web): add TimelineTabBar component"
```

---

### Task 20: TimelineItem Component

**Files:**
- Create: `src/nexus/web/src/components/a2a/TimelineItem.tsx`

- [ ] **Step 1: Create TimelineItem component**
```tsx
import { Button } from '@/components/common/Button'
import { RequestBadge } from '@/components/common/RequestBadge'
import type { A2ARequest } from '@/types'

interface TimelineItemProps {
  request: A2ARequest
  onApprove: () => void
  onDeny: () => void
}

export function TimelineItem({ request, onApprove, onDeny }: TimelineItemProps) {
  const statusColors = {
    pending: 'bg-yellow-500',
    approved: 'bg-emerald-500',
    denied: 'bg-red-500',
  }

  const statusTextColors = {
    pending: 'text-yellow-500',
    approved: 'text-emerald-500',
    denied: 'text-red-500',
  }

  return (
    <div className="relative pl-6 pb-6">
      {/* Timeline line */}
      <div className="absolute left-[7px] top-3 bottom-0 w-0.5 bg-dark-600" />
      
      {/* Status dot */}
      <div className={`absolute left-0 top-2 w-4 h-4 rounded-full ${statusColors[request.status]}`} />

      <div className="bg-dark-800 border border-dark-600 rounded-lg p-4">
        <div className="flex items-center justify-between mb-2">
          <RequestBadge from={request.fromAgent} to={request.toAgent} />
          <div className="flex items-center gap-2">
            <span className="text-xs text-gray-500">{request.timestamp}</span>
            <span className={`text-xs font-medium ${statusTextColors[request.status]} capitalize`}>
              {request.status}
            </span>
          </div>
        </div>
        <p className="text-sm text-gray-300 mb-3">{request.content}</p>
        {request.status === 'pending' && (
          <div className="flex gap-2">
            <Button variant="success" size="sm" onClick={onApprove}>
              Approve
            </Button>
            <Button variant="danger" size="sm" onClick={onDeny}>
              Deny
            </Button>
          </div>
        )}
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/a2a/TimelineItem.tsx
git commit -m "feat(web): add TimelineItem component"
```

---

### Task 21: A2A Requests Page Implementation

**Files:**
- Modify: `src/nexus/web/src/pages/A2ARequests.tsx`

- [ ] **Step 1: Implement A2A Requests page**
```tsx
import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'
import { TimelineTabBar } from '@/components/a2a/TimelineTabBar'
import { TimelineItem } from '@/components/a2a/TimelineItem'
import type { A2ARequest } from '@/types'

const mockRequests: A2ARequest[] = [
  { id: '1', fromAgent: 'Research', toAgent: 'Code', content: 'Get implementation details for auth module', status: 'pending', timestamp: '18:42:15' },
  { id: '2', fromAgent: 'Analyst', toAgent: 'Writer', content: 'Provide summary of Q3 data', status: 'approved', timestamp: '18:41:30' },
  { id: '3', fromAgent: 'Code', toAgent: 'Research', content: 'Request code review for PR #42', status: 'denied', timestamp: '18:40:45' },
  { id: '4', fromAgent: 'Writer', toAgent: 'Summarizer', content: 'Condense article to 500 words', status: 'pending', timestamp: '18:39:20' },
  { id: '5', fromAgent: 'Data', toAgent: 'Analyst', content: 'Process sales data from CSV', status: 'approved', timestamp: '18:38:00' },
]

export default function A2ARequests() {
  const [requests, setRequests] = useState(mockRequests)
  const [activeTab, setActiveTab] = useState<'live' | 'history'>('live')

  const pendingRequests = requests.filter((r) => r.status === 'pending')
  const historyRequests = requests.filter((r) => r.status !== 'pending')
  const displayedRequests = activeTab === 'live' ? pendingRequests : historyRequests

  const handleApprove = (id: string) => {
    setRequests((prev) =>
      prev.map((r) => (r.id === id ? { ...r, status: 'approved' as const } : r))
    )
  }

  const handleDeny = (id: string) => {
    setRequests((prev) =>
      prev.map((r) => (r.id === id ? { ...r, status: 'denied' as const } : r))
    )
  }

  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 p-6 overflow-auto">
        <h1 className="text-2xl font-bold mb-6">A2A Requests</h1>
        <TimelineTabBar
          activeTab={activeTab}
          onTabChange={setActiveTab}
          pendingCount={pendingRequests.length}
        />
        <div className="max-w-2xl">
          {displayedRequests.length === 0 ? (
            <div className="text-center py-12 text-gray-500">
              {activeTab === 'live' ? 'No pending requests' : 'No history'}
            </div>
          ) : (
            displayedRequests.map((request) => (
              <TimelineItem
                key={request.id}
                request={request}
                onApprove={() => handleApprove(request.id)}
                onDeny={() => handleDeny(request.id)}
              />
            ))
          )}
        </div>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/pages/A2ARequests.tsx
git commit -m "feat(web): implement A2A Requests page with timeline view"
```

---

### Task 22: Add A2A Index Export

**Files:**
- Create: `src/nexus/web/src/components/a2a/index.ts`

- [ ] **Step 1: Create index export**
```tsx
export { TimelineTabBar } from './TimelineTabBar'
export { TimelineItem } from './TimelineItem'
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/a2a/index.ts
git commit -m "feat(web): add a2a components index"
```

---

## Phase 6: Knowledge Graph Page (Tasks 23-28)

### Task 23: GraphCanvas Component

**Files:**
- Create: `src/nexus/web/src/components/knowledge/GraphCanvas.tsx`

- [ ] **Step 1: Create GraphCanvas component**
```tsx
import { useRef, useEffect, useState } from 'react'
import type { Agent } from '@/types'

interface GraphNode {
  id: string
  name: string
  state: Agent['state']
  x: number
  y: number
}

interface GraphCanvasProps {
  agents: Agent[]
  connections: Array<{ from: string; to: string }>
  selectedId: string | null
  onSelect: (id: string) => void
}

export function GraphCanvas({ agents, connections, selectedId, onSelect }: GraphCanvasProps) {
  const canvasRef = useRef<HTMLDivElement>(null)
  const [nodes, setNodes] = useState<GraphNode[]>([])
  const [dragging, setDragging] = useState<string | null>(null)

  useEffect(() => {
    // Position nodes in a circle initially
    const centerX = 200
    const centerY = 150
    const radius = 100
    const newNodes = agents.map((agent, i) => {
      const angle = (2 * Math.PI * i) / agents.length
      return {
        id: agent.id,
        name: agent.name,
        state: agent.state,
        x: centerX + radius * Math.cos(angle),
        y: centerY + radius * Math.sin(angle),
      }
    })
    setNodes(newNodes)
  }, [agents])

  const stateColors: Record<Agent['state'], string> = {
    running: 'bg-emerald-500',
    idle: 'bg-dark-600 border-2 border-dark-400',
    error: 'bg-red-500',
    paused: 'bg-gray-500',
  }

  const handleMouseDown = (id: string, e: React.MouseEvent) => {
    e.preventDefault()
    setDragging(id)
  }

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!dragging || !canvasRef.current) return
    const rect = canvasRef.current.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top
    setNodes((prev) =>
      prev.map((n) => (n.id === dragging ? { ...n, x, y } : n))
    )
  }

  const handleMouseUp = () => {
    setDragging(null)
  }

  return (
    <div
      ref={canvasRef}
      className="flex-1 relative bg-dark-850 rounded-lg overflow-hidden cursor-move"
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
    >
      {/* Edges */}
      <svg className="absolute inset-0 w-full h-full pointer-events-none">
        {connections.map((conn, i) => {
          const fromNode = nodes.find((n) => n.id === conn.from)
          const toNode = nodes.find((n) => n.id === conn.to)
          if (!fromNode || !toNode) return null
          return (
            <line
              key={i}
              x1={fromNode.x}
              y1={fromNode.y}
              x2={toNode.x}
              y2={toNode.y}
              stroke="#2a3a5e"
              strokeWidth="2"
            />
          )
        })}
      </svg>

      {/* Nodes */}
      {nodes.map((node) => (
        <div
          key={node.id}
          className={`absolute flex flex-col items-center cursor-pointer ${
            selectedId === node.id ? 'z-10' : ''
          }`}
          style={{ left: node.x - 20, top: node.y - 20 }}
          onMouseDown={(e) => handleMouseDown(node.id, e)}
          onClick={() => onSelect(node.id)}
        >
          <div
            className={`w-10 h-10 rounded-full flex items-center justify-center text-white font-bold ${
              stateColors[node.state]
            } ${selectedId === node.id ? 'ring-2 ring-indigo-400 ring-offset-2 ring-offset-dark-850' : ''}`}
          >
            {node.name[0]}
          </div>
          <span className="text-xs text-gray-400 mt-1 whitespace-nowrap">{node.name}</span>
        </div>
      ))}
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/knowledge/GraphCanvas.tsx
git commit -m "feat(web): add GraphCanvas component"
```

---

### Task 24: KnowledgeDetail Component

**Files:**
- Create: `src/nexus/web/src/components/knowledge/KnowledgeDetail.tsx`

- [ ] **Step 1: Create KnowledgeDetail component**
```tsx
import { Button } from '@/components/common/Button'
import type { Agent } from '@/types'

interface Memory {
  id: string
  content: string
  timestamp: string
}

interface KnowledgeDetailProps {
  agent: Agent | null
  memories: Memory[]
  connections: string[]
  onViewFullMemory: () => void
  onClearMemory: () => void
}

export function KnowledgeDetail({
  agent,
  memories,
  connections,
  onViewFullMemory,
  onClearMemory,
}: KnowledgeDetailProps) {
  if (!agent) {
    return (
      <div className="w-64 bg-dark-800 border-l border-dark-600 p-4 flex items-center justify-center">
        <p className="text-gray-500 text-sm">Select an agent to view details</p>
      </div>
    )
  }

  return (
    <div className="w-64 bg-dark-800 border-l border-dark-600 p-4 overflow-auto">
      <div className="mb-4">
        <h3 className="text-sm text-gray-400 uppercase mb-1">Selected</h3>
        <p className="font-semibold text-lg">{agent.name}</p>
      </div>

      <div className="mb-6">
        <h4 className="text-xs text-gray-400 uppercase mb-2">Memories ({memories.length})</h4>
        <div className="space-y-2 max-h-48 overflow-auto">
          {memories.slice(0, 5).map((memory) => (
            <div
              key={memory.id}
              className="text-sm text-indigo-400 truncate cursor-pointer hover:text-indigo-300"
            >
              • {memory.content}
            </div>
          ))}
          {memories.length > 5 && (
            <button
              onClick={onViewFullMemory}
              className="text-xs text-gray-500 hover:text-gray-400"
            >
              +{memories.length - 5} more...
            </button>
          )}
        </div>
      </div>

      <div className="mb-6">
        <h4 className="text-xs text-gray-400 uppercase mb-2">Connections</h4>
        <div className="space-y-1">
          {connections.map((conn, i) => (
            <div key={i} className="text-sm text-emerald-400">
              → {conn}
            </div>
          ))}
          {connections.length === 0 && (
            <p className="text-sm text-gray-500">No connections</p>
          )}
        </div>
      </div>

      <div className="space-y-2">
        <Button variant="secondary" size="sm" className="w-full" onClick={onViewFullMemory}>
          View Full Memory
        </Button>
        <Button variant="danger" size="sm" className="w-full" onClick={onClearMemory}>
          Clear Memory
        </Button>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/knowledge/KnowledgeDetail.tsx
git commit -m "feat(web): add KnowledgeDetail component"
```

---

### Task 25: KnowledgeList Component

**Files:**
- Create: `src/nexus/web/src/components/knowledge/KnowledgeList.tsx`

- [ ] **Step 1: Create KnowledgeList component**
```tsx
import type { Agent } from '@/types'

interface Memory {
  id: string
  agentId: string
  agentName: string
  content: string
  timestamp: string
}

interface KnowledgeListProps {
  memories: Memory[]
  onSelectAgent: (agentId: string) => void
}

export function KnowledgeList({ memories, onSelectAgent }: KnowledgeListProps) {
  return (
    <div className="space-y-2">
      {memories.map((memory) => (
        <div
          key={memory.id}
          onClick={() => onSelectAgent(memory.agentId)}
          className="bg-dark-800 border border-dark-600 rounded-lg p-4 cursor-pointer hover:bg-dark-750 transition-colors"
        >
          <div className="flex items-center justify-between mb-2">
            <span className="font-medium">{memory.agentName}</span>
            <span className="text-xs text-gray-500">{memory.timestamp}</span>
          </div>
          <p className="text-sm text-gray-400 truncate">{memory.content}</p>
        </div>
      ))}
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/knowledge/KnowledgeList.tsx
git commit -m "feat(web): add KnowledgeList component"
```

---

### Task 26: Knowledge Graph Page Implementation

**Files:**
- Modify: `src/nexus/web/src/pages/KnowledgeGraph.tsx`

- [ ] **Step 1: Implement Knowledge Graph page**
```tsx
import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'
import { GraphCanvas } from '@/components/knowledge/GraphCanvas'
import { KnowledgeDetail } from '@/components/knowledge/KnowledgeDetail'
import { KnowledgeList } from '@/components/knowledge/KnowledgeList'
import { Button } from '@/components/common/Button'
import type { Agent } from '@/types'

const mockAgents: Agent[] = [
  { id: '1', name: 'Research', model: 'gpt-4-turbo', state: 'running', iterations: 5, tokens: 2340, cost: 0.47, latency: 245, createdAt: '2h ago' },
  { id: '2', name: 'Code', model: 'claude-3-opus', state: 'running', iterations: 12, tokens: 8456, cost: 1.20, latency: 312, createdAt: '1h ago' },
  { id: '3', name: 'Summarizer', model: 'gpt-3.5-turbo', state: 'idle', iterations: 0, tokens: 0, cost: 0, latency: 0, createdAt: '30m ago' },
  { id: '4', name: 'Data', model: 'gpt-4', state: 'error', iterations: 3, tokens: 890, cost: 0.18, latency: 0, createdAt: '45m ago' },
]

const mockConnections = [
  { from: '1', to: '2' },
  { from: '2', to: '3' },
  { from: '1', to: '3' },
  { from: '4', to: '2' },
]

const mockMemories: Record<string, Array<{ id: string; content: string; timestamp: string }>> = {
  '1': [
    { id: 'm1', content: 'AI trends 2024 article summary', timestamp: '5m ago' },
    { id: 'm2', content: 'Web search results for "machine learning"', timestamp: '10m ago' },
    { id: 'm3', content: 'Summary draft for report', timestamp: '15m ago' },
  ],
  '2': [
    { id: 'm4', content: 'Auth module structure', timestamp: '3m ago' },
    { id: 'm5', content: 'Test file locations', timestamp: '8m ago' },
  ],
  '3': [],
  '4': [
    { id: 'm6', content: 'Error: Rate limit exceeded', timestamp: '2m ago' },
  ],
}

export default function KnowledgeGraph() {
  const [agents] = useState(mockAgents)
  const [connections] = useState(mockConnections)
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null)
  const [viewMode, setViewMode] = useState<'graph' | 'list'>('graph')

  const handleSelectAgent = (id: string) => {
    const agent = agents.find((a) => a.id === id)
    setSelectedAgent(agent || null)
  }

  const connectedAgents = selectedAgent
    ? connections
        .filter((c) => c.from === selectedAgent.id || c.to === selectedAgent.id)
        .map((c) => {
          const connId = c.from === selectedAgent.id ? c.to : c.from
          return agents.find((a) => a.id === connId)?.name || ''
        })
    : []

  const allMemories = agents.flatMap((agent) =>
    (mockMemories[agent.id] || []).map((m) => ({
      ...m,
      agentId: agent.id,
      agentName: agent.name,
    }))
  )

  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 flex overflow-hidden">
        <div className="flex-1 flex flex-col p-4">
          <div className="flex items-center justify-between mb-4">
            <div className="flex gap-1">
              <button
                onClick={() => setViewMode('graph')}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                  viewMode === 'graph'
                    ? 'bg-indigo-600 text-white'
                    : 'text-gray-400 hover:text-gray-200'
                }`}
              >
                Graph
              </button>
              <button
                onClick={() => setViewMode('list')}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                  viewMode === 'list'
                    ? 'bg-indigo-600 text-white'
                    : 'text-gray-400 hover:text-gray-200'
                }`}
              >
                List
              </button>
            </div>
            <div className="flex gap-2">
              <Button variant="secondary" size="sm">Zoom</Button>
              <Button variant="secondary" size="sm">Fit</Button>
              <Button variant="secondary" size="sm">Export</Button>
            </div>
          </div>

          {viewMode === 'graph' ? (
            <GraphCanvas
              agents={agents}
              connections={connections}
              selectedId={selectedAgent?.id || null}
              onSelect={handleSelectAgent}
            />
          ) : (
            <div className="flex-1 overflow-auto">
              <KnowledgeList
                memories={allMemories}
                onSelectAgent={handleSelectAgent}
              />
            </div>
          )}
        </div>

        <KnowledgeDetail
          agent={selectedAgent}
          memories={selectedAgent ? mockMemories[selectedAgent.id] || [] : []}
          connections={connectedAgents}
          onViewFullMemory={() => console.log('View full memory')}
          onClearMemory={() => console.log('Clear memory')}
        />
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/pages/KnowledgeGraph.tsx
git commit -m "feat(web): implement Knowledge Graph page with hybrid view"
```

---

### Task 27: Add Knowledge Index Export

**Files:**
- Create: `src/nexus/web/src/components/knowledge/index.ts`

- [ ] **Step 1: Create index export**
```tsx
export { GraphCanvas } from './GraphCanvas'
export { KnowledgeDetail } from './KnowledgeDetail'
export { KnowledgeList } from './KnowledgeList'
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/knowledge/index.ts
git commit -m "feat(web): add knowledge components index"
```

---

### Task 28: Add Common Index Export

**Files:**
- Create: `src/nexus/web/src/components/common/index.ts`

- [ ] **Step 1: Create index export**
```tsx
export { StatusDot } from './StatusDot'
export { Button } from './Button'
export { Input } from './Input'
export { AgentBadge } from './AgentBadge'
export { RequestBadge } from './RequestBadge'
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/common/index.ts
git commit -m "feat(web): add common components index"
```

---

## Phase 7: Types and Final Verification (Tasks 29-31)

### Task 29: Update Types

**Files:**
- Modify: `src/nexus/web/src/types/index.ts`

- [ ] **Step 1: Add new types**
```ts
export type AgentState = 'idle' | 'running' | 'error' | 'paused';

export interface Agent {
  id: string;
  name: string;
  model: string;
  state: AgentState;
  iterations: number;
  tokens: number;
  cost: number;
  latency: number;
  createdAt: string;
  lastActivity?: string;
}

export interface Activity {
  id: string;
  timestamp: string;
  agentId: string;
  agentName: string;
  type: 'action' | 'a2a' | 'error' | 'system';
  content: string;
  status: 'running' | 'pending' | 'complete' | 'error';
}

export interface A2ARequest {
  id: string;
  fromAgent: string;
  toAgent: string;
  content: string;
  status: 'pending' | 'approved' | 'denied';
  timestamp: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'tool';
  content: string;
  timestamp: string;
  isStreaming?: boolean;
}

export interface WSMessage {
  type: 'agent_status' | 'activity' | 'chat' | 'a2a_request';
  payload: Agent | Activity | ChatMessage | A2ARequest;
}

export interface Settings {
  openaiKey?: string;
  anthropicKey?: string;
  defaultProvider: 'openai' | 'anthropic' | 'local';
  defaultModel: string;
  temperature: number;
  maxTokens: number;
  theme: 'dark' | 'light';
  animations: boolean;
}

export interface Memory {
  id: string;
  agentId: string;
  content: string;
  timestamp: string;
}

export interface GraphConnection {
  from: string;
  to: string;
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/types/index.ts
git commit -m "feat(web): add Settings, Memory, and GraphConnection types"
```

---

### Task 30: Build Verification

- [ ] **Step 1: Run build**
Run: `cd src/nexus/web && npm run build`
Expected: Build succeeds without errors

- [ ] **Step 2: Check build output**
Run: `ls src/nexus/api/static/assets/`
Expected: JS and CSS files present

---

### Task 31: Final Commit

- [ ] **Step 1: Final commit**
```bash
git add -A
git commit -m "feat(web): complete all 5 placeholder page implementations"
```

---

## Summary

This plan implements 5 placeholder pages:

| Page | Layout | Key Components |
|------|--------|----------------|
| Settings | Card-Based Grid | SettingsCard, APIKeysForm, ModelDefaultsForm, AppearanceForm |
| Agents | Table List | AgentRow, AgentDetailModal |
| Chat | Sidebar + Chat | AgentSidebar, ChatHeader, ChatMessages, ChatInput |
| A2A Requests | Timeline View | TimelineTabBar, TimelineItem |
| Knowledge Graph | Hybrid | GraphCanvas, KnowledgeDetail, KnowledgeList |

**Total Tasks:** 31
**Estimated Time:** 2-3 hours
