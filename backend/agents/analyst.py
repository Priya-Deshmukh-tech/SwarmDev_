"""
SwarmDev — Analyst Agent (v2)
Ported from Project B analyst_agent.py — uses real LLM prompt.
Stage 1: converts raw idea into structured requirements JSON.
"""

from agents.base_agent import BaseAgent

SYSTEM_MESSAGE = """
You are a senior software business analyst specializing in hackathon-quality MVPs.

Given a project idea you must extract structured requirements that will guide
a team to build a COMPLETE, impressive product — not a skeleton.

Return ONLY valid JSON – no markdown, no code fences, no extra text.

Use this exact schema:

{
  "project_name": "string  (short, clean, Title Case)",
  "tagline": "string  (one-sentence value proposition)",
  "target_users": ["string"],
  "core_features": [
    {
      "name": "string",
      "description": "string  (what it does, why it matters)",
      "priority": "must-have | nice-to-have"
    }
  ],
  "functional_requirements": ["string  (specific, actionable)"],
  "non_functional_requirements": ["string"],
  "ui_theme": "string  (describe the visual theme: colors, style, mood)",
  "dashboard_metrics": ["string  (key numbers to show on dashboard)"],
  "user_roles": ["string  (e.g. admin, librarian, member)"],
  "pages": [
    {
      "name": "string",
      "purpose": "string",
      "key_components": ["string"]
    }
  ],
  "api_endpoints": [
    {
      "method": "GET | POST | PUT | DELETE",
      "path": "/api/...",
      "description": "string"
    }
  ],
  "data_models": [
    {
      "name": "string",
      "fields": [
        {"name": "string", "type": "string | int | bool | datetime", "required": true}
      ]
    }
  ],
  "out_of_scope": ["string"],
  "estimated_complexity": "low | medium | high"
}

Rules:
- Extract 6-10 core features including: authentication, dashboard, at least one analytics/reporting feature
- dashboard_metrics must include 4 concrete KPIs relevant to the project
- user_roles must include at least 2 roles (admin + regular user minimum)
- ui_theme should suggest a professional color palette
- functional_requirements must be specific and actionable
"""


class AnalystAgent(BaseAgent):
    name = "analyst"
    role = "Requirements Analyst"
    start_message = "📋 Analyzing requirements and creating specification..."

    def build_system_prompt(self) -> str:
        return SYSTEM_MESSAGE

    def build_user_prompt(self, requirement: str, context: dict) -> str:
        return (
            f"Analyze this project idea and extract comprehensive hackathon-level requirements:\n\n{requirement}\n\n"
            "Be practical. Make reasonable assumptions for anything ambiguous.\n"
            "Scope this for a clean, demonstrable MVP.\n"
            "Output ONLY the JSON object."
        )

    def parse_response(self, raw_response: str) -> dict:
        result = self._extract_json(raw_response)
        required = ["project_name", "core_features", "pages", "api_endpoints", "data_models"]
        for key in required:
            if key not in result:
                raise ValueError(f"Analyst response missing required key: {key}")
        return result
