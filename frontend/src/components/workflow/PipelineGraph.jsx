/**
 * PipelineGraph — Visual representation of the 8-stage pipeline.
 * Shows current stage, completed stages, and flow between them.
 *
 * This is what makes SwarmDev look like real orchestration, not just API calls.
 */

const STAGES = [
  { id: 'analyze',   label: 'Analyze',    icon: '📋' },
  { id: 'architect', label: 'Architect',  icon: '🏗️' },
  { id: 'frontend',  label: 'Frontend',   icon: '⚛️' },
  { id: 'backend',   label: 'Backend',    icon: '🐍' },
  { id: 'test',      label: 'Test',       icon: '🧪' },
  { id: 'debug',     label: 'Debug',      icon: '🔍' },
  { id: 'deploy',    label: 'Deploy',     icon: '🚢' },
  { id: 'document',  label: 'Docs',       icon: '📝' },
]

const AGENT_TO_STAGE = {
  analyst:      'analyze',
  architect:    'architect',
  frontend_dev: 'frontend',
  backend_dev:  'backend',
  qa_tester:    'test',
  debugger:     'debug',
  devops:       'deploy',
  doc_writer:   'document',
}

export default function PipelineGraph({ currentStage, agentStatuses, isComplete }) {
  // Determine each stage's visual state
  const getStageStatus = (stageId) => {
    // Find any agent mapped to this stage
    const agentId = Object.keys(AGENT_TO_STAGE).find(a => AGENT_TO_STAGE[a] === stageId)
    if (!agentId) return 'idle'
    return agentStatuses[agentId] || 'idle'
  }

  const stageStyles = {
    idle:     'bg-gray-800 border-gray-700 text-gray-500',
    running:  'bg-blue-900/50 border-blue-500 text-blue-300 shadow-lg shadow-blue-500/20',
    complete: 'bg-green-900/30 border-green-600 text-green-400',
    failed:   'bg-red-900/30 border-red-600 text-red-400',
  }

  return (
    <div>
      <h2 className="text-xs font-semibold text-gray-500 uppercase tracking-widest mb-3">
        Pipeline
      </h2>
      <div className="flex items-center gap-1 overflow-x-auto pb-1">
        {STAGES.map((stage, idx) => {
          const status = isComplete ? 'complete' : getStageStatus(stage.id)
          const isActive = status === 'running'

          return (
            <div key={stage.id} className="flex items-center">
              <div className={`
                flex flex-col items-center px-3 py-2 rounded-lg border text-center min-w-[72px]
                transition-all duration-300 cursor-default
                ${stageStyles[status]}
              `}>
                <span className={`text-lg ${isActive ? 'animate-bounce' : ''}`}>
                  {stage.icon}
                </span>
                <span className="text-[10px] font-medium mt-0.5 whitespace-nowrap">
                  {stage.label}
                </span>
                {isActive && (
                  <div className="flex gap-0.5 mt-1">
                    {[0,1,2].map(i => (
                      <div
                        key={i}
                        className="w-1 h-1 bg-blue-400 rounded-full animate-bounce"
                        style={{ animationDelay: `${i * 0.15}s` }}
                      />
                    ))}
                  </div>
                )}
              </div>
              {idx < STAGES.length - 1 && (
                <div className={`w-4 h-px mx-0.5 ${
                  getStageStatus(STAGES[idx + 1].id) !== 'idle' || isComplete
                    ? 'bg-green-600' 
                    : 'bg-gray-700'
                }`} />
              )}
            </div>
          )
        })}

        {isComplete && (
          <div className="ml-3 text-sm text-cyan-400 font-semibold whitespace-nowrap">
            ✓ Complete
          </div>
        )}
      </div>
    </div>
  )
}
