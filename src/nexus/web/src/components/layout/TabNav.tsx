import { NavLink } from 'react-router-dom'

const tabs = [
  { path: '/', label: 'Dashboard' },
  { path: '/agents', label: 'Agents' },
  { path: '/chat', label: 'Chat' },
  { path: '/knowledge', label: 'Knowledge Graph' },
  { path: '/a2a', label: 'A2A', badge: 7 },
  { path: '/settings', label: 'Settings' },
]

export function TabNav() {
  return (
    <nav className="flex bg-dark-800 px-4 border-b border-dark-700">
      {tabs.map((tab) => (
        <NavLink
          key={tab.path}
          to={tab.path}
          className={({ isActive }) =>
            `px-4 py-2 text-sm cursor-pointer ${
              isActive
                ? 'bg-dark-900 border-b-2 border-blue-600 text-blue-500'
                : 'text-gray-400 hover:text-gray-200'
            }`
          }
        >
          {tab.label}
          {tab.badge && (
            <span className="ml-1 px-1.5 py-0.5 rounded-full text-xs bg-purple-600">
              {tab.badge}
            </span>
          )}
        </NavLink>
      ))}
    </nav>
  )
}
