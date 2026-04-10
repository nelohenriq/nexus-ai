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
