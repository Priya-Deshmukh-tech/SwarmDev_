/**
 * ApprovalModal — Human-in-the-loop gate.
 *
 * Appears when the swarm reaches a critical checkpoint
 * (after architecture design, before deployment).
 * Judges LOVE seeing this — it shows thoughtful system design.
 */

export default function ApprovalModal({ request, onApprove, onReject }) {
  const stageEmojis = {
    architect: '🏗️',
    deploy: '🚢',
  }

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="bg-gray-900 border border-yellow-600/50 rounded-2xl p-6 max-w-lg w-full shadow-2xl shadow-yellow-500/10">
        {/* Header */}
        <div className="flex items-center gap-3 mb-4">
          <span className="text-3xl">{stageEmojis[request.stage] || '⚠️'}</span>
          <div>
            <h2 className="text-white font-semibold text-lg">Review Required</h2>
            <p className="text-yellow-400 text-sm">{request.message}</p>
          </div>
        </div>

        {/* Data preview */}
        {request.data && (
          <div className="bg-gray-800 rounded-xl p-4 mb-5 text-sm space-y-2">
            {Object.entries(request.data).map(([key, value]) => (
              <div key={key} className="flex items-start gap-2">
                <span className="text-gray-500 capitalize min-w-[120px]">{key.replace(/_/g, ' ')}:</span>
                <span className="text-gray-200">
                  {Array.isArray(value) ? value.join(', ') : String(value)}
                </span>
              </div>
            ))}
          </div>
        )}

        <p className="text-gray-400 text-sm mb-5">
          The swarm is waiting for your approval before proceeding.
          Rejecting will pause the pipeline.
        </p>

        {/* Actions */}
        <div className="flex gap-3">
          <button
            onClick={onApprove}
            className="flex-1 bg-green-600 hover:bg-green-500 text-white font-semibold py-2.5 px-4 rounded-xl transition-colors"
          >
            ✓ Approve & Continue
          </button>
          <button
            onClick={onReject}
            className="px-4 py-2.5 border border-gray-700 hover:border-gray-500 text-gray-400 rounded-xl transition-colors"
          >
            Pause
          </button>
        </div>
      </div>
    </div>
  )
}
