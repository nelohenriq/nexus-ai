import { useEffect, useState } from 'react'
import { wsService, type WSMessage } from '@/services/websocket'

export function useWebSocket() {
  const [isConnected, setIsConnected] = useState(false)
  const [lastMessage, setLastMessage] = useState<WSMessage | null>(null)

  useEffect(() => {
    wsService
      .connect()
      .then(() => setIsConnected(true))
      .catch(() => setIsConnected(false))

    const unsubscribe = wsService.subscribe('agent_status', (msg) => {
      setLastMessage(msg)
    })

    return () => {
      unsubscribe()
      wsService.disconnect()
    }
  }, [])

  return { isConnected, lastMessage }
}
