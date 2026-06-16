"""
SwarmDev — Pydantic Schemas

All data models for projects, agents, pipeline state.
"""

from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class PipelineStage(str, Enum):
    ANALYZE = "analyze"
    ARCHITECT = "architect"
    FRONTEND = "frontend"
    BACKEND = "backend"
    TEST = "test"
    DEBUG = "debug"
    DEPLOY = "deploy"
    DOCUMENT = "document"


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    WAITING_APPROVAL = "waiting_approval"


class ProjectStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETE = "complete"
    FAILED = "failed"


class ProjectState(BaseModel):
    """Full state of a running project — lives in memory during execution."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    requirement: str
    status: ProjectStatus = ProjectStatus.PENDING
    pipeline: list[PipelineStage] = []
    current_stage: Optional[PipelineStage] = None
    context: dict[str, Any] = {}   # Accumulated agent outputs
    outputs: dict[str, Any] = {}   # Same as context, kept for clarity
    awaiting_approval: bool = False
    approval_granted: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    error: Optional[str] = None


class CreateProjectRequest(BaseModel):
    requirement: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        example="Build a task management web app with user authentication and due dates",
    )
    options: Optional[dict] = Field(default={}, description="Optional overrides")


class ProjectSummary(BaseModel):
    id: str
    requirement: str
    status: ProjectStatus
    current_stage: Optional[PipelineStage]
    created_at: datetime
    progress_percent: int = 0

    @classmethod
    def from_state(cls, state: ProjectState) -> "ProjectSummary":
        stage_order = list(PipelineStage)
        if state.current_stage and state.current_stage in stage_order:
            idx = stage_order.index(state.current_stage)
            progress = int((idx / len(stage_order)) * 100)
        else:
            progress = 100 if state.status == ProjectStatus.COMPLETE else 0

        return cls(
            id=state.id,
            requirement=state.requirement,
            status=state.status,
            current_stage=state.current_stage,
            created_at=state.created_at,
            progress_percent=progress,
        )


class WebSocketMessage(BaseModel):
    """Standard message format for all WebSocket events."""
    type: str   # agent_start | agent_complete | agent_error | status | approval_needed | pipeline_complete
    data: dict
    timestamp: str
    session_id: Optional[str] = None
