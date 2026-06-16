"""
SwarmDev — State Manager (Phase 1 fix)

Changes:
- snapshot(project_id): returns a serialisable dict of the current agent
  lifecycle tracking so reconnecting WebSocket clients can rebuild UI state.
- Agent lifecycle tracking: set_agent_status / get_agent_statuses store the
  per-agent {status, started_at, completed_at} keyed by agent name.
  The orchestrator calls these; the snapshot endpoint exposes them.
"""

from datetime import datetime, timezone
from schemas.project import ProjectState


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class StateManager:
    def __init__(self):
        self._store: dict[str, ProjectState] = {}
        # agent_name → {status, started_at, completed_at}
        self._agent_status: dict[str, dict[str, dict]] = {}

    def set(self, project_id: str, project: ProjectState):
        self._store[project_id] = project

    def get(self, project_id: str) -> ProjectState | None:
        return self._store.get(project_id)

    def list_all(self) -> list[ProjectState]:
        return list(self._store.values())

    def delete(self, project_id: str):
        self._store.pop(project_id, None)
        self._agent_status.pop(project_id, None)

    # ------------------------------------------------------------------
    # Agent lifecycle tracking
    # ------------------------------------------------------------------

    def set_agent_status(
        self,
        project_id: str,
        agent_name: str,
        status: str,          # "running" | "complete" | "failed"
        extra: dict | None = None,
    ) -> None:
        bucket = self._agent_status.setdefault(project_id, {})
        entry = bucket.setdefault(agent_name, {})
        entry["status"] = status
        if status == "running":
            entry["started_at"] = _utcnow()
            entry.pop("completed_at", None)
        elif status in ("complete", "failed"):
            entry["completed_at"] = _utcnow()
        if extra:
            entry.update(extra)

    def get_agent_statuses(self, project_id: str) -> dict[str, dict]:
        return dict(self._agent_status.get(project_id, {}))

    # ------------------------------------------------------------------
    # Snapshot — sent to reconnecting clients via WS "state_snapshot" event
    # ------------------------------------------------------------------

    def snapshot(self, project_id: str) -> dict | None:
        project = self.get(project_id)
        if not project:
            return None
        return {
            "project_id": project_id,
            "status": project.status.value,
            "current_stage": project.current_stage.value if project.current_stage else None,
            "agent_statuses": self.get_agent_statuses(project_id),
            "outputs_keys": list(project.outputs.keys()),
            "pipeline": [s.value for s in project.pipeline],
        }
