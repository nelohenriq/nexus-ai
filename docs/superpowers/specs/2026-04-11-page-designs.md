# NEXUS Web Gateway - Page Designs

## Overview

This document specifies the UI designs for the 5 placeholder pages in the NEXUS Web Gateway. The Dashboard page is already implemented; this spec covers Settings, Chat, Agents, A2A Requests, and Knowledge Graph.

## Design System

All pages follow the existing DESIGN.md (Sentry-inspired) with:
- Dark theme: `#1a1a2e` background, `#16213e` cards, `#6366f1` accent
- Status colors: `#10b981` (running), `#f59e0b` (idle/pending), `#ef4444` (error)
- Typography: System font stack, 14px body, 18px headings
- Consistent header with tab navigation

---

## 1. Settings Page

**Layout:** Card-Based Grid (expandable)

### Structure
```
┌─────────────────────────────────────────────────────┐
│ Header [Settings] [Reset to Defaults] [Save All]    │
├─────────────────────────────────────────────────────┤
│ ┌─────────┐ ┌─────────┐ ┌─────────┐                │
│ │ API Keys│ │ Models  │ │Templates│                │
│ │ 2 keys  │ │gpt-4-tur│ │ 3 items │                │
│ └─────────┘ └─────────┘ └─────────┘                │
│ ┌─────────┐ ┌─────────┐ ┌─────────┐                │
│ │Appearanc│ │ Storage │ │Advanced │                │
│ │Dark mode│ │ Local   │ │Debug off│                │
│ └─────────┘ └─────────┘ └─────────┘                │
│                                                     │
│ [Expanded Card View - shows settings when clicked]  │
└─────────────────────────────────────────────────────┘
```

### Components

**SettingsCard**
- Icon + title + description + status badge
- Click to expand inline (spans full width)
- Shows settings form when expanded

**Settings Categories:**
1. **API Keys** - OpenAI, Anthropic, default provider selector
2. **Model Defaults** - Default model, temperature, max tokens
3. **Agent Templates** - Saved agent configurations
4. **Appearance** - Theme toggle, animations, display density
5. **Storage** - Data persistence, export/import
6. **Advanced** - Debug mode, experimental features

### Interactions
- Click card → expands to show settings form
- Click another card → collapses current, expands new
- Forms auto-save or explicit "Save" button per section

---

## 2. Chat Page

**Layout:** Sidebar + Chat (agent list on left)

### Structure
```
┌──────────┬──────────────────────────────────────────┐
│ AGENTS   │ Chat with: Research Agent     [running] │
│          │                                          │
│ [Research]│  Agent: Hello! How can I help?          │
│ [Code]   │                                          │
│ [Summari]│  User: Search for AI trends             │
│ [Writer] │                                          │
│          │  Agent: I found several articles...     │
│          │                                          │
│          │──────────────────────────────────────────│
│          │ [Type a message...            ] [Send]   │
└──────────┴──────────────────────────────────────────┘
```

### Components

**AgentSidebar**
- List of all agents with status dot
- Active agent highlighted
- Click to switch chat context
- New chat button at top

**ChatHeader**
- Agent name + model badge
- Status indicator
- Clear history button

**ChatMessages**
- Message bubbles (user: right, agent: left)
- Agent name shown above each agent message
- Timestamp on hover
- Streaming indicator for active responses

**ChatInput**
- Text input with placeholder
- Send button (disabled when empty)
- Keyboard shortcut: Enter to send

### Interactions
- Select agent from sidebar → loads chat history
- Send message → triggers agent response
- Real-time updates via WebSocket

---

## 3. Agents Page

**Layout:** Table List (compact with stats)

### Structure
```
┌─────────────────────────────────────────────────────┐
│ [+ New Agent]              [Search agents...    ]   │
├─────────────────────────────────────────────────────┤
│ ● Research Agent    gpt-4-turbo    5 iter • 2.3K tok│
│ ● Code Assistant    claude-3-opus  12 iter • 8.4K  │
│ ○ Summarizer        gpt-3.5-turbo  0 iter • idle   │
│ ● Data Processor    gpt-4          error           │
│ ● Writer Bot        claude-3-sonnet 8 iter • 4.2K  │
└─────────────────────────────────────────────────────┘
```

### Components

**Toolbar**
- "New Agent" button (opens modal)
- Search input (filters by name)

**AgentRow**
- Status dot (running/idle/error/paused)
- Agent name (clickable → opens detail)
- Model name
- Iteration count + token usage

**AgentDetail (modal or expandable)**
- Full agent info
- Actions: Pause, Stop, Chat, Delete
- Configuration details

### Interactions
- Click row → expands details or opens modal
- Search → filters list in real-time
- New Agent → opens creation modal

