"""
SwarmDev Backend — FastAPI Application Entry Point (Phase 1 fix)

Reload-trigger fix
──────────────────
Root cause: uvicorn --reload watches every file under backend/ via watchfiles.
Generated projects were written to backend/generated/ (GENERATED_DIR=generated
was relative to CWD = backend/).  Each .py file the BackendDevAgent wrote
triggered an immediate reload, killing the in-flight orchestration and
disconnecting all WebSockets.

Fix — three-layer defence:

1. GENERATED_DIR in .env is now "../generated" so output lands at
   <repo_root>/generated/ — completely outside the backend/ tree that
   uvicorn watches.  Primary fix; works with `uvicorn main:app --reload`.

2. GENERATED_DIR is resolved to an absolute path at startup (relative to
   this file's parent-parent, i.e. the repo root) so the path is correct
   regardless of the developer's CWD when starting uvicorn.

3. `python main.py` (programmatic entry-point) passes reload_excludes to
   uvicorn.run() as a belt-and-suspenders guard in case GENERATED_DIR is
   ever pointed back inside backend/.

Dev command (unchanged):
  cd backend && uvicorn main:app --reload --port 8001
  — safe because GENERATED_DIR now resolves outside backend/.

If you must keep GENERATED_DIR inside backend/ for any reason, use:
  uvicorn main:app --reload --reload-exclude "generated/*" --port 8001
"""

import os
from pathlib import Path
from contextlib import asynccontextmanager
from dotenv import load_dotenv

# Load root .env FIRST — before any other imports that read os.getenv
_ROOT_ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_ROOT_ENV, override=False)

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from api.routes import projects, agents, sessions
from core.orchestrator import Orchestrator
from core.websocket_manager import WebSocketManager
from core.state_manager import StateManager
from core.file_store import FileStore

# ── Resolve GENERATED_DIR to an absolute path ──────────────────────────────
# Relative paths are resolved from the repo root (where .env lives), NOT
# from the process CWD.  "../generated" in .env → <repo_root>/generated/.
_REPO_ROOT = Path(__file__).resolve().parent.parent
_RAW_GENERATED = os.getenv("GENERATED_DIR", "../generated")
_GENERATED_DIR: Path = (
    Path(_RAW_GENERATED)
    if Path(_RAW_GENERATED).is_absolute()
    else (_REPO_ROOT / _RAW_GENERATED).resolve()
)
_GENERATED_DIR.mkdir(parents=True, exist_ok=True)

# Sanity check: warn loudly if generated dir is inside backend/
_BACKEND_DIR = Path(__file__).resolve().parent
try:
    _GENERATED_DIR.relative_to(_BACKEND_DIR)
    # If no ValueError was raised, generated is inside backend/ — dangerous
    import warnings
    warnings.warn(
        f"\n⚠️  GENERATED_DIR ({_GENERATED_DIR}) is INSIDE the backend directory.\n"
        "    uvicorn --reload will watch generated Python files and restart on every write.\n"
        "    Set GENERATED_DIR=../generated in your .env to fix this.",
        RuntimeWarning,
        stacklevel=1,
    )
except ValueError:
    pass  # Good — generated dir is outside backend/


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.state_manager = StateManager()
    app.state.file_store = FileStore(base_dir=str(_GENERATED_DIR))
    app.state.websocket_manager = WebSocketManager()
    app.state.orchestrator = Orchestrator(
        websocket_manager=app.state.websocket_manager,
        state_manager=app.state.state_manager,
        file_store=app.state.file_store,
    )

    github_ok = bool(
        os.getenv("GITHUB_TOKEN")
        and os.getenv("GITHUB_TOKEN") != "your_github_personal_access_token_here"
    )
    openai_ok = bool(os.getenv("OPENAI_API_KEY"))
    print("🚀 SwarmDev starting...")
    print(f"   Root .env     : {_ROOT_ENV} ({'found' if _ROOT_ENV.exists() else 'MISSING'})")
    print(f"   Generated dir : {_GENERATED_DIR}")
    _inside = True
    try:
        _GENERATED_DIR.relative_to(_BACKEND_DIR)
    except ValueError:
        _inside = False
    print(f"   Reload-safe   : {'✅ outside backend/' if not _inside else '⚠️  INSIDE backend/ — reload risk!'}")
    print(f"   GITHUB_TOKEN  : {'✅' if github_ok else '❌ not set'}")
    print(f"   OPENAI_API_KEY: {'✅' if openai_ok else '(not set)'}")
    print(f"   LLM_MODEL     : {os.getenv('LLM_MODEL', 'gpt-4o-mini')}")
    if not github_ok and not openai_ok:
        print("   ⚠️  WARNING: No LLM key configured. Agents will fail.")
    yield
    print("🛑 SwarmDev shutting down...")


app = FastAPI(
    title="SwarmDev API",
    description="Autonomous AI Development Team — Agent Swarm Orchestration",
    version="2.0.0",
    lifespan=lifespan,
)

cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router, prefix="/api/projects", tags=["Projects"])
app.include_router(agents.router,   prefix="/api/agents",   tags=["Agents"])
app.include_router(sessions.router, prefix="/api/sessions", tags=["Sessions"])


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "swarmdev-api",
        "generated_dir": str(_GENERATED_DIR),
    }


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    ws_manager   = app.state.websocket_manager
    orchestrator = app.state.orchestrator
    await ws_manager.connect(session_id, websocket)
    # Send current pipeline state immediately so reconnecting clients
    # can rebuild their UI without waiting for the next agent event.
    await orchestrator.send_snapshot(session_id, websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "approve":
                await orchestrator.handle_approval(session_id, data)
            elif data.get("type") == "reject":
                await orchestrator.handle_rejection(session_id, data)
            elif data.get("type") == "ping":
                await websocket.send_json({"type": "pong", "timestamp": data.get("timestamp")})
    except WebSocketDisconnect:
        ws_manager.disconnect(session_id, websocket)
    except Exception:
        ws_manager.disconnect(session_id, websocket)


# ── Programmatic entry-point ───────────────────────────────────────────────
# `python main.py` — passes reload_excludes as belt-and-suspenders even if
# GENERATED_DIR ends up inside backend/ for some reason.
if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8001"))
    host = os.getenv("HOST", "0.0.0.0")

    # Exclude the absolute generated dir AND common relative fallbacks
    reload_excludes = [
        str(_GENERATED_DIR),          # absolute path (primary)
        str(_GENERATED_DIR / "**"),   # all subdirectories
        "*/generated/*",              # relative wildcard fallback
        "generated",                  # if someone sets GENERATED_DIR=generated
    ]

    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=True,
        reload_excludes=reload_excludes,
        log_level="info",
    )
