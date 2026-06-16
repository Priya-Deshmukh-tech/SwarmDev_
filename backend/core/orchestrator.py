"""
SwarmDev — Master Orchestrator (Phase 1 fix)

Changes vs original:
1. Agent lifecycle calls into StateManager (set_agent_status) so every
   state transition is recorded and available for reconnecting clients.
2. "agent_status" event emitted alongside agent_start / agent_complete /
   agent_error — the frontend can rely on a single canonical event type
   for status reconstruction after reconnect.
3. "state_snapshot" sent immediately on new WS connection (via
   send_snapshot helper called from main.py websocket handler) so
   reconnecting clients see current state without polling.
4. _broadcast errors are caught individually and logged; they no longer
   propagate into agent exception handlers (which would hide real errors).
5. Pipeline failure sets project.status = FAILED before broadcasting so
   any racing broadcast sees the correct final state.
6. Retry sleep uses asyncio.sleep so it doesn't block the event loop.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Optional

from agents.analyst import AnalystAgent
from agents.architect import ArchitectAgent
from agents.frontend_dev import FrontendDevAgent
from agents.remaining_agents import (
    BackendDevAgent, QATesterAgent, DebuggerAgent, DevOpsAgent, DocWriterAgent
)
from core.websocket_manager import WebSocketManager
from core.state_manager import StateManager
from core.file_store import FileStore
from schemas.project import ProjectState, ProjectStatus, PipelineStage

logger = logging.getLogger(__name__)

AGENT_TIMEOUT = 180  # seconds per agent (outer orchestrator limit)

DEFAULT_PIPELINE = [
    PipelineStage.ANALYZE,
    PipelineStage.ARCHITECT,
    PipelineStage.FRONTEND,
    PipelineStage.BACKEND,
    PipelineStage.TEST,
    PipelineStage.DEBUG,
    PipelineStage.DEPLOY,
    PipelineStage.DOCUMENT,
]

STAGE_WEIGHTS = {
    PipelineStage.ANALYZE:   5,
    PipelineStage.ARCHITECT: 15,
    PipelineStage.FRONTEND:  30,
    PipelineStage.BACKEND:   30,
    PipelineStage.TEST:       5,
    PipelineStage.DEBUG:      5,
    PipelineStage.DEPLOY:     5,
    PipelineStage.DOCUMENT:   5,
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class Orchestrator:
    def __init__(
        self,
        websocket_manager: WebSocketManager,
        state_manager: StateManager,
        file_store: FileStore,
    ):
        self.ws = websocket_manager
        self.state = state_manager
        self.files = file_store
        self.max_retries = 3

        self.agents = {
            PipelineStage.ANALYZE:   AnalystAgent(),
            PipelineStage.ARCHITECT: ArchitectAgent(),
            PipelineStage.FRONTEND:  FrontendDevAgent(),
            PipelineStage.BACKEND:   BackendDevAgent(),
            PipelineStage.TEST:      QATesterAgent(),
            PipelineStage.DEBUG:     DebuggerAgent(),
            PipelineStage.DEPLOY:    DevOpsAgent(),
            PipelineStage.DOCUMENT:  DocWriterAgent(),
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def start_project(self, project_id: str, requirement: str) -> None:
        project = self.state.get(project_id)
        if not project:
            project = ProjectState(id=project_id, requirement=requirement)
            self.state.set(project_id, project)

        project.status = ProjectStatus.RUNNING
        project.pipeline = DEFAULT_PIPELINE.copy()

        await self._broadcast(project_id, "status", {
            "message": f"🚀 SwarmDev activated — building: '{requirement}'",
            "agent": "orchestrator",
            "stage": "init",
        })

        await self._run_pipeline(project)

    async def send_snapshot(self, project_id: str, websocket) -> None:
        """
        Send a state_snapshot directly to a single websocket.
        Called from the WS endpoint on every new connection so reconnecting
        clients can immediately rebuild their UI without waiting for the
        next agent event.
        """
        snapshot = self.state.snapshot(project_id)
        if snapshot:
            try:
                await websocket.send_json({
                    "type": "state_snapshot",
                    "data": snapshot,
                    "timestamp": _utcnow(),
                })
            except Exception as exc:
                logger.warning("send_snapshot failed for %s: %s", project_id, exc)

    async def handle_approval(self, session_id: str, data: dict) -> None:
        project = self.state.get(session_id)
        if project:
            project.awaiting_approval = False
            project.approval_granted = True

    async def handle_rejection(self, session_id: str, data: dict) -> None:
        project = self.state.get(session_id)
        if project:
            project.awaiting_approval = False
            project.approval_granted = False

    # ------------------------------------------------------------------
    # Pipeline execution
    # ------------------------------------------------------------------

    async def _run_pipeline(self, project: ProjectState) -> None:
        completed_weight = 0
        total_weight = sum(STAGE_WEIGHTS.values())

        for stage in list(project.pipeline):
            project.current_stage = stage
            agent = self.agents[stage]

            # --- Record + broadcast: agent is starting ---
            self.state.set_agent_status(project.id, agent.name, "running")
            await self._broadcast(project.id, "agent_start", {
                "agent": agent.name,
                "role": agent.role,
                "stage": stage.value,
                "message": agent.start_message,
            })
            # Canonical status event (used by frontend for catch-up)
            await self._broadcast(project.id, "agent_status", {
                "agent": agent.name,
                "stage": stage.value,
                "status": "running",
            })
            await self._broadcast(project.id, "progress", {
                "stage": stage.value,
                "percent": int((completed_weight / total_weight) * 100),
                "message": agent.start_message,
            })

            success = False
            last_error = None

            for attempt in range(self.max_retries):
                try:
                    await self._broadcast(project.id, "agent_log", {
                        "agent": agent.name,
                        "message": f"Attempt {attempt + 1}/{self.max_retries}...",
                    })

                    result = await asyncio.wait_for(
                        agent.run(
                            requirement=project.requirement,
                            context=project.context,
                            project_id=project.id,
                        ),
                        timeout=AGENT_TIMEOUT,
                    )

                    # Post-process: inject project name into frontend files
                    if stage == PipelineStage.FRONTEND:
                        project_name = project.context.get("analyze", {}).get("project_name", "App")
                        if hasattr(agent, "inject_static_files"):
                            result = agent.inject_static_files(result, project_name)

                    project.context[stage.value] = result
                    project.outputs[stage.value] = result

                    # Persist files to disk + emit file_created events
                    await self._store_and_broadcast_files(project, stage, result, agent.name)

                    completed_weight += STAGE_WEIGHTS.get(stage, 5)

                    # --- Record + broadcast: agent complete ---
                    self.state.set_agent_status(project.id, agent.name, "complete")
                    await self._broadcast(project.id, "agent_complete", {
                        "agent": agent.name,
                        "stage": stage.value,
                        "output_preview": self._preview(result),
                        "files_count": len(result.get("files", [])) if isinstance(result, dict) else 0,
                    })
                    await self._broadcast(project.id, "agent_status", {
                        "agent": agent.name,
                        "stage": stage.value,
                        "status": "complete",
                    })
                    await self._broadcast(project.id, "progress", {
                        "stage": stage.value,
                        "percent": int((completed_weight / total_weight) * 100),
                        "message": f"✅ {agent.role} complete",
                    })

                    success = True
                    break

                except asyncio.TimeoutError:
                    last_error = f"Timeout after {AGENT_TIMEOUT}s"
                    self.state.set_agent_status(
                        project.id, agent.name, "failed", {"error": last_error}
                    )
                    await self._broadcast(project.id, "agent_error", {
                        "agent": agent.name,
                        "stage": stage.value,
                        "error": last_error,
                        "retry": attempt + 1 < self.max_retries,
                    })
                    await self._broadcast(project.id, "agent_status", {
                        "agent": agent.name,
                        "stage": stage.value,
                        "status": "failed",
                        "error": last_error,
                    })

                except Exception as e:
                    last_error = str(e)
                    logger.exception("Agent %s failed (attempt %d): %s", agent.name, attempt + 1, e)
                    self.state.set_agent_status(
                        project.id, agent.name, "failed", {"error": last_error}
                    )
                    await self._broadcast(project.id, "agent_error", {
                        "agent": agent.name,
                        "stage": stage.value,
                        "error": last_error,
                        "retry": attempt + 1 < self.max_retries,
                    })
                    await self._broadcast(project.id, "agent_status", {
                        "agent": agent.name,
                        "stage": stage.value,
                        "status": "failed",
                        "error": last_error,
                    })
                    if attempt + 1 < self.max_retries:
                        await asyncio.sleep(2 ** attempt)

            if not success:
                await self._handle_pipeline_failure(project, stage, last_error)
                return

            # Skip debug stage when QA reports all tests passed
            if stage == PipelineStage.TEST:
                qa = project.context.get(PipelineStage.TEST.value, {})
                if qa.get("all_passed", False):
                    project.pipeline = [s for s in project.pipeline if s != PipelineStage.DEBUG]
                    await self._broadcast(project.id, "status", {
                        "message": "✅ All tests passed — skipping debugger",
                        "agent": "orchestrator",
                    })

        # ---- Pipeline complete ----
        project.status = ProjectStatus.COMPLETE
        project_name = project.context.get("analyze", {}).get("project_name", "generated-app")

        await self._broadcast(project.id, "pipeline_complete", {
            "message": "🎉 Project generated successfully!",
            "project_name": project_name,
            "download_url": f"/api/projects/{project.id}/download",
            "files_count": len(self.files.list_files(project.id)),
            "total_size": self.files.total_size(project.id),
        })

    # ------------------------------------------------------------------
    # File persistence + broadcast
    # ------------------------------------------------------------------

    async def _store_and_broadcast_files(
        self, project: ProjectState, stage: PipelineStage, result: dict, agent_name: str
    ) -> None:
        if not isinstance(result, dict):
            return

        files = result.get("files", [])
        if not files:
            # For analyst/architect/QA — store JSON artifacts
            fname_map = {
                PipelineStage.ANALYZE:   "requirements.json",
                PipelineStage.ARCHITECT: "blueprint.json",
                PipelineStage.TEST:      "qa_report.json",
            }
            fname = fname_map.get(stage)
            if fname:
                entry = self.files.write(
                    project.id, fname, json.dumps(result, indent=2), agent_name
                )
                await self._broadcast(project.id, "file_created", {
                    "path": fname,
                    "agent": agent_name,
                    "size": entry["size"],
                    "type": "json",
                })
            return

        for f in files:
            path = f.get("path", "")
            content = f.get("content", "")
            if not path or not content:
                continue

            if stage == PipelineStage.FRONTEND:
                rel = f"frontend/{path}"
            elif stage == PipelineStage.BACKEND:
                rel = f"backend/{path}"
            elif stage == PipelineStage.DEPLOY:
                rel = f"deployment/{path}"
            elif stage == PipelineStage.DOCUMENT:
                rel = path
            else:
                rel = path

            entry = await asyncio.to_thread(
                self.files.write, project.id, rel, content, agent_name
            )

            await self._broadcast(project.id, "file_created", {
                "path": rel,
                "agent": agent_name,
                "size": entry["size"],
                "type": self._file_type(path),
            })

            await self._broadcast(project.id, "agent_log", {
                "agent": agent_name,
                "message": f"  ✓ {rel} ({entry['size']:,} chars)",
            })

    # ------------------------------------------------------------------
    # Failure handling
    # ------------------------------------------------------------------

    async def _handle_pipeline_failure(
        self, project: ProjectState, failed_stage: PipelineStage, error: Optional[str]
    ) -> None:
        # Set status BEFORE broadcasting so any racing read sees FAILED
        project.status = ProjectStatus.FAILED
        project.error = error
        try:
            await self._broadcast(project.id, "pipeline_failed", {
                "stage": failed_stage.value,
                "error": error,
                "message": f"Pipeline failed at {failed_stage.value}",
                "partial_outputs": list(project.outputs.keys()),
                "download_url": f"/api/projects/{project.id}/download",
            })
        except Exception as exc:
            logger.error("Failed to broadcast pipeline_failed for %s: %s", project.id, exc)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _file_type(self, path: str) -> str:
        ext = path.rsplit(".", 1)[-1].lower() if "." in path else "text"
        mapping = {
            "jsx": "react", "js": "javascript", "ts": "typescript",
            "py": "python", "json": "json", "yml": "yaml", "yaml": "yaml",
            "md": "markdown", "html": "html", "css": "css",
            "dockerfile": "docker", "txt": "text",
        }
        return mapping.get(ext, "text")

    async def _broadcast(self, project_id: str, event_type: str, data: dict) -> None:
        """
        Best-effort broadcast — errors are logged but never re-raised so
        a broken WebSocket connection cannot corrupt the agent pipeline.
        """
        try:
            await self.ws.broadcast(project_id, {
                "type": event_type,
                "data": data,
                "timestamp": _utcnow(),
            })
        except Exception as exc:
            logger.warning("broadcast(%s, %s) failed: %s", project_id, event_type, exc)

    def _preview(self, result: dict) -> str:
        if isinstance(result, dict):
            files = result.get("files", [])
            if files:
                return f"{len(files)} files: {', '.join(f['path'] for f in files[:3])}"
            keys = list(result.keys())[:4]
            return f"Keys: {keys}"
        return str(result)[:100]
