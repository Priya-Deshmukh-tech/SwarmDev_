export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001'
export const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8001'

export async function createProject(requirement) {
  const res = await fetch(`${API_URL}/api/projects`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ requirement }),
  })
  if (!res.ok) throw new Error('Failed to create project')
  return res.json()
}

export async function getProject(projectId) {
  const res = await fetch(`${API_URL}/api/projects/${projectId}`)
  if (!res.ok) throw new Error('Project not found')
  return res.json()
}

export async function listProjectFiles(projectId) {
  const res = await fetch(`${API_URL}/api/projects/${projectId}/files`)
  if (!res.ok) throw new Error('Failed to fetch files')
  return res.json()
}

export async function getProjectFile(projectId, filePath) {
  const res = await fetch(`${API_URL}/api/projects/${projectId}/files/${filePath}`)
  if (!res.ok) throw new Error('File not found')
  return res.text()
}

export function getDownloadUrl(projectId) {
  return `${API_URL}/api/projects/${projectId}/download`
}

export async function approveStage(projectId) {
  const res = await fetch(`${API_URL}/api/projects/${projectId}/approve`, { method: 'POST' })
  if (!res.ok) throw new Error('Failed to approve')
  return res.json()
}

export async function rejectStage(projectId) {
  const res = await fetch(`${API_URL}/api/projects/${projectId}/reject`, { method: 'POST' })
  if (!res.ok) throw new Error('Failed to reject')
  return res.json()
}
