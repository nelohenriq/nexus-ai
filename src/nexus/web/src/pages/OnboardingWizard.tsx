import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import type { Persona } from '@/types'

const personas: { id: Persona; title: string; description: string; icon: string }[] = [
  {
    id: 'developer',
    title: 'Developer',
    description: 'Build and debug agents, test tools, inspect behavior diffs',
    icon: '🔧'
  },
  {
    id: 'operator',
    title: 'Operator',
    description: 'Orchestrate multi-agent workflows, approve A2A requests',
    icon: '🎛️'
  },
  {
    id: 'monitor',
    title: 'Monitor',
    description: 'Observe system health, cost management, anomaly detection',
    icon: '📊'
  },
  {
    id: 'all-purpose',
    title: 'All-Purpose',
    description: 'General-purpose use with balanced feature access',
    icon: '✨'
  }
]

const defaultModels = [
  'gpt-4o',
  'gpt-4-turbo',
  'gpt-3.5-turbo',
  'claude-3-opus',
  'claude-3-sonnet',
  'claude-3-haiku',
  'nvidia/llama-3.1-nemotron-70b-instruct',
  'ollama/llama3.2'
]

interface StepProps {
  onNext: () => void
  onBack?: () => void
  onFinish?: () => void
}

function WelcomeStep({ onNext }: StepProps) {
  return (
    <div className="space-y-6">
      <div className="text-center">
        <h1 className="text-3xl font-bold text-gray-100 mb-2">Welcome to NEXUS</h1>
        <p className="text-gray-400">Unified Agentic AI Framework</p>
      </div>
      <div className="text-center">
        <p className="text-gray-300 mb-6">What will you primarily use NEXUS for?</p>
        <div className="grid grid-cols-2 gap-4 max-w-2xl mx-auto">
          {personas.map((persona) => (
            <button
              key={persona.id}
              onClick={() => {
                localStorage.setItem('nexus_onboarding_persona', persona.id)
                onNext()
              }}
              className="p-4 bg-dark-800 border border-dark-700 rounded-lg text-left
                         hover:border-indigo-500 hover:bg-dark-700 transition-all
                         group focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <div className="text-3xl mb-2">{persona.icon}</div>
              <div className="font-semibold text-gray-100 group-hover:text-indigo-400">
                {persona.title}
              </div>
              <div className="text-xs text-gray-500 mt-1">{persona.description}</div>
            </button>
          ))}
        </div>
      </div>
      <div className="text-center">
        <button
          onClick={() => {
            localStorage.setItem('nexus_onboarding_persona', 'all-purpose')
            onNext()
          }}
          className="text-gray-500 hover:text-gray-300 text-sm underline"
        >
          Skip and use defaults
        </button>
      </div>
    </div>
  )
}

function APIKeysStep({ onNext, onBack }: StepProps) {
  const [keys, setKeys] = useState({
    openai: '',
    anthropic: '',
    nvidia: '',
    ollama: ''
  })

  return (
    <div className="space-y-6 max-w-lg mx-auto">
      <div className="text-center">
        <h2 className="text-2xl font-bold text-gray-100 mb-2">API Keys</h2>
        <p className="text-gray-400">Configure your LLM provider API keys (optional)</p>
      </div>
      <div className="space-y-4">
        {[
          { key: 'openai', label: 'OpenAI', placeholder: 'sk-...' },
          { key: 'anthropic', label: 'Anthropic', placeholder: 'sk-ant-...' },
          { key: 'nvidia', label: 'NVIDIA', placeholder: 'nvapi-...' },
          { key: 'ollama', label: 'Ollama', placeholder: 'http://localhost:11434' }
        ].map(({ key, label, placeholder }) => (
          <div key={key}>
            <label className="block text-sm font-medium text-gray-300 mb-1">
              {label}
            </label>
            <input
              type="password"
              value={keys[key as keyof typeof keys]}
              onChange={(e) => setKeys({ ...keys, [key]: e.target.value })}
              placeholder={placeholder}
              className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg
                         text-gray-200 placeholder-gray-600
                         focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500"
            />
          </div>
        ))}
      </div>
      <div className="flex justify-between pt-4">
        <button
          onClick={onBack}
          className="px-4 py-2 text-gray-400 hover:text-gray-200"
        >
          Back
        </button>
        <div className="space-x-3">
          <button
            onClick={() => onNext()}
            className="px-4 py-2 text-gray-400 hover:text-gray-200"
          >
            Skip for now
          </button>
          <button
            onClick={() => {
              localStorage.setItem('nexus_onboarding_api_keys', JSON.stringify(keys))
              onNext()
            }}
            className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
          >
            Continue
          </button>
        </div>
      </div>
    </div>
  )
}

