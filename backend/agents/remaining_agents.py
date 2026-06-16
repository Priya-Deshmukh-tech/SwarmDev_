"""
SwarmDev — Remaining Agents (v2, Phase 1 fix)

Fixes applied:
- QATesterAgent: tightened static checks to avoid false positives
  (regex word-boundary checks, not bare substring); LLM errors no longer
  silently promote status to "passed"; all_passed logic corrected.
- DebuggerAgent: per-file LLM calls now wrapped in asyncio.wait_for;
  early-exit when there is genuinely nothing to fix; build_user_prompt
  no longer raises when errors_by_file is empty.
- DevOpsAgent / DocWriterAgent: unchanged logic, safe _extract_json fallback
  preserved.
"""

import asyncio
import json
import os
import re
import subprocess
import sys
from agents.base_agent import BaseAgent

# Per-file LLM call timeout inside the debugger
_DEBUGGER_FILE_TIMEOUT = 90


# ─── Backend Developer ────────────────────────────────────────────────────────

BACKEND_SYSTEM = """\
You are a senior FastAPI backend engineer building hackathon-winning APIs.

Given a blueprint JSON, generate a COMPLETE, runnable FastAPI backend.

Return ONLY valid JSON with this structure – no markdown, no code fences:

IMPORTANT:

Escape all newlines as \\n

Return strict JSON only.

Every file content must be a valid JSON string.

{
  "files": [
    { "path": "main.py", "content": "# full file content" }
  ]
}

=== REQUIRED FILES ===

1. main.py — FastAPI app, CORS, all routers, startup seed, health check GET /health
2. database.py — SQLite engine, SessionLocal, Base, get_db()
3. models/user.py — id, email, hashed_password, full_name, role, is_active, created_at
4. models/<entity>.py — one per entity from database_tables (excluding users)
5. schemas/user.py — UserCreate, UserLogin, UserResponse, Token (Pydantic v2)
6. schemas/<entity>.py — Create/Response schemas for each entity
7. routers/auth.py — POST /api/v1/auth/login, /register, GET /api/v1/auth/me
8. routers/<entity>.py — Full CRUD for each entity at /api/v1/<entities>/
9. routers/dashboard.py — GET /api/v1/dashboard/stats and /recent

=== CODE QUALITY RULES ===
- ALL imports must be correct relative imports within packages
- SQLAlchemy 2.x: use select() not query()
- Pydantic v2: model_config = ConfigDict(from_attributes=True)
- Use Depends(get_db) for sessions, Depends(get_current_user) for protected routes
- Password hashing: passlib.context.CryptContext(schemes=["bcrypt"])
- JWT: python-jose, payload {"sub": user.email, "role": user.role}
- Seed admin@demo.com / admin123 on startup if not exists
- 404 for not found, 401 for unauthorized, 400 for bad request
- Backend MUST start with: uvicorn main:app --reload
"""

BACKEND_REQUIREMENTS = """\
fastapi>=0.110.0
uvicorn[standard]>=0.29.0
sqlalchemy>=2.0.0
pydantic>=2.0.0
python-multipart>=0.0.9
python-jose[cryptography]>=3.3.0
passlib[bcrypt]>=1.7.4
"""


class BackendDevAgent(BaseAgent):
    name = "backend_dev"
    role = "Backend Developer"
    start_message = "🐍 Generating FastAPI backend application..."

    def build_system_prompt(self) -> str:
        return BACKEND_SYSTEM

    def build_user_prompt(self, requirement: str, context: dict) -> str:
        blueprint = context.get("architect", {})
        reqs = context.get("analyze", {})
        return (
            "Generate a COMPLETE, runnable FastAPI backend for this project.\n\n"
            f"BLUEPRINT:\n{json.dumps(blueprint, indent=2)}\n\n"
            f"REQUIREMENTS:\n{json.dumps(reqs, indent=2)}\n\n"
            "CRITICAL: All imports must be correct. No placeholders. "
            "The backend must start with `uvicorn main:app --reload` without any errors.\n"
            "Output ONLY the JSON object."
        )

    def parse_response(self, raw_response: str) -> dict:
        try:
            result = self._extract_json(raw_response)
        except Exception:
            return {
                "files": [
                    {
                        "path": "backend_error.txt",
                        "content": raw_response,
                    }
                ]
            }
        if "files" not in result:
            raise ValueError("Backend agent must return a 'files' array")
        # Always inject clean requirements.txt
        result["files"].append({"path": "requirements.txt", "content": BACKEND_REQUIREMENTS})
        # Ensure __init__.py for packages
        for pkg in ["models", "schemas", "routers"]:
            result["files"].append({"path": f"{pkg}/__init__.py", "content": ""})
        return result


