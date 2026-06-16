/**
 * LandingPage — The entry point for the demo.
 *
 * User types their requirement here and launches the swarm.
 * This is the FIRST thing judges see. Make it count.
 *
 * Design: Dark, futuristic, agent-swarm aesthetic.
 * Key element: The requirement input field + "Launch Swarm" button.
 */

import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

const EXAMPLE_PROMPTS = [
  "Build a task management web app with user authentication",
  "Create an e-commerce product catalog with search and filters",
  "Build a personal blog with markdown support and comments",
  "Create a real-time chat application with rooms",
]

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001'

export default function LandingPage() {
  const [requirement, setRequirement] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const navigate = useNavigate()

  const handleLaunch = async () => {
    if (!requirement.trim() || requirement.length < 10) return
    setLoading(true)
    setError(null)

    try {
      const res = await fetch(`${API_URL}/api/projects`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ requirement }),
      })
      if (!res.ok) throw new Error('Failed to start project')
      const data = await res.json()
      navigate(`/project/${data.project_id}`)
    } catch (err) {
      setError('Could not connect to SwarmDev backend. Is the server running?')
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-950 flex flex-col items-center justify-center p-6">
      {/* Background grid effect */}
      <div className="fixed inset-0 bg-[linear-gradient(rgba(59,130,246,0.03)_1px,transparent_1px),linear-gradient(90deg,rgba(59,130,246,0.03)_1px,transparent_1px)] bg-[size:40px_40px]" />

      <div className="relative z-10 w-full max-w-2xl">
        {/* Logo */}
        <div className="text-center mb-12">
          <div className="inline-flex items-center gap-2 mb-4">
            <div className="w-10 h-10 bg-blue-500 rounded-lg flex items-center justify-center text-2xl">🤖</div>
            <h1 className="text-4xl font-bold text-white">SwarmDev</h1>
          </div>
          <p className="text-gray-400 text-lg">
            Describe what you want to build. An AI agent swarm does the rest.
          </p>
          <div className="flex items-center justify-center gap-4 mt-3 text-sm text-gray-600">
            <span>Powered by</span>
            <span className="text-blue-400">Azure OpenAI GPT-4o</span>
            <span>·</span>
            <span className="text-blue-400">8 Specialized Agents</span>
            <span>·</span>
            <span className="text-blue-400">Azure App Service</span>
          </div>
        </div>

        {/* Main input */}
        <div className="bg-gray-900 border border-gray-700 rounded-2xl p-6 shadow-2xl shadow-blue-500/10">
          <label className="block text-sm font-medium text-gray-300 mb-2">
            What do you want to build?
          </label>
          <textarea
            value={requirement}
            onChange={e => setRequirement(e.target.value)}
            placeholder="Build a task management web app with user authentication and due dates..."
            className="w-full bg-gray-800 border border-gray-600 rounded-xl px-4 py-3 text-white placeholder-gray-500 resize-none h-28 focus:outline-none focus:border-blue-500 transition-colors"
            onKeyDown={e => {
              if (e.key === 'Enter' && e.metaKey) handleLaunch()
            }}
          />

          {error && (
            <p className="text-red-400 text-sm mt-2">{error}</p>
          )}

          <button
            onClick={handleLaunch}
            disabled={loading || requirement.length < 10}
            className="mt-4 w-full bg-blue-600 hover:bg-blue-500 disabled:bg-gray-700 disabled:text-gray-500 text-white font-semibold py-3 px-6 rounded-xl transition-all duration-200 flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                Activating Swarm...
              </>
            ) : (
              <>🚀 Launch Agent Swarm</>
            )}
          </button>

          <p className="text-center text-gray-600 text-xs mt-3">⌘+Enter to submit</p>
        </div>

        {/* Example prompts */}
        <div className="mt-6">
          <p className="text-gray-600 text-sm text-center mb-3">Try an example:</p>
          <div className="grid grid-cols-2 gap-2">
            {EXAMPLE_PROMPTS.map((prompt, i) => (
              <button
                key={i}
                onClick={() => setRequirement(prompt)}
                className="text-left text-sm text-gray-400 bg-gray-900/50 border border-gray-800 hover:border-gray-600 hover:text-gray-300 rounded-lg px-3 py-2 transition-all"
              >
                {prompt}
              </button>
            ))}
          </div>
        </div>

        {/* Agent lineup preview */}
        <div className="mt-8 flex justify-center gap-3 flex-wrap">
          {['📋 Analyst', '🏗️ Architect', '⚛️ Frontend', '🐍 Backend', '🧪 QA', '🔍 Debugger', '🚢 DevOps', '📝 Docs'].map(agent => (
            <span key={agent} className="text-xs text-gray-600 bg-gray-900 border border-gray-800 px-2 py-1 rounded-full">
              {agent}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
