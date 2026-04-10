# Web Gateway Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a full-featured web gateway for NEXUS with dashboard, chat UI, and API gateway - integrated with existing FastAPI backend using React + Vite.

**Architecture:** Single FastAPI server serves both REST API and static React build. WebSocket endpoint for real-time updates. Frontend built with React 18, Vite, TailwindCSS. Draggable panel workspace with activity timeline, agent status, and detail view.

**Tech Stack:** React 18, Vite 5, TailwindCSS 3.4, TypeScript, FastAPI, WebSocket, react-rnd (draggable panels)

---

## File Structure

```
src/nexus/web/                     # Frontend source
├── src/
│   ├── components/
│   │   ├── layout/
│   │   │   ├── Header.tsx
│   │   │   ├── TabNav.tsx
│   │   │   ├── Panel.tsx
│   │   │   └── ThemeToggle.tsx
│   │   ├── dashboard/
│   │   │   ├── AgentCard.tsx
│   │   │   ├── AgentList.tsx
│   │   │   ├── ActivityTimeline.tsx
│   │   │   ├── DetailPanel.tsx
│   │   │   ├── QuickStats.tsx
│   │   │   └── GlobalControls.tsx
│   │   ├── chat/
│   │   │   ├── ChatWindow.tsx
│   │   │   ├── MessageList.tsx
│   │   │   ├── MessageInput.tsx
│   │   │   └── StreamingMessage.tsx
│   │   ├── knowledge/
│   │   │   └── KnowledgeGraph.tsx
│   │   ├── a2a/
│   │   │   └── A2AQueue.tsx
│   │   └── common/
│   │       ├── Button.tsx
│   │       ├── StatusDot.tsx
│   │       └── Card.tsx
│   ├── hooks/
│   │   ├── useWebSocket.ts
│   │   ├── useAgents.ts
│   │   └── useTheme.ts
│   ├── pages/
│   │   ├── Dashboard.tsx
│   │   ├── Agents.tsx
│   │   ├── Chat.tsx
│   │   ├── KnowledgeGraph.tsx
│   │   ├── A2ARequests.tsx
│   │   └── Settings.tsx
│   ├── services/
│   │   ├── api.ts
│   │   └── websocket.ts
│   ├── styles/
│   │   └── animations.css
│   ├── types/
│   │   └── index.ts
│   ├── App.tsx
│   ├── main.tsx
│   └── index.css
├── index.html
├── vite.config.ts
├── tailwind.config.js
├── postcss.config.js
├── tsconfig.json
└── package.json

src/nexus/api/
├── main.py              # Modify: add WebSocket, static serving
├── websocket.py         # Create: WebSocket handlers
└── routes/
    └── web.py           # Create: web-specific routes

src/nexus/cli/commands/
└── web.py               # Create: web CLI commands
```

---

## Phase 1: Frontend Foundation

### Task 1: Initialize React + Vite Project

**Files:**
- Create: `src/nexus/web/package.json`
- Create: `src/nexus/web/vite.config.ts`
- Create: `src/nexus/web/tsconfig.json`
- Create: `src/nexus/web/index.html`
- Create: `src/nexus/web/src/main.tsx`
- Create: `src/nexus/web/src/index.css`

- [ ] **Step 1: Create package.json**
```json
{
  "name": "nexus-web",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "react-router-dom": "^6.20.0",
    "react-rnd": "^10.4.1"
  },
  "devDependencies": {
    "@types/react": "^18.2.0",
    "@types/react-dom": "^18.2.0",
    "@vitejs/plugin-react": "^4.2.0",
    "autoprefixer": "^10.4.0",
    "postcss": "^8.4.0",
    "tailwindcss": "^3.4.0",
    "typescript": "^5.3.0",
    "vite": "^5.0.0"
  }
}
```

- [ ] **Step 2: Create vite.config.ts**
```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
      '/ws': { target: 'ws://localhost:8000', ws: true },
    },
  },
  build: {
    outDir: '../api/static',
    emptyOutDir: true,
  },
})
```

- [ ] **Step 3: Create tsconfig.json**
```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,
    "baseUrl": ".",
    "paths": {
      "@/*": ["./src/*"]
    }
  },
  "include": ["src"],
  "references": [{ "path": "./tsconfig.node.json" }]
}
```

