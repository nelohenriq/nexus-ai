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
