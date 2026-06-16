/**
 * AgentCard — Shows a single agent's name, role, and current status.
 * Status: idle | running | complete | failed
 */

const STATUS_STYLES = {
  idle:     { dot: 'bg-gray-600',  bg: 'bg-gray-900',   border: 'border-gray-800',  label: 'Idle' },
  running:  { dot: 'bg-blue-400',  bg: 'bg-blue-950/40', border: 'border-blue-700',  label: 'Working...' },
  complete: { dot: 'bg-green-400', bg: 'bg-green-950/30', border: 'border-green-800', label: 'Done' },
  failed:   { dot: 'bg-red-400',   bg: 'bg-red-950/30',  border: 'border-red-800',   label: 'Failed' },
}

export default function AgentCard({ agent, status }) {
  const style = STATUS_STYLES[status] || STATUS_STYLES.idle
  const isRunning = status === 'running'

  return (
    <div className={`rounded-lg border px-3 py-2 transition-all duration-300 ${style.bg} ${style.border}`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-base">{agent.icon}</span>
          <div>
            <div className="text-sm font-medium text-white">{agent.name}</div>
            <div className="text-xs text-gray-500">{agent.role}</div>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <div className={`w-1.5 h-1.5 rounded-full ${style.dot} ${isRunning ? 'animate-pulse' : ''}`} />
          <span className="text-xs text-gray-500">{style.label}</span>
        </div>
      </div>
    </div>
  )
}