- [ ] **Step 4: Create index.html**
```html
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <link rel="icon" type="image/svg+xml" href="/vite.svg" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>NEXUS Dashboard</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 5: Create main.tsx**
```tsx
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
```

- [ ] **Step 6: Create index.css with Tailwind**
```css
@tailwind base;
@tailwind components;
@tailwind utilities;

:root {
  --background: #0f172a;
  --foreground: #e2e8f0;
}

body {
  margin: 0;
  font-family: system-ui, -apple-system, sans-serif;
  background-color: var(--background);
  color: var(--foreground);
}
```

- [ ] **Step 7: Create tailwind.config.js**
```javascript
/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        dark: {
          900: '#0f172a',
          800: '#1e293b',
          700: '#334155',
          600: '#475569',
        }
      },
      animation: {
        'pulse-green': 'pulse-green 2s infinite',
        'pulse-red': 'pulse-red 0.8s infinite',
        'blink': 'blink 1.5s infinite',
        'fast-blink': 'fast-blink 0.6s infinite',
      },
      keyframes: {
        'pulse-green': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(16, 185, 129, 0.5)' },
          '50%': { boxShadow: '0 0 0 10px rgba(16, 185, 129, 0)' },
        },
        'pulse-red': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(239, 68, 68, 0.6)' },
          '50%': { boxShadow: '0 0 0 12px rgba(239, 68, 68, 0)' },
        },
        'blink': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.4' },
        },
        'fast-blink': {
          '0%, 100%': { opacity: '1' },
          '25%': { opacity: '0.3' },
          '50%': { opacity: '1' },
          '75%': { opacity: '0.3' },
        },
      },
    },
  },
  plugins: [],
}
```

- [ ] **Step 8: Create postcss.config.js**
```javascript
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
```

- [ ] **Step 9: Install dependencies**
Run: `cd src/nexus/web && npm install`
Expected: Dependencies installed successfully

- [ ] **Step 10: Verify dev server starts**
Run: `cd src/nexus/web && npm run dev`
Expected: Vite starts on http://localhost:5173

- [ ] **Step 11: Commit**
```bash
git add src/nexus/web/
git commit -m "feat(web): initialize React + Vite + TailwindCSS project"
```

---

### Task 2: Create Core Types

**Files:**
- Create: `src/nexus/web/src/types/index.ts`

- [ ] **Step 1: Create types/index.ts**
```typescript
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
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/types/
git commit -m "feat(web): add core TypeScript types"
```

---

### Task 3: Create Basic App with Routing

**Files:**
- Create: `src/nexus/web/src/App.tsx`

- [ ] **Step 1: Create App.tsx**
```tsx
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import Agents from './pages/Agents'
import Chat from './pages/Chat'
import KnowledgeGraph from './pages/KnowledgeGraph'
import A2ARequests from './pages/A2ARequests'
import Settings from './pages/Settings'

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/agents" element={<Agents />} />
        <Route path="/chat" element={<Chat />} />
        <Route path="/knowledge" element={<KnowledgeGraph />} />
        <Route path="/a2a" element={<A2ARequests />} />
        <Route path="/settings" element={<Settings />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/App.tsx
git commit -m "feat(web): add basic routing setup"
```

---

### Task 4: Create Layout Components

**Files:**
- Create: `src/nexus/web/src/components/layout/Header.tsx`
- Create: `src/nexus/web/src/components/layout/TabNav.tsx`
- Create: `src/nexus/web/src/components/layout/ThemeToggle.tsx`

- [ ] **Step 1: Create ThemeToggle.tsx**
```tsx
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
```

- [ ] **Step 2: Create Header.tsx**
```tsx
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
```

- [ ] **Step 3: Create TabNav.tsx**
```tsx
import { NavLink } from 'react-router-dom'

const tabs = [
  { path: '/', label: 'Dashboard' },
  { path: '/agents', label: 'Agents' },
  { path: '/chat', label: 'Chat' },
  { path: '/knowledge', label: 'Knowledge Graph' },
  { path: '/a2a', label: 'A2A', badge: 7 },
  { path: '/settings', label: 'Settings' },
]

export function TabNav() {
  return (
    <nav className="flex bg-dark-800 px-4 border-b border-dark-700">
      {tabs.map((tab) => (
        <NavLink
          key={tab.path}
          to={tab.path}
          className={({ isActive }) =>
            `px-4 py-2 text-sm cursor-pointer ${
              isActive
                ? 'bg-dark-900 border-b-2 border-blue-600 text-blue-500'
                : 'text-gray-400 hover:text-gray-200'
            }`
          }
        >
          {tab.label}
          {tab.badge && (
            <span className="ml-1 px-1.5 py-0.5 rounded-full text-xs bg-purple-600">
              {tab.badge}
            </span>
          )}
        </NavLink>
      ))}
    </nav>
  )
}
```

- [ ] **Step 4: Commit**
```bash
git add src/nexus/web/src/components/layout/
git commit -m "feat(web): add Header and TabNav components"
```

---

### Task 5: Create useTheme Hook

**Files:**
- Create: `src/nexus/web/src/hooks/useTheme.ts`

- [ ] **Step 1: Create useTheme.ts**
```typescript
import { useState, useEffect } from 'react'

export function useTheme() {
  const [isDark, setIsDark] = useState(true)

  useEffect(() => {
    const saved = localStorage.getItem('theme')
    if (saved) {
      setIsDark(saved === 'dark')
    }
  }, [])

  useEffect(() => {
    document.documentElement.classList.toggle('dark', isDark)
    localStorage.setItem('theme', isDark ? 'dark' : 'light')
  }, [isDark])

  const toggle = () => setIsDark((prev) => !prev)

  return { isDark, toggle }
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/hooks/useTheme.ts
git commit -m "feat(web): add useTheme hook for dark mode"
```

---

### Task 6: Create Common Components

**Files:**
- Create: `src/nexus/web/src/components/common/StatusDot.tsx`
- Create: `src/nexus/web/src/components/common/Button.tsx`

- [ ] **Step 1: Create StatusDot.tsx**
```tsx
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
```

- [ ] **Step 2: Create Button.tsx**
```tsx
import type { ButtonHTMLAttributes, ReactNode } from 'react'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'danger' | 'warning' | 'success'
  size?: 'sm' | 'md' | 'lg'
  children: ReactNode
}

export function Button({
  variant = 'primary',
  size = 'md',
  children,
  className = '',
  ...props
}: ButtonProps) {
  const baseClasses = 'rounded-lg font-medium transition-colors'

  const variantClasses = {
    primary: 'bg-blue-600 text-white hover:bg-blue-700',
    secondary: 'bg-dark-700 text-gray-200 hover:bg-dark-600',
    danger: 'bg-red-600 text-white hover:bg-red-700',
    warning: 'bg-yellow-500 text-white hover:bg-yellow-600',
    success: 'bg-green-600 text-white hover:bg-green-700',
  }

  const sizeClasses = {
    sm: 'px-2 py-1 text-xs',
    md: 'px-3 py-1.5 text-sm',
    lg: 'px-4 py-2 text-base',
  }

  return (
    <button
      className={`${baseClasses} ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  )
}
```

- [ ] **Step 3: Commit**
```bash
git add src/nexus/web/src/components/common/
git commit -m "feat(web): add StatusDot and Button components"
```

---

## Phase 2: Dashboard Components

### Task 7: Create AgentCard Component

**Files:**
- Create: `src/nexus/web/src/components/dashboard/AgentCard.tsx`

- [ ] **Step 1: Create AgentCard.tsx**
```tsx
import { StatusDot } from '@/components/common/StatusDot'
import type { Agent } from '@/types'

interface AgentCardProps {
  agent: Agent
  onClick?: () => void
  isSelected?: boolean
}

export function AgentCard({ agent, onClick, isSelected }: AgentCardProps) {
  const borderClasses = {
    running: 'border-green-500 animate-pulse-green',
    idle: 'border-yellow-500',
    error: 'border-red-500 animate-pulse-red',
    paused: 'border-gray-500',
  }

  return (
    <div
      onClick={onClick}
      className={`
        bg-dark-800 rounded-lg p-3 cursor-pointer
        border-2 ${borderClasses[agent.state]}
        ${isSelected ? 'ring-2 ring-blue-500' : ''}
        hover:bg-dark-700 transition-colors
      `}
    >
      <div className="flex items-center gap-2 mb-1">
        <StatusDot state={agent.state} />
        <span className="font-medium text-sm">{agent.name}</span>
      </div>
      <div className="text-xs text-gray-500">{agent.model}</div>
      <div className="text-xs mt-1">
        <span className={`text-${agent.state === 'error' ? 'red' : agent.state === 'running' ? 'green' : 'gray'}-500`}>
          {agent.state === 'running' && `Running • ${agent.tokens.toLocaleString()} tok`}
          {agent.state === 'idle' && 'Idle'}
          {agent.state === 'error' && 'Error'}
          {agent.state === 'paused' && 'Paused'}
        </span>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/dashboard/AgentCard.tsx
git commit -m "feat(web): add AgentCard component with status animations"
```

---

### Task 8: Create AgentList Component

**Files:**
- Create: `src/nexus/web/src/components/dashboard/AgentList.tsx`

- [ ] **Step 1: Create AgentList.tsx**
```tsx
import { AgentCard } from './AgentCard'
import type { Agent } from '@/types'

interface AgentListProps {
  agents: Agent[]
  selectedId?: string
  onSelect?: (agent: Agent) => void
}

export function AgentList({ agents, selectedId, onSelect }: AgentListProps) {
  return (
    <div className="bg-dark-800 border border-dark-700 rounded-lg flex flex-col h-full">
      <div className="px-3 py-2 border-b border-dark-700 flex justify-between items-center">
        <span className="font-semibold text-sm">Agents</span>
        <span className="text-xs text-gray-500">{agents.length} total</span>
      </div>
      <div className="p-2 overflow-y-auto flex-1 flex flex-col gap-1">
        {agents.map((agent) => (
          <AgentCard
            key={agent.id}
            agent={agent}
            isSelected={agent.id === selectedId}
            onClick={() => onSelect?.(agent)}
          />
        ))}
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/dashboard/AgentList.tsx
git commit -m "feat(web): add AgentList component"
```

---

### Task 9: Create ActivityTimeline Component

**Files:**
- Create: `src/nexus/web/src/components/dashboard/ActivityTimeline.tsx`

- [ ] **Step 1: Create ActivityTimeline.tsx**
```tsx
import { useState } from 'react'
import type { Activity } from '@/types'

interface ActivityTimelineProps {
  activities: Activity[]
}

type FilterType = 'all' | 'running' | 'errors'

export function ActivityTimeline({ activities }: ActivityTimelineProps) {
  const [filter, setFilter] = useState<FilterType>('all')

  const filteredActivities = activities.filter((a) => {
    if (filter === 'all') return true
    if (filter === 'running') return a.status === 'running'
    if (filter === 'errors') return a.status === 'error'
    return true
  })

  const borderColor = {
    action: 'border-green-500',
    a2a: 'border-purple-500',
    error: 'border-red-500',
    system: 'border-blue-500',
  }

  const agentColor = {
    action: 'text-blue-400',
    a2a: 'text-purple-400',
    error: 'text-red-400',
    system: 'text-blue-400',
  }

  const statusColor = {
    running: 'text-green-500',
    pending: 'text-yellow-500',
    complete: 'text-gray-500',
    error: 'text-red-500',
  }

  return (
    <div className="bg-dark-800 border border-dark-700 rounded-lg flex flex-col h-full">
      <div className="px-3 py-2 border-b border-dark-700 flex justify-between items-center">
        <span className="font-semibold text-sm">Activity Timeline</span>
        <div className="flex gap-1">
          {(['all', 'running', 'errors'] as FilterType[]).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-2 py-0.5 rounded text-xs ${
                filter === f
                  ? 'bg-blue-600 text-white'
                  : 'bg-dark-700 text-gray-400 hover:bg-dark-600'
              }`}
            >
              {f.charAt(0).toUpperCase() + f.slice(1)}
            </button>
          ))}
        </div>
      </div>
      <div className="p-2 overflow-y-auto flex-1 flex flex-col gap-1">
        {filteredActivities.map((activity) => (
          <div
            key={activity.id}
            className={`flex gap-2 p-2 bg-dark-900 rounded-md text-xs border-l-2 ${borderColor[activity.type]}`}
          >
            <span className="text-gray-500 w-14">{activity.timestamp}</span>
            <span className={`${agentColor[activity.type]} w-20`}>
              {activity.agentName}
            </span>
            <span className="flex-1 text-gray-200">{activity.content}</span>
            <span className={statusColor[activity.status]}>
              {activity.status === 'running' && '●'}
              {activity.status === 'pending' && '⏳'}
              {activity.status === 'complete' && '✓'}
              {activity.status === 'error' && '⚠'}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/dashboard/ActivityTimeline.tsx
git commit -m "feat(web): add ActivityTimeline component with filters"
```

---

### Task 10: Create DetailPanel Component

**Files:**
- Create: `src/nexus/web/src/components/dashboard/DetailPanel.tsx`

- [ ] **Step 1: Create DetailPanel.tsx**
```tsx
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
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/dashboard/DetailPanel.tsx
git commit -m "feat(web): add DetailPanel component"
```

---

### Task 11: Create QuickStats Component

**Files:**
- Create: `src/nexus/web/src/components/dashboard/QuickStats.tsx`

- [ ] **Step 1: Create QuickStats.tsx**
```tsx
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
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/dashboard/QuickStats.tsx
git commit -m "feat(web): add QuickStats component"
```

---

### Task 12: Create GlobalControls Component

**Files:**
- Create: `src/nexus/web/src/components/dashboard/GlobalControls.tsx`

- [ ] **Step 1: Create GlobalControls.tsx**
```tsx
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
      <Button variant="secondary" size="sm" style={{ backgroundColor: '#8b5cf6' }} onClick={onRestore}>↩ Restore</Button>
      <Button variant="secondary" size="sm" onClick={onLogs}>📋 Logs</Button>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/components/dashboard/GlobalControls.tsx
git commit -m "feat(web): add GlobalControls component"
```

---

### Task 13: Create Dashboard Page

**Files:**
- Create: `src/nexus/web/src/pages/Dashboard.tsx`

- [ ] **Step 1: Create Dashboard.tsx**
```tsx
import { useState } from 'react'
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'
import { AgentList } from '@/components/dashboard/AgentList'
import { ActivityTimeline } from '@/components/dashboard/ActivityTimeline'
import { DetailPanel } from '@/components/dashboard/DetailPanel'
import { QuickStats } from '@/components/dashboard/QuickStats'
import { GlobalControls } from '@/components/dashboard/GlobalControls'
import type { Agent, Activity } from '@/types'

// Mock data for development
const mockAgents: Agent[] = [
  { id: '1', name: 'Research Agent', model: 'gpt-4-turbo', state: 'running', iterations: 5, tokens: 2340, cost: 0.47, latency: 245, createdAt: '2h ago', lastActivity: 'Searching web for "AI trends 2024"' },
  { id: '2', name: 'Code Assistant', model: 'claude-3-opus', state: 'running', iterations: 12, tokens: 8456, cost: 1.20, latency: 312, createdAt: '1h ago', lastActivity: 'Writing tests for auth module' },
  { id: '3', name: 'Summarizer', model: 'gpt-3.5-turbo', state: 'idle', iterations: 0, tokens: 0, cost: 0, latency: 0, createdAt: '30m ago' },
  { id: '4', name: 'Data Processor', model: 'gpt-4', state: 'error', iterations: 3, tokens: 890, cost: 0.18, latency: 0, createdAt: '45m ago', lastActivity: 'Rate limit exceeded' },
  { id: '5', name: 'Writer Bot', model: 'claude-3-sonnet', state: 'running', iterations: 8, tokens: 4210, cost: 0.63, latency: 198, createdAt: '15m ago', lastActivity: 'Drafting blog post section 3' },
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
          <AgentList
            agents={agents}
            selectedId={selectedAgent?.id}
            onSelect={setSelectedAgent}
          />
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
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/pages/Dashboard.tsx
git commit -m "feat(web): add Dashboard page with layout"
```

---

### Task 14: Create Placeholder Pages

**Files:**
- Create: `src/nexus/web/src/pages/Agents.tsx`
- Create: `src/nexus/web/src/pages/Chat.tsx`
- Create: `src/nexus/web/src/pages/KnowledgeGraph.tsx`
- Create: `src/nexus/web/src/pages/A2ARequests.tsx`
- Create: `src/nexus/web/src/pages/Settings.tsx`

- [ ] **Step 1: Create placeholder pages**
```tsx
// Agents.tsx
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'

export default function Agents() {
  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 p-4">
        <h1 className="text-xl font-bold">Agents Management</h1>
        <p className="text-gray-500 mt-2">Coming soon...</p>
      </div>
    </div>
  )
}

// Chat.tsx
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'

export default function Chat() {
  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 p-4">
        <h1 className="text-xl font-bold">Chat Interface</h1>
        <p className="text-gray-500 mt-2">Coming soon...</p>
      </div>
    </div>
  )
}

// KnowledgeGraph.tsx
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'

export default function KnowledgeGraph() {
  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 p-4">
        <h1 className="text-xl font-bold">Knowledge Graph</h1>
        <p className="text-gray-500 mt-2">Coming soon...</p>
      </div>
    </div>
  )
}

// A2ARequests.tsx
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'

export default function A2ARequests() {
  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 p-4">
        <h1 className="text-xl font-bold">A2A Requests</h1>
        <p className="text-gray-500 mt-2">Coming soon...</p>
      </div>
    </div>
  )
}

