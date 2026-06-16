/**
 * ProjectPage — Main dashboard while swarm is running. (Phase 1 fix)
 *
 * Fixes:
 * 1. agent_start now clears the previously-running agent's status so only
 *    one agent shows "running" at a time.
 * 2. fileCount stale-closure bug: replaced the `fileCount === 0` read inside
 *    the latestEvent handler with a functional updater + a separate ref so
 *    the auto-tab-switch fires reliably on the very first file.
 * 3. Catch-up on reconnect: when `snapshot` arrives from useAgentFeed the
 *    component replays agent_statuses directly, restoring the UI to the
 *    correct state after a disconnect without replaying the full event log.
 * 4. agent_status events (new canonical event from orchestrator) are handled
 *    alongside agent_start/agent_complete/agent_error so both paths update
 *    agentStatuses consistently.
 * 5. pipeline_complete / pipeline_failed set shouldReconnect=false in the
 *    hook; ProjectPage additionally stops the progress animation.
 */

import { useState, useEffect, useRef } from 'react'
import { useParams } from 'react-router-dom'
import { useAgentFeed } from '../hooks/useAgentFeed'
import AgentCard from '../components/agents/AgentCard'
import LiveFeed from '../components/agents/LiveFeed'
import PipelineGraph from '../components/workflow/PipelineGraph'
import ApprovalModal from '../components/dashboard/ApprovalModal'
import OutputPanel from '../components/dashboard/OutputPanel'
import StatsBar from '../components/dashboard/StatsBar'
import FileExplorer from '../components/dashboard/FileExplorer'
import { getDownloadUrl } from '../utils/api'

const AGENTS = [
  { id: 'analyst', name: 'Analyst', icon: '📋', color: 'blue', role: 'Requirements Engineering' },
  { id: 'architect', name: 'Architect', icon: '🏗️', color: 'purple', role: 'System Design' },
  { id: 'frontend_dev', name: 'Frontend Dev', icon: '⚛️', color: 'cyan', role: 'UI Generation' },
  { id: 'backend_dev', name: 'Backend Dev', icon: '🐍', color: 'green', role: 'API Generation' },
  { id: 'qa_tester', name: 'QA Tester', icon: '🧪', color: 'yellow', role: 'Test Suite' },
  { id: 'debugger', name: 'Debugger', icon: '🔍', color: 'orange', role: 'Failure Analysis' },
  { id: 'devops', name: 'DevOps', icon: '🐳', color: 'teal', role: 'Deployment Config' },
  { id: 'doc_writer', name: 'Doc Writer', icon: '📝', color: 'pink', role: 'Documentation' },
]

const TABS = ['Output', 'Files']

// Map agent name → canonical id used in AGENTS array
const AGENT_NAME_TO_ID = {
  analyst: 'analyst',
  architect: 'architect',
  frontend_dev: 'frontend_dev',
  backend_dev: 'backend_dev',
  qa_tester: 'qa_tester',
  debugger: 'debugger',
  devops: 'devops',
  doc_writer: 'doc_writer',
}

