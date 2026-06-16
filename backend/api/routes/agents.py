"""Agents API — list agent definitions and current status."""
from fastapi import APIRouter
router = APIRouter()

AGENT_DEFINITIONS = [
    {"id": "analyst",      "name": "Analyst",      "role": "Requirements Engineering"},
    {"id": "architect",    "name": "Architect",     "role": "System Design"},
    {"id": "frontend_dev", "name": "Frontend Dev",  "role": "UI Generation"},
    {"id": "backend_dev",  "name": "Backend Dev",   "role": "API Generation"},
    {"id": "qa_tester",    "name": "QA Tester",     "role": "Test Suite"},
    {"id": "debugger",     "name": "Debugger",      "role": "Failure Analysis"},
    {"id": "devops",       "name": "DevOps",        "role": "Deployment"},
    {"id": "doc_writer",   "name": "Doc Writer",    "role": "Documentation"},
]

@router.get("")
async def list_agents():
    return AGENT_DEFINITIONS