// Settings.tsx
import { Header } from '@/components/layout/Header'
import { TabNav } from '@/components/layout/TabNav'

export default function Settings() {
  return (
    <div className="h-screen flex flex-col bg-dark-900 text-gray-200">
      <Header />
      <TabNav />
      <div className="flex-1 p-4">
        <h1 className="text-xl font-bold">Settings</h1>
        <p className="text-gray-500 mt-2">Coming soon...</p>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/pages/
git commit -m "feat(web): add placeholder pages for all routes"
```

---

### Task 15: Verify Frontend Build

- [ ] **Step 1: Run dev server**
Run: `cd src/nexus/web && npm run dev`
Expected: Server starts on http://localhost:5173

- [ ] **Step 2: Build for production**
Run: `cd src/nexus/web && npm run build`
Expected: Build completes without errors, outputs to `src/nexus/api/static`

---

## Phase 3: Backend Extensions

### Task 16: Add WebSocket Support

**Files:**
- Create: `src/nexus/api/websocket.py`
- Modify: `src/nexus/api/main.py`

- [ ] **Step 1: Create websocket.py**
```python
"""WebSocket handlers for real-time updates."""
import asyncio
import json
from typing import Dict, Set
from fastapi import WebSocket, WebSocketDisconnect
from nexus.core.agent import Agent


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {
            "dashboard": set(),
            "chat": set(),
        }

    async def connect(self, websocket: WebSocket, channel: str = "dashboard"):
        await websocket.accept()
        self.active_connections[channel].add(websocket)

    def disconnect(self, websocket: WebSocket, channel: str = "dashboard"):
        self.active_connections[channel].discard(websocket)

    async def broadcast(self, message: dict, channel: str = "dashboard"):
        disconnected = set()
        for connection in self.active_connections.get(channel, set()):
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.add(connection)
        for conn in disconnected:
            self.active_connections[channel].discard(conn)


manager = ConnectionManager()


async def send_agent_status(agent: Agent, status: str):
    await manager.broadcast({
        "type": "agent_status",
        "payload": {
            "agent_id": agent.id,
            "name": agent.name,
            "state": status,
            "iterations": agent.loop._context.iteration if hasattr(agent, 'loop') else 0,
            "tokens": agent.loop._context.total_tokens if hasattr(agent, 'loop') else 0,
        }
    })


async def send_activity(agent_name: str, content: str, activity_type: str = "action", status: str = "running"):
    await manager.broadcast({
        "type": "activity",
        "payload": {
            "agent_name": agent_name,
            "content": content,
            "type": activity_type,
            "status": status,
        }
    })
```

- [ ] **Step 2: Modify main.py to add WebSocket routes**
Add after line 74 (after app = FastAPI...):
```python
from nexus.api.websocket import manager

@app.websocket("/ws/dashboard")
async def websocket_dashboard(websocket: WebSocket):
    await manager.connect(websocket, "dashboard")
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, "dashboard")

@app.websocket("/ws/agents/{agent_id}/stream")
async def websocket_agent_stream(websocket: WebSocket, agent_id: str):
    await manager.connect(websocket, f"agent_{agent_id}")
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, f"agent_{agent_id}")
```

- [ ] **Step 3: Add static file serving**
Add after line 210 (before run_server):
```python
from pathlib import Path
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).parent / "static"
if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

