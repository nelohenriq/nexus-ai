export type AgentState = 'idle' | 'running' | 'error' | 'paused';

export type Persona = 'developer' | 'operator' | 'monitor' | 'all-purpose';

export interface OnboardingData {
  persona: Persona | null;
  apiKeys: {
    openai?: string;
    anthropic?: string;
    nvidia?: string;
    ollama?: string;
  };
  defaultModel: string;
  completed: boolean;
}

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
