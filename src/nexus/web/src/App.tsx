import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import OnboardingWizard from './pages/OnboardingWizard'
import Agents from './pages/Agents'
import Chat from './pages/Chat'
import KnowledgeGraph from './pages/KnowledgeGraph'
import A2ARequests from './pages/A2ARequests'
import Settings from './pages/Settings'

function App() {
  const onboardingCompleted = localStorage.getItem('nexus_onboarding_completed') === 'true'

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/onboarding" element={onboardingCompleted ? <Navigate to="/" replace /> : <OnboardingWizard />} />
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
