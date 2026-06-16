/**
 * FileExplorer — Live file tree panel.
 * Listens for file_created WS events and displays files as they're generated.
 * Clicking a file loads its content in a code preview pane.
 */

import { useState, useEffect } from 'react'
import { getProjectFile } from '../../utils/api'

const ICON_MAP = {
  react: '⚛️', javascript: '🟨', typescript: '🔷', python: '🐍',
  json: '📋', yaml: '⚙️', markdown: '📝', html: '🌐',
  css: '🎨', docker: '🐳', text: '📄',
}

const EXT_COLORS = {
  jsx: '#61dafb', js: '#f7df1e', py: '#3776ab', json: '#74c0fc',
  yml: '#85c1e9', yaml: '#85c1e9', md: '#a9dc76', html: '#e87d3e',
  css: '#a9dc76', txt: '#aaa',
}

function FileIcon({ type }) {
  return <span className="text-sm">{ICON_MAP[type] || '📄'}</span>
}

function buildTree(files) {
  const tree = {}
  for (const f of files) {
    const parts = f.path.split('/')
    let node = tree
    for (let i = 0; i < parts.length - 1; i++) {
      if (!node[parts[i]]) node[parts[i]] = { __dir: true, __children: {} }
      node = node[parts[i]].__children
    }
    node[parts[parts.length - 1]] = { ...f, __dir: false }
  }
  return tree
}

function TreeNode({ name, node, depth = 0, onSelect, selected }) {
  const [open, setOpen] = useState(depth < 2)
  const indent = depth * 14

  if (node.__dir) {
    return (
      <div>
        <button
          onClick={() => setOpen(!open)}
          style={{ paddingLeft: indent }}
          className="flex items-center gap-1.5 w-full text-left py-0.5 px-2 hover:bg-white/5 text-gray-400 text-xs rounded"
        >
          <span>{open ? '▾' : '▸'}</span>
          <span>📁</span>
          <span className="font-medium">{name}</span>
        </button>
        {open && (
          <div>
            {Object.entries(node.__children || {}).map(([k, v]) => (
              <TreeNode key={k} name={k} node={v} depth={depth + 1} onSelect={onSelect} selected={selected} />
            ))}
          </div>
        )}
      </div>
    )
  }

  const ext = name.split('.').pop()
  const color = EXT_COLORS[ext] || '#aaa'
  const isSelected = selected === node.path

  return (
    <button
      onClick={() => onSelect(node)}
      style={{ paddingLeft: indent + 14 }}
      className={`flex items-center gap-1.5 w-full text-left py-0.5 px-2 rounded text-xs transition-colors ${
        isSelected ? 'bg-blue-600/30 text-blue-300' : 'hover:bg-white/5 text-gray-400'
      }`}
    >
      <FileIcon type={node.type} />
      <span style={{ color }}>{name}</span>
      <span className="ml-auto text-gray-600 text-[10px]">
        {node.size ? `${(node.size / 1024).toFixed(1)}k` : ''}
      </span>
    </button>
  )
}

export default function FileExplorer({ events, projectId }) {
  const [files, setFiles] = useState([])
  const [selectedFile, setSelectedFile] = useState(null)
  const [fileContent, setFileContent] = useState('')
  const [loadingContent, setLoadingContent] = useState(false)

  // Accumulate file_created events
  useEffect(() => {
    for (const e of events) {
      if (e.type === 'file_created' && e.data?.path) {
        setFiles(prev => {
          const exists = prev.find(f => f.path === e.data.path)
          if (exists) return prev
          return [...prev, {
            path: e.data.path,
            agent: e.data.agent,
            size: e.data.size || 0,
            type: e.data.type || 'text',
          }]
        })
      }
    }
  }, [events])

  const handleSelect = async (file) => {
    setSelectedFile(file.path)
    setLoadingContent(true)
    try {
      const content = await getProjectFile(projectId, file.path)
      setFileContent(content)
    } catch {
      setFileContent('// Could not load file content')
    } finally {
      setLoadingContent(false)
    }
  }

  const tree = buildTree(files)

  return (
    <div className="h-full flex flex-col">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-xs font-semibold text-gray-500 uppercase tracking-widest">
          Generated Files
        </h2>
        <span className="text-xs text-gray-600 bg-gray-800 px-2 py-0.5 rounded-full">
          {files.length} files
        </span>
      </div>

      {files.length === 0 ? (
        <p className="text-gray-600 text-xs">Files appear here as agents generate them.</p>
      ) : (
        <div className="flex flex-col gap-2 h-full">
          {/* File tree */}
          <div className="overflow-y-auto flex-shrink-0" style={{ maxHeight: selectedFile ? '45%' : '100%' }}>
            {Object.entries(tree).map(([k, v]) => (
              <TreeNode key={k} name={k} node={v} depth={0} onSelect={handleSelect} selected={selectedFile} />
            ))}
          </div>

          {/* Code preview */}
          {selectedFile && (
            <div className="flex-1 border border-gray-800 rounded-lg overflow-hidden min-h-0">
              <div className="flex items-center gap-2 px-3 py-1.5 bg-gray-900 border-b border-gray-800">
                <span className="text-xs text-gray-400 font-mono truncate">{selectedFile}</span>
                <button
                  onClick={() => setSelectedFile(null)}
                  className="ml-auto text-gray-600 hover:text-gray-400 text-xs"
                >✕</button>
              </div>
              {loadingContent ? (
                <div className="p-3 text-xs text-gray-500 animate-pulse">Loading...</div>
              ) : (
                <pre className="p-3 text-xs text-gray-300 font-mono overflow-auto h-full leading-relaxed">
                  <code>{fileContent}</code>
                </pre>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
