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
