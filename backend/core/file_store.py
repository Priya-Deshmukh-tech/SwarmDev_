"""
SwarmDev — File Store Service (Phase 1 fix)

Changes:
- base_dir is resolved to an absolute path at construction time so that CWD
  changes (e.g. uvicorn reloading from a different working directory) never
  silently redirect writes to a different location.
- No functional changes to write/read/build_zip logic.
"""

import io
import json
import os
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional


class FileStore:
    def __init__(self, base_dir: str = "generated"):
        # Always store as an absolute path so writes are stable regardless of CWD
        self.base_dir = str(Path(base_dir).resolve())
        os.makedirs(self.base_dir, exist_ok=True)
        # { project_id: [ {path, agent, size, created_at} ] }
        self._index: dict[str, list[dict]] = {}

    def _project_dir(self, project_id: str) -> str:
        d = os.path.join(self.base_dir, project_id)
        os.makedirs(d, exist_ok=True)
        return d

    def write(self, project_id: str, rel_path: str, content: str, agent: str) -> dict:
        """Write a file to disk and update the index. Returns file metadata."""
        project_dir = self._project_dir(project_id)
        full_path = os.path.join(project_dir, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)

        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)

        entry = {
            "path": rel_path,
            "agent": agent,
            "size": len(content),
            "created_at": datetime.utcnow().isoformat(),
        }

        if project_id not in self._index:
            self._index[project_id] = []
        self._index[project_id].append(entry)
        return entry

    def write_many(self, project_id: str, files: list[dict], agent: str) -> list[dict]:
        """Write multiple {path, content} files. Returns list of metadata."""
        results = []
        for f in files:
            entry = self.write(project_id, f["path"], f.get("content", ""), agent)
            results.append(entry)
        return results

    def list_files(self, project_id: str) -> list[dict]:
        return self._index.get(project_id, [])

    def read(self, project_id: str, rel_path: str) -> Optional[str]:
        full_path = os.path.join(self._project_dir(project_id), rel_path)
        if not os.path.exists(full_path):
            return None
        with open(full_path, "r", encoding="utf-8") as f:
            return f.read()

    def build_zip(self, project_id: str, metadata: dict) -> io.BytesIO:
        """Stream all project files into a ZIP buffer."""
        buf = io.BytesIO()
        project_dir = os.path.join(self.base_dir, project_id)
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            if os.path.exists(project_dir):
                for root, _, files in os.walk(project_dir):
                    for fname in files:
                        full = os.path.join(root, fname)
                        arcname = os.path.relpath(full, project_dir)
                        zf.write(full, arcname)
            zf.writestr("swarmdev-metadata.json", json.dumps(metadata, indent=2))
        buf.seek(0)
        return buf

    def total_size(self, project_id: str) -> int:
        return sum(f["size"] for f in self._index.get(project_id, []))
