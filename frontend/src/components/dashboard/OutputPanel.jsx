/**
 * OutputPanel — Right sidebar showing what each agent produced.
 * Displays output previews as they complete.
 */

import { useState } from 'react'

const STAGE_LABELS = {
  analyze:   { icon: '📋', label: 'Specification' },
  architect: { icon: '🏗️', label: 'Architecture' },
  frontend:  { icon: '⚛️', label: 'Frontend Code' },
  backend:   { icon: '🐍', label: 'Backend Code' },
  test:      { icon: '🧪', label: 'Test Results' },
  debug:     { icon: '🔍', label: 'Debug Report' },
  deploy:    { icon: '🚢', label: 'Deploy Config' },
  document:  { icon: '📝', label: 'Documentation' },
}

function OutputSection({ stage, data }) {
  const [expanded, setExpanded] = useState(false)
  const meta = STAGE_LABELS[stage] || { icon: '◆', label: stage }

  return (
    <div className="border border-gray-800 rounded-lg overflow-hidden mb-2">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between px-3 py-2 bg-gray-900 hover:bg-gray-800 transition-colors"
      >
        <div className="flex items-center gap-2">
          <span>{meta.icon}</span>
          <span className="text-sm text-gray-300 font-medium">{meta.label}</span>
        </div>
        <span className="text-gray-600 text-xs">{expanded ? '▲' : '▼'}</span>
      </button>

      {expanded && (
        <div className="px-3 py-2 bg-gray-950 text-xs text-gray-400 font-mono whitespace-pre-wrap max-h-48 overflow-y-auto">
          {JSON.stringify(data, null, 2).slice(0, 800)}
          {JSON.stringify(data).length > 800 && '\n... (truncated)'}
        </div>
      )}
    </div>
  )
}

export default function OutputPanel({ events, projectId }) {
  // Extract completed stage outputs from events
  const outputs = {}
  for (const event of events) {
    if (event.type === 'agent_complete' && event.data?.stage) {
      outputs[event.data.stage] = event.data
    }
  }

  return (
    <div>
      <h2 className="text-xs font-semibold text-gray-500 uppercase tracking-widest mb-3">
        Agent Outputs
      </h2>
      {Object.keys(outputs).length === 0 ? (
        <p className="text-gray-600 text-sm">Outputs will appear here as agents complete their work.</p>
      ) : (
        Object.entries(outputs).map(([stage, data]) => (
          <OutputSection key={stage} stage={stage} data={data} />
        ))
      )}
    </div>
  )
}