@app.get("/{path:path}")
async def serve_spa(path: str):
    """Serve React SPA for all unmatched routes."""
    if STATIC_DIR.exists():
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
    return {"error": "Frontend not built. Run 'nexus web build'"}
```

- [ ] **Step 4: Add missing imports**
Add at top of main.py:
```python
from fastapi.responses import FileResponse
```

- [ ] **Step 5: Commit**
```bash
git add src/nexus/api/
git commit -m "feat(api): add WebSocket support and static file serving"
```

---

### Task 17: Add Web CLI Commands

**Files:**
- Create: `src/nexus/cli/commands/web.py`
- Modify: `src/nexus/cli/main.py`

- [ ] **Step 1: Create web.py**
```python
"""Web gateway CLI commands."""
import subprocess
import sys
from pathlib import Path
import typer
from rich.console import Console

app = typer.Typer()
console = Console()

WEB_DIR = Path(__file__).parent.parent.parent / "web"


@app.command("dev")
def web_dev():
    """Start development servers (Vite + FastAPI)."""
    console.print("[green]Starting development servers...[/green]")
    console.print("  Frontend: http://localhost:5173")
    console.print("  Backend:  http://localhost:8000")

    import uvicorn
    from threading import Thread

    def run_vite():
        subprocess.run(
            [sys.executable, "-m", "npm", "run", "dev"],
            cwd=WEB_DIR,
            shell=True
        )

    vite_thread = Thread(target=run_vite, daemon=True)
    vite_thread.start()

    uvicorn.run(
        "nexus.api.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )


@app.command("build")
def web_build():
    """Build frontend for production."""
    console.print("[yellow]Building frontend...[/yellow]")
    result = subprocess.run(
        [sys.executable, "-m", "npm", "run", "build"],
        cwd=WEB_DIR,
        shell=True
    )
    if result.returncode == 0:
        console.print("[green]Build complete![/green]")
        console.print(f"  Output: {WEB_DIR}/../api/static/")
    else:
        console.print("[red]Build failed![/red]")
        raise typer.Exit(1)


@app.command("start")
def web_start(
    host: str = "127.0.0.1",
    port: int = 8000,
):
    """Start production server."""
    import uvicorn
    console.print(f"[green]Starting server on {host}:{port}[/green]")
    uvicorn.run(
        "nexus.api.main:app",
        host=host,
        port=port,
    )
```

- [ ] **Step 2: Modify main.py to add web commands**
Add after existing imports:
```python
from nexus.cli.commands import web
app.add_typer(web.app, name="web")
```

- [ ] **Step 3: Commit**
```bash
git add src/nexus/cli/
git commit -m "feat(cli): add web gateway commands (dev, build, start)"
```

---

## Phase 4: Integration & Testing

### Task 18: Add websockets Dependency

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Add websockets to dependencies**
In pyproject.toml, add to dependencies array:
```toml
"websockets>=12.0.0",
```

- [ ] **Step 2: Install dependency**
Run: `pip install websockets>=12.0.0`

- [ ] **Step 3: Commit**
```bash
git add pyproject.toml
git commit -m "feat: add websockets dependency"
```

---

### Task 19: Create Frontend API Service

**Files:**
- Create: `src/nexus/web/src/services/api.ts`

- [ ] **Step 1: Create api.ts**
```typescript
const API_BASE = '/api'

export interface Agent {
  id: string
  name: string
  model: string
  state: 'idle' | 'running' | 'error' | 'paused'
  iterations: number
  tokens: number
  cost: number
  latency: number
  created_at: string
  last_activity?: string
}

export async function fetchAgents(): Promise<Agent[]> {
  const response = await fetch(`${API_BASE}/agents`)
  if (!response.ok) throw new Error('Failed to fetch agents')
  return response.json()
}

export async function createAgent(data: {
  name: string
  model: string
  system_prompt?: string
}): Promise<Agent> {
  const response = await fetch(`${API_BASE}/agents`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!response.ok) throw new Error('Failed to create agent')
  return response.json()
}

export async function sendChat(agentId: string, message: string): Promise<Response> {
  const response = await fetch(`${API_BASE}/agents/${agentId}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  })
  if (!response.ok) throw new Error('Failed to send chat')
  return response.json()
}

export async function deleteAgent(agentId: string): Promise<void> {
  await fetch(`${API_BASE}/agents/${agentId}`, { method: 'DELETE' })
}

export async function resetAgent(agentId: string): Promise<void> {
  await fetch(`${API_BASE}/agents/${agentId}/reset`, { method: 'POST' })
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/services/api.ts
git commit -m "feat(web): add API service for backend communication"
```

---

### Task 20: Create WebSocket Service

**Files:**
- Create: `src/nexus/web/src/services/websocket.ts`

- [ ] **Step 1: Create websocket.ts**
```typescript
export type MessageType = 'agent_status' | 'activity' | 'chat' | 'a2a_request'

export interface WSMessage {
  type: MessageType
  payload: unknown
}

type MessageHandler = (message: WSMessage) => void

export class WebSocketService {
  private ws: WebSocket | null = null
  private handlers: Map<MessageType, Set<MessageHandler>> = new Map()
  private reconnectAttempts = 0
  private maxReconnectAttempts = 5

  constructor(private url: string = 'ws://localhost:8000/ws/dashboard') {}

  connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.url)

      this.ws.onopen = () => {
        this.reconnectAttempts = 0
        console.log('WebSocket connected')
        resolve()
      }

      this.ws.onerror = (error) => {
        console.error('WebSocket error:', error)
        reject(error)
      }

      this.ws.onclose = () => {
        console.log('WebSocket disconnected')
        this.attemptReconnect()
      }

      this.ws.onmessage = (event) => {
        try {
          const message: WSMessage = JSON.parse(event.data)
          this.handleMessage(message)
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error)
        }
      }
    })
  }

  private handleMessage(message: WSMessage) {
    const handlers = this.handlers.get(message.type)
    if (handlers) {
      handlers.forEach((handler) => handler(message))
    }
  }

  subscribe(type: MessageType, handler: MessageHandler): () => void {
    if (!this.handlers.has(type)) {
      this.handlers.set(type, new Set())
    }
    this.handlers.get(type)!.add(handler)

    return () => {
      this.handlers.get(type)?.delete(handler)
    }
  }

  send(message: unknown): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message))
    }
  }

  disconnect(): void {
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
  }

  private attemptReconnect(): void {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++
      console.log(`Reconnecting... (${this.reconnectAttempts}/${this.maxReconnectAttempts})`)
      setTimeout(() => this.connect(), 2000 * this.reconnectAttempts)
    }
  }
}

export const wsService = new WebSocketService()
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/services/websocket.ts
git commit -m "feat(web): add WebSocket service with reconnection"
```

---

### Task 21: Create useWebSocket Hook

**Files:**
- Create: `src/nexus/web/src/hooks/useWebSocket.ts`

- [ ] **Step 1: Create useWebSocket.ts**
```typescript
import { useEffect, useState } from 'react'
import { wsService, type WSMessage } from '@/services/websocket'

export function useWebSocket() {
  const [isConnected, setIsConnected] = useState(false)
  const [lastMessage, setLastMessage] = useState<WSMessage | null>(null)

  useEffect(() => {
    wsService.connect()
      .then(() => setIsConnected(true))
      .catch(() => setIsConnected(false))

    const unsubscribe = wsService.subscribe('agent_status', (msg) => {
      setLastMessage(msg)
    })

    return () => {
      unsubscribe()
      wsService.disconnect()
    }
  }, [])

  return { isConnected, lastMessage }
}
```

- [ ] **Step 2: Commit**
```bash
git add src/nexus/web/src/hooks/useWebSocket.ts
git commit -m "feat(web): add useWebSocket hook"
```

---

### Task 22: Final Verification

- [ ] **Step 1: Run frontend dev server**
Run: `cd src/nexus/web && npm run dev`
Expected: Vite starts on port 5173

- [ ] **Step 2: Run backend server**
Run: `cd src/nexus && python -m nexus.api.main`
Expected: FastAPI starts on port 8000

- [ ] **Step 3: Open browser**
Navigate to: http://localhost:5173
Expected: Dashboard loads with mock data, animations work

- [ ] **Step 4: Verify WebSocket**
Check browser console for WebSocket connection message
Expected: "WebSocket connected"

- [ ] **Step 5: Test build**
Run: `cd src/nexus/web && npm run build`
Expected: Build succeeds, files in `src/nexus/api/static/`

- [ ] **Step 6: Final commit**
```bash
git add -A
git commit -m "feat(web): complete web gateway implementation"
```

---

## Summary

This plan implements the NEXUS Web Gateway with:

1. **Frontend** (React + Vite + TailwindCSS)
   - Tab-based navigation
   - Dashboard with agent cards, activity timeline, detail panel
   - Pulsing borders for running agents, fast-flash for errors
   - Dark/light theme toggle
   - WebSocket integration for real-time updates

2. **Backend** (FastAPI)
   - WebSocket endpoints for real-time updates
   - Static file serving for React SPA
   - Existing REST API preserved

3. **CLI**
   - `nexus web dev` - development mode
   - `nexus web build` - production build
   - `nexus web start` - production server

**Total Tasks:** 22
**Estimated Time:** 4-6 hours
