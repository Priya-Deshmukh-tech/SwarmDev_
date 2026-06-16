/**
 * useAgentFeed — Real-time WebSocket hook (Phase 1 fix)
 *
 * Fixes:
 * 1. Exponential backoff on reconnect (1s → 2s → 4s → 8s, cap 30s) instead
 *    of a fixed 3 s timer that floods the server on sustained disconnect.
 * 2. Reconnect guard also checks readyState CONNECTING (0) so we never open
 *    a second socket while the first is still handshaking.
 * 3. `shouldReconnect` is set to false when a pipeline_complete or
 *    pipeline_failed event arrives — no pointless reconnects after finish.
 * 4. On every new WS connection the server sends a "state_snapshot" event;
 *    the hook exposes it as `snapshot` so ProjectPage can resync agent
 *    statuses after a reconnect without replaying the full event log.
 * 5. Ping interval (30 s) keeps the socket alive through idle proxies and
 *    lets us detect a silently-dead connection before the OS timeout fires.
 */

import { useState, useEffect, useRef, useCallback } from 'react'

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8001'

const BACKOFF_BASE_MS = 1000
const BACKOFF_MAX_MS = 30_000
const PING_INTERVAL_MS = 30_000

export function useAgentFeed(projectId) {
  const [events, setEvents] = useState([])
  const [isConnected, setIsConnected] = useState(false)
  const [latestEvent, setLatestEvent] = useState(null)
  const [snapshot, setSnapshot] = useState(null)

  const wsRef = useRef(null)
  const reconnectTimer = useRef(null)
  const pingTimer = useRef(null)
  const shouldReconnect = useRef(true)
  const retryCount = useRef(0)

  const clearTimers = () => {
    clearTimeout(reconnectTimer.current)
    clearInterval(pingTimer.current)
  }

  const connect = useCallback(() => {
    if (!projectId) return

    // Don't open a second socket if one is already open or connecting
    const state = wsRef.current?.readyState
    if (state === WebSocket.OPEN || state === WebSocket.CONNECTING) return

    try {
      const ws = new WebSocket(`${WS_URL}/ws/${projectId}`)
      wsRef.current = ws

      ws.onopen = () => {
        setIsConnected(true)
        retryCount.current = 0

        // Confirm the connection is alive
        ws.send(JSON.stringify({ type: 'ping', timestamp: new Date().toISOString() }))

        // Keep-alive ping to detect silently-dead connections
        clearInterval(pingTimer.current)
        pingTimer.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'ping', timestamp: new Date().toISOString() }))
          }
        }, PING_INTERVAL_MS)
      }

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)

          if (msg.type === 'pong') return

          // Snapshot from server on (re)connect — used by ProjectPage to
          // resync agent cards without replaying the entire event log.
          if (msg.type === 'state_snapshot') {
            setSnapshot(msg.data)
            return
          }

          // Stop reconnecting once the pipeline has reached a terminal state
          if (msg.type === 'pipeline_complete' || msg.type === 'pipeline_failed') {
            shouldReconnect.current = false
          }

          setLatestEvent(msg)
          setEvents(prev => [...prev, { ...msg, id: `${Date.now()}-${Math.random()}` }])
        } catch (e) {
          console.error('Failed to parse WS message:', e)
        }
      }

      ws.onclose = (e) => {
        setIsConnected(false)
        clearInterval(pingTimer.current)

        // Normal close (1000) or deliberate stop → don't reconnect
        if (!shouldReconnect.current || e.code === 1000) return

        // Exponential backoff
        const delay = Math.min(BACKOFF_BASE_MS * 2 ** retryCount.current, BACKOFF_MAX_MS)
        retryCount.current += 1
        reconnectTimer.current = setTimeout(connect, delay)
      }

      ws.onerror = () => {
        // onclose fires immediately after onerror and drives reconnect logic
        setIsConnected(false)
      }
    } catch (err) {
      console.error('WebSocket connect error:', err)
      setIsConnected(false)
    }
  }, [projectId])

  useEffect(() => {
    shouldReconnect.current = true
    retryCount.current = 0
    connect()
    return () => {
      shouldReconnect.current = false
      clearTimers()
      if (wsRef.current) {
        wsRef.current.close(1000, 'Component unmounted')
      }
    }
  }, [connect])

  const sendApproval = useCallback((approved) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: approved ? 'approve' : 'reject',
        timestamp: new Date().toISOString(),
      }))
    }
  }, [])

  return { events, isConnected, latestEvent, snapshot, sendApproval }
}