---

## 4. A2A Requests Page

**Layout:** Timeline View (chronological with status dots)

### Structure
```
┌─────────────────────────────────────────────────────┐
│ [Live Feed] [History]                               │
├─────────────────────────────────────────────────────┤
│    │                                               │
│    ●── 18:42:15                                    │
│    │   [Research → Code] Pending                   │
│    │   "Get implementation details for auth"       │
│    │   [Approve] [Deny]                            │
│    │                                               │
│    ●── 18:41:30                                    │
│    │   [Analyst → Writer] Approved                 │
│    │   "Provide summary of Q3 data"                │
│    │                                               │
│    ●── 18:40:45                                    │
│        [Code → Research] Denied                    │
│        "Request code review"                       │
└─────────────────────────────────────────────────────┘
```

### Components

**TimelineTabBar**
- "Live Feed" (pending requests)
- "History" (all past requests)

**TimelineItem**
- Status dot (yellow=pending, green=approved, red=denied)
- Timestamp
- From/To agent badges
- Request content
- Action buttons (only for pending)

**VerticalLine**
- Connects timeline items visually

### Interactions
- Click pending request → approve/deny buttons active
- Approved/denied requests fade and move to history
- Real-time updates: new requests appear at top with animation

---

## 5. Knowledge Graph Page

**Layout:** Hybrid View (graph + detail panel)

### Structure
```
┌─────────────────────────────────────────────────────┐
│ [Graph] [List]                        [Filters ▼]   │
├────────────────────────────────┬────────────────────┤
│         ┌──●──┐                │ SELECTED: Research │
│         │  R  │                │                    │
│         └──┬──┘                │ MEMORIES (24)      │
│            │                   │ • AI trends 2024   │
│    ┌──●──┐ │ ┌──●──┐          │ • Web search res   │
│    │  C  │─┴─│  S  │          │ • Summary draft    │
│    └──┬──┘   └─────┘          │                    │
│       │                       │ CONNECTIONS        │
│   ┌──●──┐                     │ → Code Assistant   │
│   │  D  │                     │ → Summarizer       │
│   └─────┘                     │                    │
├────────────────────────────────┴────────────────────┤
│ [Zoom] [Fit] [Export]                              │
└─────────────────────────────────────────────────────┘
```

### Components

**GraphCanvas**
- Draggable nodes for each agent
- Edges showing connections/relationships
- Node color = agent status
- Click node → shows detail panel

**DetailPanel**
- Selected agent name
- Memory count + list of recent memories
- Connection list (other agents it communicates with)
- Actions: View full memory, Clear memory

**Toolbar**
- Graph/List toggle
- Filters dropdown (by agent, by memory type)
- Zoom controls
- Export button

### Interactions
- Click node → updates detail panel
- Drag node → repositions on canvas
- Zoom/pan with mouse wheel
- List view shows structured data instead of graph

---

## Shared Components

### StatusDot
```tsx
<StatusDot status="running" /> // green, pulsing
<StatusDot status="idle" />    // yellow
<StatusDot status="error" />   // red, fast-flash
<StatusDot status="paused" />  // gray
```

### AgentBadge
```tsx
<AgentBadge name="Research" status="running" />
// Shows: [● Research]
```

### RequestBadge (A2A)
```tsx
<RequestBadge from="Research" to="Code" />
// Shows: [Research → Code]
```

---

## API Endpoints Needed

### Settings
- `GET /api/settings` - Get all settings
- `PUT /api/settings` - Update settings
- `GET /api/settings/templates` - Get agent templates
- `POST /api/settings/templates` - Create template

### Chat
- `GET /api/chat/:agentId/history` - Get chat history
- `POST /api/chat/:agentId/message` - Send message
- WebSocket: `chat_message` events

### Agents
- `GET /api/agents` - List all agents
- `POST /api/agents` - Create new agent
- `GET /api/agents/:id` - Get agent details
- `DELETE /api/agents/:id` - Delete agent

### A2A Requests
- `GET /api/a2a` - List requests (filter by status)
- `POST /api/a2a/:id/approve` - Approve request
- `POST /api/a2a/:id/deny` - Deny request

### Knowledge Graph
- `GET /api/knowledge/:agentId` - Get agent knowledge
- `GET /api/knowledge/graph` - Get full graph structure
- `DELETE /api/knowledge/:agentId/:memoryId` - Delete memory

---

## Implementation Order

1. **Settings** - Simplest, no real-time updates
2. **Agents** - Reuses existing agent data
3. **Chat** - WebSocket integration needed
4. **A2A Requests** - Timeline + WebSocket updates
5. **Knowledge Graph** - Most complex, needs graph library