function DefaultModelStep({ onNext, onBack }: StepProps) {
  const [model, setModel] = useState('gpt-4o')

  return (
    <div className="space-y-6 max-w-lg mx-auto">
      <div className="text-center">
        <h2 className="text-2xl font-bold text-gray-100 mb-2">Default Model</h2>
        <p className="text-gray-400">Select your default LLM for agents</p>
      </div>
      <div>
        <label className="block text-sm font-medium text-gray-300 mb-2">
          Model
        </label>
        <select
          value={model}
          onChange={(e) => setModel(e.target.value)}
          className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg
                     text-gray-200 focus:outline-none focus:border-indigo-500"
        >
          {defaultModels.map((m) => (
            <option key={m} value={m}>{m}</option>
          ))}
        </select>
      </div>
      <div className="flex justify-between pt-4">
        <button
          onClick={onBack}
          className="px-4 py-2 text-gray-400 hover:text-gray-200"
        >
          Back
        </button>
        <button
          onClick={() => {
            localStorage.setItem('nexus_onboarding_default_model', model)
            onNext()
          }}
          className="px-6 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
        >
          Continue
        </button>
      </div>
    </div>
  )
}

function ReadyStep({ onFinish }: StepProps) {
  const persona = localStorage.getItem('nexus_onboarding_persona') || 'all-purpose'
  const model = localStorage.getItem('nexus_onboarding_default_model') || 'gpt-4o'

  return (
    <div className="space-y-6 max-w-lg mx-auto text-center">
      <div className="text-6xl">🚀</div>
      <div>
        <h2 className="text-2xl font-bold text-gray-100 mb-2">You're All Set!</h2>
        <p className="text-gray-400">NEXUS is ready to use</p>
      </div>
      <div className="bg-dark-800 border border-dark-700 rounded-lg p-4 text-left">
        <div className="text-sm space-y-2">
          <div className="flex justify-between">
            <span className="text-gray-500">Persona:</span>
            <span className="text-gray-200 capitalize">{persona}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">Default Model:</span>
            <span className="text-gray-200">{model}</span>
          </div>
        </div>
      </div>
      <button
        onClick={onFinish}
        className="px-8 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700
                   font-semibold text-lg"
      >
        Start Using NEXUS
      </button>
      <div>
        <span className="text-gray-500 text-sm">
          You can change these settings later in
        </span>{' '}
        <button
          onClick={() => window.location.href = '/settings'}
          className="text-indigo-400 hover:text-indigo-300 text-sm underline"
        >
          Settings
        </button>
      </div>
    </div>
  )
}

export default function OnboardingWizard() {
  const [step, setStep] = useState(0)
  const navigate = useNavigate()

  const steps: JSX.Element[] = [
    <WelcomeStep key="welcome" onNext={() => setStep(1)} />,
    <APIKeysStep key="apikeys" onNext={() => setStep(2)} onBack={() => setStep(0)} />,
    <DefaultModelStep key="model" onNext={() => setStep(3)} onBack={() => setStep(1)} />,
    <ReadyStep
      key="ready"
      onNext={() => {}}
      onFinish={() => {
        localStorage.setItem('nexus_onboarding_completed', 'true')
        navigate('/')
      }}
    />
  ]

  return (
    <div className="min-h-screen bg-dark-900 flex items-center justify-center p-4">
      <div className="w-full max-w-3xl">
        {/* Progress indicator */}
        <div className="flex justify-center mb-8">
          <div className="flex items-center gap-2">
            {[0, 1, 2, 3].map((i) => (
              <div
                key={i}
                className={`w-3 h-3 rounded-full transition-colors ${
                  i <= step ? 'bg-indigo-500' : 'bg-dark-700'
                }`}
              />
            ))}
          </div>
        </div>

        {/* Step content */}
        <div className="bg-dark-800 border border-dark-700 rounded-xl p-8">
          {steps[step]}
        </div>
      </div>
    </div>
  )
}