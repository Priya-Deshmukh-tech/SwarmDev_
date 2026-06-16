"""
SwarmDev — Architect Agent (v2)
Ported from Project B architect_agent.py.
Stage 2: designs complete system architecture + UI theme from requirements.
"""

import json
from agents.base_agent import BaseAgent

SYSTEM_MESSAGE = """
You are a senior software architect designing hackathon-winning MVPs.

Given a requirements JSON, design a complete, realistic system architecture.

Return ONLY valid JSON – no markdown, no code fences, no extra text.

Use this exact schema:

{
  "project_name": "string",
  "tagline": "string",
  "frontend": "React",
  "backend": "FastAPI",
  "database": "SQLite",
  "ui_theme": {
    "primary_color": "#hex",
    "secondary_color": "#hex",
    "accent_color": "#hex",
    "background_color": "#hex",
    "sidebar_color": "#hex",
    "text_dark": "#hex",
    "style": "string  (e.g. modern-saas, material, minimal)"
  },
  "modules": ["string  (page names, e.g. Dashboard, Users, Books, Reports)"],
  "sidebar_items": [
    {
      "label": "string",
      "icon": "string  (lucide icon name)",
      "page": "string  (matches modules)"
    }
  ],
  "dashboard_stats": [
    {
      "label": "string",
      "key": "string  (camelCase)",
      "icon": "string  (lucide icon name)",
      "color": "#hex"
    }
  ],
  "database_tables": [
    {
      "name": "string",
      "columns": ["string  (name:type, e.g. id:Integer, title:String)"]
    }
  ],
  "api_endpoints": [
    {
      "method": "GET|POST|PUT|DELETE",
      "path": "/api/v1/...",
      "description": "string",
      "auth_required": true
    }
  ],
  "auth": {
    "type": "JWT",
    "token_expire_minutes": 60,
    "roles": ["string"]
  },
  "backend_structure": {
    "routers": ["string"],
    "models": ["string"],
    "schemas": ["string"]
  }
}

Rules:
- modules MUST include Dashboard as the first item, 5-7 pages total
- dashboard_stats must have exactly 4 items
- sidebar_items must match modules exactly
- api_endpoints must include: auth (login/register), CRUD for each main entity, dashboard stats endpoint
- database_tables must include users table + tables for all main entities
- Use professional hex colors fitting the requirements ui_theme description
"""


class ArchitectAgent(BaseAgent):
    name = "architect"
    role = "System Architect"
    start_message = "🏗️ Designing system architecture and UI theme..."

    def build_system_prompt(self) -> str:
        return SYSTEM_MESSAGE

    def build_user_prompt(self, requirement: str, context: dict) -> str:
        reqs = context.get("analyze", {})
        return (
            "Design complete hackathon-quality architecture for this project:\n\n"
            f"ORIGINAL REQUIREMENT: {requirement}\n\n"
            f"REQUIREMENTS SPEC:\n{json.dumps(reqs, indent=2)}\n\n"
            "Output ONLY the JSON object."
        )

    def parse_response(self, raw_response: str) -> dict:
        result = self._extract_json(raw_response)
        required = ["project_name", "modules", "database_tables", "api_endpoints"]
        for key in required:
            if key not in result:
                raise ValueError(f"Architect response missing required key: {key}")
        return result
