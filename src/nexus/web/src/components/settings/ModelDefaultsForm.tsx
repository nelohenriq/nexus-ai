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