export default function ProjectPage() {
  const { projectId } = useParams()
  const { events, isConnected, latestEvent, snapshot, sendApproval } = useAgentFeed(projectId)

  const [agentStatuses, setAgentStatuses] = useState({})
  const [approvalRequest, setApprovalRequest] = useState(null)
  const [pipelineStage, setPipelineStage] = useState(null)
  const [isComplete, setIsComplete] = useState(false)
  const [isFailed, setIsFailed] = useState(false)
  const [stats, setStats] = useState(null)
  const [downloadUrl, setDownloadUrl] = useState(null)
  const [rightTab, setRightTab] = useState('Output')
  const [fileCount, setFileCount] = useState(0)
  const [progressPercent, setProgressPercent] = useState(0)

  // Track whether we've switched to the Files tab yet — avoids stale closure
  const hasAutoSwitchedToFiles = useRef(false)

  // ── Catch-up on reconnect ──────────────────────────────────────────────────
  useEffect(() => {
    if (!snapshot) return

    // Rebuild agent statuses from snapshot without replaying all events
    const rebuilt = {}
    Object.entries(snapshot.agent_statuses || {}).forEach(([agentName, info]) => {
      const id = AGENT_NAME_TO_ID[agentName]
      if (id) rebuilt[id] = info.status || 'idle'
    })
    setAgentStatuses(rebuilt)

    if (snapshot.current_stage) setPipelineStage(snapshot.current_stage)

    if (snapshot.status === 'complete') setIsComplete(true)
    if (snapshot.status === 'failed') setIsFailed(true)
  }, [snapshot])

  // ── Live event handler ─────────────────────────────────────────────────────
  useEffect(() => {
    if (!latestEvent) return
    const { type, data } = latestEvent

    // agent_start: mark the new agent running; clear any previously-running
    // agent so only one agent shows "running" at a time.
    if (type === 'agent_start') {
      setPipelineStage(data.stage)
      setAgentStatuses(prev => {
        const next = { ...prev }
        // Clear stale "running" flags
        Object.keys(next).forEach(id => {
          if (next[id] === 'running') next[id] = 'idle'
        })
        const id = AGENT_NAME_TO_ID[data.agent]
        if (id) next[id] = 'running'
        return next
      })
    }

    // Canonical status event — authoritative, emitted by orchestrator for
    // every transition (running → complete | failed)
    if (type === 'agent_status') {
      const id = AGENT_NAME_TO_ID[data.agent]
      if (id) {
        setAgentStatuses(prev => ({ ...prev, [id]: data.status }))
      }
    }

    if (type === 'agent_complete') {
      const id = AGENT_NAME_TO_ID[data.agent]
      if (id) setAgentStatuses(prev => ({ ...prev, [id]: 'complete' }))
    }

    if (type === 'agent_error') {
      const id = AGENT_NAME_TO_ID[data.agent]
      if (id) setAgentStatuses(prev => ({ ...prev, [id]: 'failed' }))
    }

    if (type === 'file_created') {
      setFileCount(prev => {
        const next = prev + 1
        // Auto-switch to Files tab on the first file — use ref to avoid
        // stale closure reading prev === 0 after first render.
        if (!hasAutoSwitchedToFiles.current) {
          hasAutoSwitchedToFiles.current = true
          setRightTab('Files')
        }
        return next
      })
    }

    if (type === 'progress') {
      setProgressPercent(data.percent || 0)
    }

    if (type === 'approval_needed') {
      setApprovalRequest(data)
    }

    if (type === 'pipeline_complete') {
      setIsComplete(true)
      setProgressPercent(100)
      setStats({
        files: data.files_count,
        size: data.total_size ? `${Math.round(data.total_size / 1024)}kb` : '—',
        agents: AGENTS.length,
        stage: '✅ Done',
      })
      setDownloadUrl(data.download_url)
      // Mark all still-running agents as complete
      setAgentStatuses(prev => {
        const next = { ...prev }
        Object.keys(next).forEach(id => {
          if (next[id] === 'running') next[id] = 'complete'
        })
        return next
      })
    }

    if (type === 'pipeline_failed') {
      setIsFailed(true)
      setDownloadUrl(data.download_url)
      // Mark still-running agent as failed
      setAgentStatuses(prev => {
        const next = { ...prev }
        Object.keys(next).forEach(id => {
          if (next[id] === 'running') next[id] = 'failed'
        })
        return next
      })
    }
  }, [latestEvent])

  const handleApproval = (approved) => {
    sendApproval(approved)
    setApprovalRequest(null)
  }

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      {/* Header */}
      <header className="border-b border-gray-800 px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <a href="/" className="text-xl font-bold bg-gradient-to-r from-blue-400 to-cyan-400 bg-clip-text text-transparent">
            SwarmDev
          </a>
          <span className="text-gray-700">/</span>
          <span className="text-gray-500 text-sm font-mono">{projectId?.slice(0, 8)}</span>
        </div>
        <div className="flex items-center gap-4">
          {!isComplete && !isFailed && (
            <div className="flex items-center gap-2">
              <div className="w-32 h-1.5 bg-gray-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-blue-500 to-cyan-500 transition-all duration-500"
                  style={{ width: `${progressPercent}%` }}
                />
              </div>
              <span className="text-xs text-gray-500">{progressPercent}%</span>
            </div>
          )}
          {isComplete && (
            <a
              href={getDownloadUrl(projectId)}
              download
              className="bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-semibold px-3 py-1.5 rounded-lg transition-colors flex items-center gap-1.5"
            >
              ⬇ Download
            </a>
          )}
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${isComplete ? 'bg-cyan-400' :
                isFailed ? 'bg-red-400' :
                  isConnected ? 'bg-green-400 animate-pulse' : 'bg-yellow-400 animate-pulse'
              }`} />
            <span className="text-xs text-gray-400">
              {isComplete ? 'Complete' :
                isFailed ? 'Failed' :
                  isConnected ? 'Swarm Active' : 'Reconnecting…'}
            </span>
          </div>
        </div>
      </header>

      <div className="grid grid-cols-12 gap-0" style={{ height: 'calc(100vh - 57px)' }}>
        {/* Left: Agent Cards */}
        <div className="col-span-3 border-r border-gray-800 p-4 overflow-y-auto">
          <h2 className="text-xs font-semibold text-gray-500 uppercase tracking-widest mb-3">
            Agent Swarm
          </h2>
          <div className="space-y-2">
            {AGENTS.map(agent => (
              <AgentCard
                key={agent.id}
                agent={agent}
                status={agentStatuses[agent.id] || 'idle'}
              />
            ))}
          </div>
        </div>

        {/* Center: Pipeline + Live Feed */}
        <div className="col-span-6 flex flex-col border-r border-gray-800">
          <div className="border-b border-gray-800 p-4">
            <PipelineGraph
              currentStage={pipelineStage}
              agentStatuses={agentStatuses}
              isComplete={isComplete}
            />
          </div>

          <div className="flex-1 overflow-hidden">
            <LiveFeed events={events} />
          </div>

          {isComplete && stats && (
            <StatsBar stats={stats} downloadUrl={downloadUrl} projectId={projectId} />
          )}

          {isFailed && (
            <div className="border-t border-red-500/30 bg-red-950/20 px-4 py-3 flex items-center justify-between">
              <span className="text-red-400 text-sm">⚠ Pipeline failed. Partial files may be available.</span>
              {downloadUrl && (
                <a href={getDownloadUrl(projectId)} download
                  className="text-xs text-red-300 underline">Download partial</a>
              )}
            </div>
          )}
        </div>

        {/* Right: Tabbed Output / Files */}
        <div className="col-span-3 flex flex-col">
          <div className="border-b border-gray-800 flex">
            {TABS.map(tab => (
              <button
                key={tab}
                onClick={() => setRightTab(tab)}
                className={`flex-1 text-xs font-medium py-2.5 transition-colors ${rightTab === tab
                  ? 'text-white border-b-2 border-blue-500'
                  : 'text-gray-500 hover:text-gray-300'
                  }`}
              >
                {tab}
                {tab === 'Files' && fileCount > 0 && (
                  <span className="ml-1.5 bg-blue-600 text-white text-[10px] px-1.5 py-0.5 rounded-full">
                    {fileCount}
                  </span>
                )}
              </button>
            ))}
          </div>

          <div className="flex-1 p-4 overflow-hidden">
            {rightTab === 'Output' && (
              <OutputPanel events={events} projectId={projectId} />
            )}
            {rightTab === 'Files' && (
              <FileExplorer events={events} projectId={projectId} />
            )}
          </div>
        </div>
      </div>

      {approvalRequest && (
        <ApprovalModal
          request={approvalRequest}
          onApprove={() => handleApproval(true)}
          onReject={() => handleApproval(false)}
        />
      )}
    </div>
  )
}
