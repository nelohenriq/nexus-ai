const API_BASE = '/api'

export interface AgentResponse {
  id: string
  name: string
  model: string
  state: 'idle' | 'running' | 'error' | 'paused'
  iterations: number
  tokens: number
  messages: number
}

export async function fetchAgents(): Promise<AgentResponse[]> {
  const response = await fetch(`${API_BASE}/agents`)
  if (!response.ok) throw new Error('Failed to fetch agents')
  return response.json()
}

export async function createAgent(data: {
  name: string
  model: string
  system_prompt?: string
  api_key?: string
  base_url?: string
}): Promise<AgentResponse> {
  const response = await fetch(`${API_BASE}/agents`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!response.ok) throw new Error('Failed to create agent')
  return response.json()
}

export async function sendChat(
  agentId: string,
  message: string
): Promise<{ response: string; iterations: number; tokens: number }> {
  const response = await fetch(`${API_BASE}/agents/${agentId}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  })
  if (!response.ok) throw new Error('Failed to send chat')
  return response.json()
}

export async function deleteAgent(agentId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/agents/${agentId}`, {
    method: 'DELETE',
  })
  if (!response.ok) throw new Error('Failed to delete agent')
}

export async function resetAgent(agentId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/agents/${agentId}/reset`, {
    method: 'POST',
  })
  if (!response.ok) throw new Error('Failed to reset agent')
}

export async function getAgentStatus(agentId: string): Promise<AgentResponse> {
  const response = await fetch(`${API_BASE}/agents/${agentId}`)
  if (!response.ok) throw new Error('Failed to get agent status')
  return response.json()
}
