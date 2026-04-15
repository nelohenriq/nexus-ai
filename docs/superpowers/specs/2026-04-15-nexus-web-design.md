# NEXUS Web Platform - Complete Design Specification

> **Date:** 2026-04-15
> **Status:** Approved for Implementation
> **Version:** 1.0

## Problem Statement

How might we build a unified web interface for the NEXUS Framework that serves Developer, Operator, and Monitor personas — with role-based views, flexible draggable workspaces, real-time agent monitoring, and a first-launch persona selection?

---

## Recommended Direction

A production-quality **Agentic AI Operations Platform** built as a single-page React application with:

- **Role-based personalization** via persona selection (Developer / Operator / Monitor / All-Purpose)
- **Flexible draggable workspace** (VS Code-style panels) with named layout presets and auto-save
- **Dark Command Center aesthetic** with configurable themes (dark/light)
- **Real-time updates** via WebSocket (agent status, activity stream, A2A requests, chat)
- **REST API** for state mutations, agent CRUD, workspace layouts, and settings
- **First-launch onboarding wizard** that walks users through persona selection, API keys, and default model setup

**Target users:** AI engineers running multi-agent systems, framework developers building/debugging agents, and technical operators monitoring production agent swarms.

---

## Key Assumptions to Validate

- [ ] WebSocket connection handles 100+ agents updating simultaneously without UI lag
- [ ] Layout state of 20+ panels serializes/deserializes from localStorage without performance issues
- [ ] Users understand "persona" concept — testing will validate clarity
- [ ] Role-based default layouts match actual workflow needs — will refine based on user feedback
- [ ] Theme system (dark/light) is sufficient — may need high-contrast options for accessibility
- [ ] First-launch wizard completes in under 2 minutes — skippable for power users

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND                                 │
│  React 18 + Vite + TypeScript + TailwindCSS + Zustand           │
│                                                                  │
│  ┌─────────┐  ┌──────────────┐  ┌───────────────────────────┐  │
│  │ Workspace│  │ Panel Manager│  │ Theme System (CSS Vars)   │  │
│  │ Page     │  │ (react-rnd)  │  │ Dark/Light/High-Contrast  │  │
│  └────┬────┘  └──────┬───────┘  └───────────────────────────┘  │
│       │              │                                           │
│  ┌────▼──────────────▼───────┐  ┌───────────────────────────┐  │
│  │      State Stores         │  │     API Services          │  │
│  │  workspaceStore           │  │  api.ts (REST client)     │  │
│  │  agentStore               │  │  websocket.ts (WS client) │  │
│  │  themeStore               │  └───────────────────────────┘  │
│  │  uiStore                  │                                  │
│  └───────────────────────────┘                                  │
└─────────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┴───────────────┐
              │          BACKEND               │
              │  FastAPI + WebSocket Server    │
              │                                │
              │  ┌─────────────┐ ┌──────────┐ │
              │  │ REST API    │ │ WebSocket│ │
              │  │ /api/agents │ │ /ws/*    │ │
              │  │ /api/a2a    │ │          │ │
              │  │ /api/workspace│ └──────────┘ │
              │  └─────────────┘               │
              └────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology | Notes |
|-------|------------|-------|
| Frontend Framework | React 18 + Vite | Fast dev server, HMR |
| Language | TypeScript | Strict mode |
| Styling | TailwindCSS | Dark theme by default |
| State Management | Zustand | Lightweight, hooks-based |
| Drag/Resize Panels | react-rnd | VS Code-style panels |
| Routing | react-router-dom | Tab navigation |
| WebSocket | Native WebSocket + reconnect | Custom service |
| HTTP Client | fetch API | Lightweight |
| Backend | FastAPI | Existing + WebSocket extension |
| Real-time | WebSocket | Existing + new endpoints |

---

## File Structure

```typescript
src/nexus/web/
├── src/
│   ├── components/
│   │   ├── layout/
│   │   │   ├── Workspace.tsx          // Main workspace container
│   │   │   ├── Panel.tsx              // Draggable/resizable panel wrapper
│   │   │   ├── PanelHeader.tsx        // Panel title, collapse, close buttons
│   │   │   ├── TabBar.tsx             // Top tab navigation
│   │   │   ├── StatusBar.tsx          // Bottom status bar (WS connection, etc.)
│   │   │   └── ThemeToggle.tsx        // Theme switcher
│   │   ├── workspace/
│   │   │   ├── PanelManager.tsx       // Manages all open panels
│   │   │   ├── LayoutPreset.tsx       // Save/load layout presets
│   │   │   ├── PanelRegistry.ts       // Registers available panel types
│   │   │   └── PersonaSelector.tsx    // Role/persona dropdown
│   │   ├── dashboard/
│   │   │   ├── AgentList.tsx          // Left sidebar agent list
│   │   │   ├── ActivityTimeline.tsx   // Live activity stream
│   │   │   └── QuickStats.tsx         // Top metrics bar
│   │   ├── agents/
│   │   │   ├── AgentTable.tsx         // Table view of all agents
│   │   │   ├── AgentDetail.tsx        // Full agent inspector
│   │   │   ├── AgentControls.tsx      // Pause, stop, checkpoint buttons
│   │   │   └── AgentCreateModal.tsx   // Create new agent
│   │   ├── chat/
│   │   │   ├── ChatWindow.tsx         // Chat interface container
│   │   │   ├── MessageList.tsx        // Scrollable message history
│   │   │   ├── MessageBubble.tsx      // Individual message
│   │   │   ├── StreamingMessage.tsx   // Streaming response display
│   │   │   └── ChatInput.tsx          // Text input + send
│   │   ├── a2a/
│   │   │   ├── A2AQueue.tsx           // Pending A2A requests
│   │   │   └── A2ARequestItem.tsx     // Single request with approve/deny
│   │   └── common/
│   │       ├── StatusDot.tsx          // Pulsing status indicator
│   │       ├── Button.tsx             // Multi-variant button
│   │       ├── Card.tsx               // Card container
│   │       ├── Toast.tsx              // Notification toasts
│   │       ├── Modal.tsx              // Modal dialog
│   │       └── LoadingSkeleton.tsx    // Loading placeholder
│   ├── hooks/
│   │   ├── useTheme.ts                // Theme state + toggle
│   │   ├── useWorkspaceLayout.ts      // Layout persistence
│   │   ├── useWebSocket.ts            // WS connection + reconnect
│   │   ├── useAgents.ts               // Agent CRUD + real-time
│   │   └── useToast.ts                // Toast notifications
│   ├── services/
│   │   ├── api.ts                     // REST API client
│   │   └── websocket.ts               // WebSocket service
│   ├── stores/
│   │   ├── workspaceStore.ts          // Layout, panels, persona
│   │   ├── agentStore.ts              // Agent list, selection
│   │   ├── themeStore.ts              // Theme state
│   │   └── uiStore.ts                 // Modals, drawers, notifications
│   ├── pages/
│   │   ├── WorkspacePage.tsx          // Main SPA page
│   │   ├── OnboardingWizard.tsx       // First-launch setup
│   │   └── SettingsPage.tsx           // Settings page
│   ├── types/
│   │   └── index.ts                   // All TypeScript types
│   ├── styles/
│   │   └── theme.css                  // CSS custom properties
│   ├── App.tsx                        // Root component + routing
│   ├── main.tsx                       // Entry point
│   └── index.css                      // Tailwind imports + base styles
├── index.html
├── vite.config.ts
├── tailwind.config.js
├── postcss.config.js
├── tsconfig.json
└── package.json
```

---

## Panel System

### Panel Types (v1 Modules)

| Panel ID | Title | Description | Default Visibility |
|----------|-------|-------------|-------------------|
| `agent-list` | Agents | Left sidebar with all agents and status | Always |
| `activity-timeline` | Activity | Live event stream | Always |
| `quick-stats` | Stats | Metrics bar (running/idle/error, tokens, cost) | Always |
| `agent-detail` | Details | Selected agent inspector with controls | On selection |
| `chat-window` | Chat | Conversational interface | On selection |
| `a2a-queue` | A2A | Pending inter-agent requests | Operator persona |
| `agent-table` | Agent Table | Table view for all agents | Operator persona |

### Panel Behavior

- **Header:** Title + collapse (↓) + close (×) buttons
- **Drag handle:** Panel header (mousedown + drag)
- **Resize handle:** Bottom-right corner drag
- **Collapse:** Panel collapses to minimal header bar
- **Close:** Panel removed from workspace (can reopen via menu)
- **Auto-save:** Layout saves to localStorage 500ms after last change

### Panel Configuration

```typescript
interface PanelConfig {
  id: string;           // Unique panel instance ID
  type: PanelType;      // Which panel type from registry
  position: {
    x: number;          // X coordinate (grid units or pixels)
    y: number;          // Y coordinate
    w: number;          // Width
    h: number;          // Height
  };
  isCollapsed: boolean; // Collapsed to header only
  isVisible: boolean;   // Panel open or closed
}
```

---

## Role-Based Personas

### Developer Persona
**Default panels:** Agent Editor, Tool Registry, Sandbox Console, Behavior Diff Viewer, Console/Logs

**Focus:** Building and debugging agents, testing tools, inspecting behavior diffs

### Operator Persona
**Default panels:** Agent Table, Activity Timeline, A2A Queue, Task Queue Monitor

**Focus:** Orchestrating multi-agent workflows, approving A2A requests, monitoring task queues

### Monitor Persona
**Default panels:** Quick Stats (always visible), Agent Health grid, Anomaly Alerts, Resource Usage, Cost Tracker

**Focus:** Observing system health, cost management, anomaly detection

### All-Purpose Persona
**Default panels:** Agent List, Activity Timeline, Chat Window, Quick Stats

**Focus:** General-purpose use with balanced feature access

---

## API Design

### REST Endpoints

```typescript
// Agents
GET    /api/agents                    // List all agents
POST   /api/agents                    // Create agent
GET    /api/agents/:id                // Get agent details
DELETE /api/agents/:id                // Delete agent
POST   /api/agents/:id/chat           // Send chat message
GET    /api/agents/:id/chat           // Get chat history
POST   /api/agents/:id/checkpoint     // Create checkpoint
POST   /api/agents/:id/restore        // Restore from checkpoint
POST   /api/agents/:id/pause          // Pause agent
POST   /api/agents/:id/resume         // Resume agent
POST   /api/agents/:id/stop           // Stop agent

// Activities
GET    /api/activities                // Query activity log (filter: agentId, type, status, limit, offset)

// A2A Requests
GET    /api/a2a                       // List A2A requests (filter: status)
POST   /api/a2a/:id/approve           // Approve request
POST   /api/a2a/:id/deny              // Deny request

// Workspace Layouts
GET    /api/workspace/layouts         // List saved layouts
GET    /api/workspace/layouts/:name   // Get specific layout
POST   /api/workspace/layouts         // Save current layout
DELETE /api/workspace/layouts/:name   // Delete layout

// Settings
GET    /api/settings                  // Get all settings
PUT    /api/settings                  // Update settings
GET    /api/settings/persona          // Get current persona
PUT    /api/settings/persona          // Set persona

// Onboarding
POST   /api/onboarding/complete       // Mark onboarding complete
```

### WebSocket Channels

```typescript
// Global dashboard channel (all real-time updates)
ws://host/ws/dashboard
  → receives: agent_status, activity, a2a_request, system_alert

// Per-agent streaming channel
ws://host/ws/agents/:id
  → receives: tool_call, tool_result, streaming_response, status_change

// Chat channel
ws://host/ws/chat/:agentId
  → receives: message, typing_indicator
```

### WebSocket Message Types

```typescript
// Agent status change
{ "type": "agent_status", "payload": { "agentId": string, "state": AgentState, "iterations": number, "tokens": number, "cost": number } }

// Activity event
{ "type": "activity", "payload": { "agentId": string, "agentName": string, "content": string, "type": "action" | "a2a" | "error" | "system", "status": "running" | "pending" | "complete" | "error", "timestamp": string } }

// A2A request arrived
{ "type": "a2a_request", "payload": { "id": string, "fromAgent": string, "toAgent": string, "content": string, "status": "pending", "timestamp": string } }

// Chat message
{ "type": "chat_message", "payload": { "agentId": string, "role": "user" | "assistant", "content": string, "isStreaming": boolean } }

// System alert
{ "type": "system_alert", "payload": { "severity": "info" | "warning" | "error", "message": string, "timestamp": string } }
```

---

## Data Models

```typescript
// Agent
interface Agent {
  id: string;
  name: string;
  model: string;
  systemPrompt?: string;
  state: 'idle' | 'running' | 'error' | 'paused';
  iterations: number;
  totalTokens: number;
  totalCost: number;
  latencyMs: number;
  createdAt: string;
  lastActivity?: string;
  metadata: Record<string, unknown>;
}

// Activity
interface Activity {
  id: string;
  agentId: string;
  agentName: string;
  type: 'action' | 'a2a' | 'error' | 'system';
  content: string;
  status: 'running' | 'pending' | 'complete' | 'error';
  timestamp: string;
}

// A2A Request
interface A2ARequest {
  id: string;
  fromAgent: string;
  toAgent: string;
  content: string;
  status: 'pending' | 'approved' | 'denied';
  timestamp: string;
  response?: string;
}

// Chat Message
interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'tool';
  content: string;
  timestamp: string;
  isStreaming?: boolean;
}

// Workspace Layout
interface WorkspaceLayout {
  id: string;
  name: string;
  persona: 'developer' | 'operator' | 'monitor' | 'all-purpose';
  panels: PanelConfig[];
  isDefault: boolean;
  createdAt: string;
}

// Theme
interface Theme {
  id: string;
  name: string;
  colors: {
    background: string;
    surface: string;
    surfaceHover: string;
    border: string;
    text: string;
    textMuted: string;
    accent: string;
    statusRunning: string;
    statusIdle: string;
    statusError: string;
    statusPaused: string;
  };
}
```

---

## State Management

### Stores (Zustand)

```typescript
// workspaceStore
interface WorkspaceStore {
  persona: Persona;
  panels: PanelConfig[];
  isLocked: boolean;
  currentPreset: string;

  setPersona: (persona: Persona) => void;
  updatePanel: (id: string, updates: Partial<PanelConfig>) => void;
  toggleLock: () => void;
  resetLayout: () => void;
  savePreset: (name: string) => void;
  loadPreset: (name: string) => void;
}

// agentStore
interface AgentStore {
  agents: Map<string, Agent>;
  selectedAgentId: string | null;

  setAgents: (agents: Agent[]) => void;
  updateAgent: (id: string, updates: Partial<Agent>) => void;
  setSelected: (id: string | null) => void;
  removeAgent: (id: string) => void;
}

// themeStore
interface ThemeStore {
  currentTheme: Theme;
  isDarkMode: boolean;

  setTheme: (theme: Theme) => void;
  toggleDarkMode: () => void;
}

// uiStore
interface UIStore {
  isDetailOpen: boolean;
  isSettingsOpen: boolean;
  isCreateAgentOpen: boolean;
  notifications: Toast[];
  wsConnectionStatus: 'connected' | 'reconnecting' | 'disconnected';

  openDetail: () => void;
  closeDetail: () => void;
  showNotification: (toast: Toast) => void;
  dismissNotification: (id: string) => void;
  setWSStatus: (status: WSConnectionStatus) => void;
}
```

---

## First-Launch Onboarding Wizard

### Step 1: Welcome
- "What will you primarily use NEXUS for?"
- 4 persona cards with descriptions
- Option to skip → defaults to All-Purpose

### Step 2: API Keys (Optional)
- Input fields for: OpenAI, Anthropic, NVIDIA, Ollama
- "Skip for now" button (uses local defaults)
- Keys stored securely via existing secrets system

### Step 3: Default Model
- Dropdown of available models based on configured API keys
- Default: gpt-4o or equivalent

### Step 4: Ready
- Preview of workspace layout
- "Start Using NEXUS" button
- Settings accessible later via gear icon

---

## Visual Design

### Color Palette (Dark Command Center)

| Token | Value | Usage |
|-------|-------|-------|
| `background` | #0a0a0f | Page background |
| `surface` | #16161f | Cards, panels |
| `surfaceHover` | #1e1e2a | Hover states |
| `border` | #2a2a3a | Panel borders, dividers |
| `text` | #e4e4e7 | Primary text |
| `textMuted` | #71717a | Secondary text |
| `accent` | #6366f1 | Interactive elements, focus |
| `statusRunning` | #22c55e | Running state (with pulse) |
| `statusIdle` | #eab308 | Idle/waiting state |
| `statusError` | #ef4444 | Error state (with flash) |
| `statusPaused` | #71717a | Paused state |

### Status Animations

| State | Animation | CSS |
|-------|-----------|-----|
| Running | Slow pulse (2s) | `animate-pulse` |
| Error | Fast flash (0.6s) | `animate-fast-blink` |
| Connecting | Blink (1.5s) | `animate-blink` |

### Typography

| Element | Size | Weight |
|---------|------|--------|
| Page title | 18px | 600 |
| Section header | 14px | 600 |
| Body | 13px | 400 |
| Label | 12px | 500 |
| Caption | 11px | 400 |

---

## Performance Considerations

- **Virtualized lists** (react-window) for agent list when >50 agents
- **Activity timeline:** Virtualized, show last 100 items, lazy load older
- **Layout debounce:** Auto-save layout 500ms after last change
- **WebSocket batching:** Aggregate updates in 100ms windows
- **React.memo** + **useMemo** for expensive computations
- **Code splitting** per panel type for initial load

---

## Error Handling & Resilience

- **WebSocket auto-reconnect:** Exponential backoff (1s → 2s → 4s → 8s → max 30s)
- **Connection status indicator:** Status bar shows 🟢/🟡/🔴
- **REST failure:** Toast notification + retry button + fallback to cached data
- **Optimistic updates:** Show immediately → rollback on failure
- **Offline mode:** Queue mutations → replay on reconnect
- **Health check:** Ping every 30s to detect silent disconnections

---

## Component States

| Component | States |
|-----------|--------|
| StatusDot | running (pulse), idle, error (flash), paused |
| AgentCard | default, selected (ring), error (red border) |
| ActivityItem | action, a2a, error, system (colored left border) |
| ChatBubble | user (right), assistant (left), streaming, tool |
| Panel | default, collapsed, focused, dragging, resizing |
| Button | default, hover, active, disabled, loading |
| Toast | info, success, warning, error (auto-dismiss 5s) |
| Modal | open, closing (with backdrop blur) |
| LoadingSkeleton | animated pulse placeholder |

---

## Not Doing (and Why)

- **GraphQL API** — REST is sufficient for current data patterns; can add later if query complexity grows
- **Knowledge Graph visualization** — Extension (v2), core v1 focuses on operations
- **Full sandbox console UI** — Extension (v2), limited sandbox status in v1
- **Mobile native apps** — Web-only for v1; responsive web works on tablets
- **Team collaboration features** — Multiplayer sync is complex; individual workspaces first
- **Audit log viewer** — Extension (v2), security module has this data

---

## Open Questions

1. Should workspace layouts sync across devices via REST API?
2. How should we handle agent creation from the UI — modal or inline form?
3. What's the max number of agents before virtualized list is needed?
4. Should we support multiple simultaneous chat windows (split view)?
5. How granular should notification permissions be?

---

## Implementation Order

1. **Phase 1:** Frontend foundation (Vite, React, Tailwind, routing, theme)
2. **Phase 2:** Core components (StatusDot, Button, Panel, etc.)
3. **Phase 3:** Workspace system (PanelManager, drag/resize, layout persistence)
4. **Phase 4:** Agent panels (AgentList, AgentDetail, AgentControls)
5. **Phase 5:** WebSocket integration (real-time updates)
6. **Phase 6:** Chat interface
7. **Phase 7:** A2A Queue panel
8. **Phase 8:** Onboarding wizard
9. **Phase 9:** Theme system (light mode)
10. **Phase 10:** Testing + polish