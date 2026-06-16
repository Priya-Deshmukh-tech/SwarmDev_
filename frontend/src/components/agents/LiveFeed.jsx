/**
 * LiveFeed — Scrolling real-time event log from the agent swarm.
 *
 * This is the most visually impressive part of the demo.
 * Each event type has its own styling.
 * Auto-scrolls to the latest event.
 */

import { useEffect, useRef } from 'react'

const EVENT_STYLES = {
  agent_start:       { icon: '▶', color: 'text-blue-400',   bg: 'bg-blue-500/10' },
  agent_complete:    { icon: '✓', color: 'text-green-400',  bg: 'bg-green-500/10' },
  agent_error:       { icon: '✗', color: 'text-red-400',    bg: 'bg-red-500/10' },
  status:            { icon: '◆', color: 'text-gray-400',   bg: '' },
  approval_needed:   { icon: '⚠', color: 'text-yellow-400', bg: 'bg-yellow-500/10' },
  pipeline_complete: { icon: '★', color: 'text-cyan-400',   bg: 'bg-cyan-500/10' },
  pipeline_failed:   { icon: '✗', color: 'text-red-400',    bg: 'bg-red-500/10' },
}

function EventRow({ event }) {
  const style = EVENT_STYLES[event.type] || EVENT_STYLES.status
  const time = new Date(event.timestamp).toLocaleTimeString([], { hour12: false })
  const msg = event.data?.message || event.data?.output_preview || event.data?.error || JSON.stringify(event.data).slice(0, 120)

  return (
    <div className={`flex items-start gap-3 px-4 py-2.5 hover:bg-gray-800/30 transition-colors ${event.type === 'pipeline_complete' ? 'border-t border-cyan-500/30 mt-2' : ''}`}>
      <span className="text-gray-600 font-mono text-xs pt-0.5 w-16 shrink-0">{time}</span>
      <span className={`font-mono text-xs pt-0.5 shrink-0 ${style.color}`}>{style.icon}</span>
      <div className="flex-1 min-w-0">
        {event.data?.agent && (
          <span className={`text-xs font-semibold mr-2 ${style.color}`}>
            [{event.data.agent}]
          </span>
        )}
        <span className="text-sm text-gray-300 break-words">{msg}</span>
        {event.data?.error && (
          <div className="text-xs text-red-400 mt-1 font-mono">{event.data.error}</div>
        )}
      </div>
    </div>
  )
}

export default function LiveFeed({ events }) {
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [events])

  return (
    <div className="h-full flex flex-col">
      <div className="px-4 py-2 border-b border-gray-800 flex items-center justify-between">
        <h2 className="text-xs font-semibold text-gray-500 uppercase tracking-widest">
          Agent Communication Feed
        </h2>
        <span className="text-xs text-gray-600 font-mono">{events.length} events</span>
      </div>

      <div className="flex-1 overflow-y-auto font-mono">
        {events.length === 0 ? (
          <div className="flex items-center justify-center h-full text-gray-600 text-sm">
            Waiting for swarm to activate...
          </div>
        ) : (
          events.map(event => (
            <EventRow key={event.id} event={event} />
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
