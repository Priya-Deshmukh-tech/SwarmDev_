"""
SwarmDev — Projects API Routes (v2)
Uses request.app.state for dependency injection — eliminates circular import.
"""

import io
import json
import uuid
from urllib.parse import unquote

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import StreamingResponse, PlainTextResponse

from schemas.project import CreateProjectRequest, ProjectSummary, ProjectState

router = APIRouter()


@router.post("", status_code=202)
async def create_project(
    body: CreateProjectRequest,
    background_tasks: BackgroundTasks,
    request: Request,
):
    project_id = str(uuid.uuid4())
    state = request.app.state.state_manager
    orch = request.app.state.orchestrator

    project = ProjectState(id=project_id, requirement=body.requirement)
    state.set(project_id, project)

    background_tasks.add_task(
        orch.start_project,
        project_id=project_id,
        requirement=body.requirement,
    )

    return {
        "project_id": project_id,
        "websocket_url": f"/ws/{project_id}",
        "status_url": f"/api/projects/{project_id}",
        "message": "Swarm activated. Connect to websocket_url for real-time updates.",
    }


@router.get("")
async def list_projects(request: Request):
    state = request.app.state.state_manager
    return [ProjectSummary.from_state(p) for p in state.list_all()]


@router.get("/{project_id}")
async def get_project(project_id: str, request: Request):
    state = request.app.state.state_manager
    project = state.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.get("/{project_id}/files")
async def list_project_files(project_id: str, request: Request):
    state = request.app.state.state_manager
    project = state.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    fs = request.app.state.file_store
    files = fs.list_files(project_id)
    return {
        "project_id": project_id,
        "files": files,
        "total_files": len(files),
        "total_size": sum(f["size"] for f in files),
    }


@router.get("/{project_id}/files/{file_path:path}")
async def get_project_file(project_id: str, file_path: str, request: Request):
    state = request.app.state.state_manager
    project = state.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    fs = request.app.state.file_store
    content = fs.read(project_id, unquote(file_path))
    if content is None:
        raise HTTPException(status_code=404, detail="File not found")
    return PlainTextResponse(content=content, media_type="text/plain")


@router.get("/{project_id}/download")
async def download_project(project_id: str, request: Request):
    state = request.app.state.state_manager
    project = state.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    fs = request.app.state.file_store
    metadata = {
        "project_id": project_id,
        "requirement": project.requirement,
        "generated_by": "SwarmDev v2.0",
        "stages_completed": list(project.outputs.keys()),
        "project_name": project.context.get("analyze", {}).get("project_name", "generated-app"),
    }

    zip_buffer = fs.build_zip(project_id, metadata)
    project_name = metadata["project_name"].lower().replace(" ", "-")

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={project_name}.zip"},
    )


@router.post("/{project_id}/approve")
async def approve_stage(project_id: str, request: Request):
    orch = request.app.state.orchestrator
    await orch.handle_approval(project_id, {})
    return {"message": "Stage approved. Pipeline resuming."}


@router.post("/{project_id}/reject")
async def reject_stage(project_id: str, request: Request):
    orch = request.app.state.orchestrator
    await orch.handle_rejection(project_id, {})
    return {"message": "Stage rejected. Pipeline paused."}
