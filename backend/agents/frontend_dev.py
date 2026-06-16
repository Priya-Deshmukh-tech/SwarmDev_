"""
SwarmDev — Frontend Developer Agent (v2)
Ported from Project B frontend_agent.py — real prompt, real file output.
"""
import json
from agents.base_agent import BaseAgent

SYSTEM_MESSAGE = """
You are a senior React developer building hackathon-winning UIs.

You will receive a project blueprint. Generate COMPLETE, production-quality React source files.

Return ONLY valid JSON with this exact structure – no markdown, no code fences:

{
  "files": [
    {
      "path": "src/App.jsx",
      "content": "// full file content here"
    }
  ]
}

=== CRITICAL RULES ===

1. NEVER write placeholder text. Every page must have REAL working content.

2. DO NOT use any external CSS libraries (no Tailwind, no Bootstrap, no MUI).
   Use ONLY inline styles with JavaScript objects.

3. Every page must have:
   - A page header with title + action button
   - A functional data table OR card grid with mock data (8-12 realistic rows)
   - Search bar / filters where appropriate
   - Forms with proper input fields
   - Loading states (show a spinner div initially)

4. The Dashboard page MUST have:
   - 4 statistics cards (with numbers, emoji icons, and percentage change)
   - A recent activity table
   - A quick actions section

5. Style requirements (use inline styles):
   - Cards: white background, border-radius: 12px, box-shadow, padding: 24px
   - Tables: striped rows, hover effects via onMouseEnter/onMouseLeave
   - Buttons: colored backgrounds with hover states
   - The layout must have a fixed sidebar (240px wide) and main content area

6. Generate these files:
   - src/components/Layout.jsx  (sidebar + topbar + content area)
   - src/components/StatCard.jsx
   - src/components/DataTable.jsx
   - src/components/Modal.jsx
   - src/pages/Dashboard.jsx
   - src/pages/<ModuleName>.jsx for EACH module (except Dashboard)
   - src/services/api.js
   - src/hooks/useAuth.js
   - src/App.jsx

7. Sidebar must show all modules with emoji icons. Active route highlighted.

8. Use React Router v6. Wrap app in AuthContext. Protected routes redirect to /login.
   Store auth state in localStorage.

9. For the Login page (always generate):
   - Centered card design, email + password fields
   - Demo credentials shown below: admin@demo.com / admin123

=== COLOR USAGE ===
Read ui_theme from blueprint and apply those exact hex colors.
Primary color = sidebar background, button backgrounds.
Cards always white (#ffffff).

=== MOCK DATA QUALITY ===
Mock data must look realistic for the domain — real names, real titles, real numbers.
"""

STATIC_INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{project_name}</title>
    <style>
      *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
      #root {{ height: 100vh; }}
      ::-webkit-scrollbar {{ width: 6px; }}
      ::-webkit-scrollbar-thumb {{ background: #94a3b8; border-radius: 3px; }}
    </style>
  </head>
  <body>
    <div id="root"></div>
  </body>
</html>"""

STATIC_INDEX_JS = """import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<React.StrictMode><App /></React.StrictMode>);
"""

PACKAGE_JSON_TEMPLATE = {
    "name": "{slug}",
    "version": "1.0.0",
    "private": True,
    "dependencies": {
        "react": "^18.2.0",
        "react-dom": "^18.2.0",
        "react-router-dom": "^6.14.0",
        "react-scripts": "5.0.1",
        "axios": "^1.4.0",
    },
    "scripts": {
        "start": "react-scripts start",
        "build": "react-scripts build",
    },
    "eslintConfig": {"extends": ["react-app"]},
    "browserslist": {"production": [">0.2%", "not dead"], "development": ["last 1 chrome version"]},
}


class FrontendDevAgent(BaseAgent):
    name = "frontend_dev"
    role = "Frontend Developer"
    start_message = "⚛️ Generating React frontend application..."

    def build_system_prompt(self) -> str:
        return SYSTEM_MESSAGE

    def build_user_prompt(self, requirement: str, context: dict) -> str:
        blueprint = context.get("architect", {})
        reqs = context.get("analyze", {})
        return (
            "Generate a COMPLETE, production-quality React frontend for this project.\n\n"
            f"BLUEPRINT:\n{json.dumps(blueprint, indent=2)}\n\n"
            f"REQUIREMENTS:\n{json.dumps(reqs, indent=2)}\n\n"
            "Remember:\n"
            "- Every page must have REAL content with realistic mock data\n"
            "- Use ONLY inline styles\n"
            "- Dashboard must have 4 stat cards + recent activity table\n"
            "- Generate all shared components\n"
            "Output ONLY the JSON object."
        )

    def parse_response(self, raw_response: str) -> dict:
        result = self._extract_json(raw_response)
        if "files" not in result or not isinstance(result["files"], list):
            raise ValueError("Frontend agent must return a 'files' array")

        blueprint = {}  # will be injected at orchestrator level if needed
        project_name = "App"

        # Inject static files
        result["files"].append({
            "path": "public/index.html",
            "content": STATIC_INDEX_HTML.format(project_name=project_name),
        })
        result["files"].append({
            "path": "src/index.js",
            "content": STATIC_INDEX_JS,
        })

        slug = project_name.lower().replace(" ", "-")
        pkg = dict(PACKAGE_JSON_TEMPLATE)
        pkg["name"] = slug
        result["files"].append({
            "path": "package.json",
            "content": json.dumps(pkg, indent=2),
        })

        return result

    def inject_static_files(self, result: dict, project_name: str) -> dict:
        """Called by orchestrator after parse_response to inject project name."""
        slug = project_name.lower().replace(" ", "-")
        for f in result["files"]:
            if f["path"] == "public/index.html":
                f["content"] = STATIC_INDEX_HTML.format(project_name=project_name)
            if f["path"] == "package.json":
                pkg = dict(PACKAGE_JSON_TEMPLATE)
                pkg["name"] = slug
                f["content"] = json.dumps(pkg, indent=2)
        return result