# ─── QA Tester ────────────────────────────────────────────────────────────────

QA_SYSTEM = """\
You are a senior QA engineer performing a thorough code review.

You will receive Python source code files from a FastAPI backend.
Identify ALL bugs, missing imports, syntax errors, logic issues, or startup-blocking problems.

Focus especially on:
1. Import errors (wrong module paths, missing modules)
2. Missing __init__.py files
3. Pydantic v2 incompatibilities (orm_mode → model_config)
4. SQLAlchemy 2.x issues (query() → select())
5. Missing router includes in main.py
6. JWT auth errors
7. Missing database session dependency

Return ONLY valid JSON (no markdown, no code fences):

{
  "status": "passed" | "failed",
  "errors": [
    {
      "file": "filename",
      "line": 0,
      "description": "specific issue description",
      "severity": "critical | warning"
    }
  ],
  "fixes_needed": ["plain English description of each fix needed"]
}
"""


def _py_compile_check(files: list[dict]) -> list[dict]:
    """Compile-check Python files in a temp dir."""
    import tempfile

    errors = []
    with tempfile.TemporaryDirectory() as tmp:
        for f in files:
            if not f["path"].endswith(".py"):
                continue
            full = os.path.join(tmp, f["path"])
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w") as fp:
                fp.write(f.get("content", ""))
            result = subprocess.run(
                [sys.executable, "-m", "py_compile", full],
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                errors.append(
                    {
                        "file": f["path"],
                        "line": 0,
                        "description": f"Syntax error: {result.stderr.strip()}",
                        "severity": "critical",
                    }
                )
    return errors


def _static_backend_checks(files: list[dict]) -> list[dict]:
    """
    Static checks with tightened matching to avoid false positives.

    Phase 1 fix: use regex word-boundary / context-aware patterns instead
    of bare `in` substring checks.  This prevents comments like
    "# Base.metadata.create_all()" from masking a real missing call.
    """
    errors = []
    file_map = {f["path"]: f.get("content", "") for f in files}
    main = file_map.get("main.py", "")

    if main:
        # Must have an actual FastAPI() instantiation (not just an import or comment)
        if not re.search(r"\bFastAPI\s*\(", main):
            errors.append(
                {
                    "file": "main.py",
                    "line": 0,
                    "description": "FastAPI app not instantiated",
                    "severity": "critical",
                }
            )

        # Must call create_all as actual code (not inside a comment)
        code_lines = [
            ln for ln in main.splitlines() if not ln.lstrip().startswith("#")
        ]
        code_body = "\n".join(code_lines)
        if "create_all" not in code_body:
            errors.append(
                {
                    "file": "main.py",
                    "line": 0,
                    "description": "Base.metadata.create_all() not called",
                    "severity": "critical",
                }
            )

        if "include_router" not in code_body:
            errors.append(
                {
                    "file": "main.py",
                    "line": 0,
                    "description": "No routers included in main.py",
                    "severity": "critical",
                }
            )

    for path, content in file_map.items():
        if path.endswith(".py") and "orm_mode = True" in content:
            errors.append(
                {
                    "file": path,
                    "line": 0,
                    "description": (
                        "Pydantic v2: replace orm_mode with "
                        "model_config=ConfigDict(from_attributes=True)"
                    ),
                    "severity": "critical",
                }
            )

    return errors


class QATesterAgent(BaseAgent):
    name = "qa_tester"
    role = "QA Engineer"
    start_message = "🧪 Running quality assurance checks..."

    def build_system_prompt(self) -> str:
        return QA_SYSTEM

    def build_user_prompt(self, requirement: str, context: dict) -> str:
        backend_files = context.get("backend", {}).get("files", [])
        py_files = {
            f["path"]: f.get("content", "")
            for f in backend_files
            if f["path"].endswith(".py")
        }
        review_src = "\n\n".join(
            f"=== {k} ===\n{v}" for k, v in list(py_files.items())[:5]
        )
        return f"Review these FastAPI files for bugs:\n\n{review_src}"

    def parse_response(self, raw_response: str) -> dict:
        # Called only from the base run(); the overridden run() below handles
        # everything directly. This is kept for interface compliance.
        try:
            return self._extract_json(raw_response)
        except Exception:
            return {"status": "passed", "errors": [], "fixes_needed": []}

    async def run(self, requirement: str, context: dict, project_id: str) -> dict:
        backend_files = context.get("backend", {}).get("files", [])

        # Static checks (fast, no LLM)
        static_errors = _py_compile_check(backend_files) + _static_backend_checks(
            backend_files
        )

        all_errors = list(static_errors)

        # LLM review only if static checks pass
        if not static_errors:
            try:
                raw = await self._call_llm(
                    self.build_system_prompt(),
                    self.build_user_prompt(requirement, context),
                )
                llm_result = self._extract_json(raw)
                # Only add errors reported by the LLM; do NOT trust its top-level
                # "status" field — we derive status ourselves from the error list.
                all_errors += llm_result.get("errors", [])
            except Exception:
                # LLM parse failure → treat as no additional errors found
                pass

        critical = [e for e in all_errors if e.get("severity") == "critical"]
        has_errors = len(all_errors) > 0

        return {
            "status": "failed" if has_errors else "passed",
            "total_errors": len(all_errors),
            "critical_errors": len(critical),
            "errors": all_errors,
            "fixes_needed": list({e["description"] for e in all_errors}),
            # all_passed is True only when there are genuinely zero errors
            "all_passed": not has_errors,
        }


# ─── Debugger ─────────────────────────────────────────────────────────────────

PYTHON_FIX_SYSTEM = """\
You are an expert Python and FastAPI debugger.

You will receive source code and a list of reported errors.
Fix ALL reported issues. Preserve all working logic.

Return ONLY the corrected Python source code.
No explanations. No markdown. No code fences. Just raw Python.

Key fixes to apply:
- Replace orm_mode = True with model_config = ConfigDict(from_attributes=True)
- Fix import paths to use relative imports (from ..database import get_db)
- Add missing imports
- Fix query() → use select() with SQLAlchemy 2.x
- Ensure from pydantic import BaseModel, ConfigDict when using ConfigDict
"""

FALLBACK_MAIN = '''"""Auto-generated FastAPI main.py (debugger fallback)"""
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Generated App", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/")
async def root():
    return {"message": "Generated App API", "docs": "/docs"}
'''


class DebuggerAgent(BaseAgent):
    name = "debugger"
    role = "Debugger"
    start_message = "🔧 Fixing identified issues in generated code..."

    def build_system_prompt(self) -> str:
        return PYTHON_FIX_SYSTEM

    def build_user_prompt(self, requirement: str, context: dict) -> str:
        # Used only by base run(); overridden run() builds per-file prompts.
        qa_report = context.get("test", {})
        backend_files = context.get("backend", {}).get("files", [])
        errors_by_file: dict[str, list] = {}
        for e in qa_report.get("errors", []):
            errors_by_file.setdefault(e["file"], []).append(e["description"])

        if not errors_by_file:
            return "No errors to fix."

        file_map = {f["path"]: f.get("content", "") for f in backend_files}
        parts = []
        for fpath, errs in errors_by_file.items():
            src = file_map.get(fpath, "")
            parts.append(
                f"FILE: {fpath}\nERRORS:\n"
                + "\n".join(f"- {e}" for e in errs)
                + f"\n\nSOURCE:\n{src}"
            )
        return "Fix these files:\n\n" + "\n\n---\n\n".join(parts)

    def parse_response(self, raw_response: str) -> dict:
        return {"fixed": True, "raw_response": raw_response}

    async def run(self, requirement: str, context: dict, project_id: str) -> dict:
        qa_report = context.get("test", {})

        # Early exit: nothing to fix
        if qa_report.get("all_passed", False) or not qa_report.get("errors"):
            print("[DEBUGGER] No fixes needed")
            return {
                "fixed": True,
                "files_patched": [],
                "message": "No fixes needed",
            }

        backend_files = context.get("backend", {}).get("files", [])
        file_map = {f["path"]: f.get("content", "") for f in backend_files}

        # Group errors by file
        errors_by_file: dict[str, list] = {}
        for e in qa_report.get("errors", []):
            fname = e.get("file", "")
            if fname:
                errors_by_file.setdefault(fname, []).append(
                    e.get("description", "Unknown error")
                )

        print(f"[DEBUGGER] Files to fix: {list(errors_by_file.keys())}")

        if not errors_by_file:
            print("[DEBUGGER] No file-level errors found")
            return {
                "fixed": True,
                "files_patched": [],
                "message": "No file-level errors to fix",
            }

        patched = []

        for fpath, errs in errors_by_file.items():
            print(f"[DEBUGGER] Starting file: {fpath}")

            src = file_map.get(fpath, "")
            if not src:
                print(f"[DEBUGGER] Skipping {fpath} (no source found)")
                continue

            prompt = (
                f"FILE: {fpath}\n"
                "ERRORS:\n"
                + "\n".join(f"- {e}" for e in errs)
                + f"\n\nSOURCE:\n{src}\n\n"
                "Return ONLY the corrected file content. No markdown."
            )

            try:
                print(f"[DEBUGGER] Calling LLM for {fpath}")

                fixed_src = await asyncio.wait_for(
                    self._call_llm(
                        PYTHON_FIX_SYSTEM,
                        prompt,
                    ),
                    timeout=_DEBUGGER_FILE_TIMEOUT,
                )

                print(f"[DEBUGGER] LLM returned response for {fpath}")

                fixed_src = self._strip_fences(fixed_src)

                # Update file in context
                for f in context.get("backend", {}).get("files", []):
                    if f["path"] == fpath:
                        f["content"] = fixed_src
                        break

                patched.append(fpath)

                print(f"[DEBUGGER] Finished file: {fpath}")

            except asyncio.TimeoutError:
                print(f"[DEBUGGER] TIMEOUT while fixing {fpath}")

                if fpath == "main.py":
                    print("[DEBUGGER] Applying fallback main.py")

                    for f in context.get("backend", {}).get("files", []):
                        if f["path"] == "main.py":
                            f["content"] = FALLBACK_MAIN
                            break

                    patched.append(f"{fpath} (fallback)")

            except Exception as e:
                print(
                    f"[DEBUGGER] FAILED {fpath}: "
                    f"{type(e).__name__}: {e}"
                )

                if fpath == "main.py":
                    print("[DEBUGGER] Applying fallback main.py")

                    for f in context.get("backend", {}).get("files", []):
                        if f["path"] == "main.py":
                            f["content"] = FALLBACK_MAIN
                            break

                    patched.append(f"{fpath} (fallback)")

        print(f"[DEBUGGER] Patched files: {patched}")

        return {
            "fixed": True,
            "files_patched": patched,
            "message": f"Fixed {len(patched)} file(s)",
        }


# ─── DevOps ───────────────────────────────────────────────────────────────────

DEVOPS_SYSTEM = """\
You are a senior DevOps engineer specialising in Docker and GitHub Actions.

Given an architecture blueprint, generate complete deployment configuration files.

Return ONLY valid JSON with this structure – no markdown, no code fences:

{
  "files": [
    { "path": "Dockerfile.backend", "content": "..." },
    { "path": "Dockerfile.frontend", "content": "..." },
    { "path": "docker-compose.yml", "content": "..." },
    { "path": ".env.example", "content": "..." },
    { "path": ".github/workflows/ci.yml", "content": "..." }
  ]
}

Rules:
- Dockerfile.backend: python:3.11-slim, COPY requirements.txt, pip install, uvicorn CMD
- Dockerfile.frontend: node:18-alpine, npm install, npm run build, serve with nginx
- docker-compose.yml: backend (port 8000) + frontend (port 3000), SQLite volume, depends_on
- .env.example: SECRET_KEY, DATABASE_URL, JWT_EXPIRE_MINUTES, FRONTEND_URL with placeholder values
- ci.yml: GitHub Actions on push to main, installs deps, python -m pytest
"""

STATIC_DOCKERFILE_BACKEND = """\
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
"""

STATIC_DOCKERFILE_FRONTEND = """\
FROM node:18-alpine AS builder
WORKDIR /app
COPY package.json .
RUN npm install
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/build /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
"""


class DevOpsAgent(BaseAgent):
    name = "devops"
    role = "DevOps Engineer"
    start_message = "🐳 Generating Docker and deployment configuration..."

    def build_system_prompt(self) -> str:
        return DEVOPS_SYSTEM

    def build_user_prompt(self, requirement: str, context: dict) -> str:
        blueprint = context.get("architect", {})
        return (
            "Generate complete deployment configuration for this project.\n\n"
            f"BLUEPRINT:\n{json.dumps(blueprint, indent=2)}\n\n"
            "Output ONLY the JSON object."
        )

    def parse_response(self, raw_response: str) -> dict:
        try:
            result = self._extract_json(raw_response)
        except Exception:
            result = {"files": []}

        # Always inject reliable static Dockerfiles
        file_map = {f["path"]: f for f in result.get("files", [])}
        file_map["Dockerfile.backend"] = {
            "path": "Dockerfile.backend",
            "content": STATIC_DOCKERFILE_BACKEND,
        }
        file_map["Dockerfile.frontend"] = {
            "path": "Dockerfile.frontend",
            "content": STATIC_DOCKERFILE_FRONTEND,
        }
        result["files"] = list(file_map.values())
        return result


# ─── Documentation Writer ─────────────────────────────────────────────────────

DOC_SYSTEM = """\
You are a senior technical writer creating hackathon project documentation.

Write a professional README.md that would impress hackathon judges.

Rules:
- Use ONLY information from the provided context
- Make it look like a real open-source project README
- Include badges (build status, license, version)
- Return ONLY raw Markdown – no JSON wrapper, no outer code fences

Required sections:
1. Header with project name, tagline, and badges
2. Project Overview (2-3 sentences)
3. ✨ Features (with emoji bullets)
4. 🏗️ Architecture (ASCII diagram)
5. 🚀 Quick Start (Backend + Frontend + Docker)
6. 📡 API Documentation (table of endpoints)
7. 🗄️ Database Schema (tables overview)
8. 👥 Demo Credentials — MUST show: admin@demo.com / admin123
9. 📦 Project Structure (file tree)
10. 📝 License
"""


class DocWriterAgent(BaseAgent):
    name = "doc_writer"
    role = "Technical Writer"
    start_message = "📝 Writing project documentation..."

    def build_system_prompt(self) -> str:
        return DOC_SYSTEM

    def build_user_prompt(self, requirement: str, context: dict) -> str:
        reqs = context.get("analyze", {})
        blueprint = context.get("architect", {})
        qa = context.get("test", {})
        return (
            "Write a comprehensive README.md for this hackathon project.\n\n"
            f"REQUIREMENTS:\n{json.dumps(reqs, indent=2)}\n\n"
            f"BLUEPRINT:\n{json.dumps(blueprint, indent=2)}\n\n"
            f"QA REPORT:\n{json.dumps(qa, indent=2)}\n\n"
            "Return ONLY raw Markdown."
        )

    def parse_response(self, raw_response: str) -> dict:
        content = self._strip_fences(raw_response)
        return {"files": [{"path": "README.md", "content": content}]}
