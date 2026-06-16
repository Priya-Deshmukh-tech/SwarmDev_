/**
 * StatsBar — Shown when pipeline completes. Summary stats + download button.
 */
import { getDownloadUrl } from '../../utils/api'

export function StatsBar({ stats, downloadUrl, projectId }) {
  const href = downloadUrl
    ? `${import.meta.env.VITE_API_URL || 'http://localhost:8000'}${downloadUrl}`
    : getDownloadUrl(projectId)

  return (
    <div className="border-t border-cyan-500/30 bg-cyan-950/20 px-4 py-3">
      <div className="flex items-center justify-between">
        <div className="flex gap-6">
          {stats && Object.entries(stats).map(([key, value]) => (
            <div key={key} className="text-center">
              <div className="text-lg font-bold text-cyan-400">{value}</div>
              <div className="text-xs text-gray-500 capitalize">{key.replace(/_/g, ' ')}</div>
            </div>
          ))}
        </div>
        <a
          href={href}
          download
          className="bg-cyan-600 hover:bg-cyan-500 text-white font-semibold px-4 py-2 rounded-lg text-sm transition-colors flex items-center gap-2"
        >
          ⬇ Download Project
        </a>
      </div>
    </div>
  )
}

export default StatsBar
