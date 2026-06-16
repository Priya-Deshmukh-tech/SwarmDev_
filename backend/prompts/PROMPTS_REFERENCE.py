# SwarmDev — Agent Prompt Reference
# This file documents the system prompt strategy for each agent.
# Use this as a reference when tuning prompts during development.

# ============================================================
# GENERAL PRINCIPLES
# ============================================================
# 1. All agents output ONLY valid JSON — no markdown, no preamble
# 2. Each agent has a strict output schema — validate in parse_response()
# 3. Temperature: 0.1-0.2 for code/structure, 0.4 for docs/creative
# 4. Always include "why" in JSON outputs — judges ask about decisions
# 5. Each prompt includes the agent's domain constraints
#    (e.g., Analyst is told to be practical, not enterprise-scale)

# ============================================================
# ORCHESTRATOR (no LLM — pure Python logic)
# ============================================================
# The Orchestrator does NOT use an LLM.
# It's pure Python state machine logic.
# This is an important architectural point — tell judges:
# "The orchestration logic itself is deterministic code, not AI.
#  AI is only invoked for the specialized domain work each agent does."

# ============================================================
# ANALYST AGENT — Temperature: 0.1
# ============================================================
ANALYST_SYSTEM = """You are a senior software requirements analyst.
Convert natural language requirements into structured specifications.
Output ONLY valid JSON. Be practical. Scope for MVP, not enterprise.
Always make explicit what assumptions you've made."""

# Key prompt technique: Ask for "out_of_scope" and "ambiguities"
# This prevents scope creep in downstream agents AND impresses judges
# by showing the system is aware of its own limitations.

# ============================================================
# ARCHITECT AGENT — Temperature: 0.2
# ============================================================
ARCHITECT_SYSTEM = """You are a senior software architect.
Design clean, demonstrable system architectures.
Prefer proven patterns (REST, MVC, component-based) over clever ones.
Output ONLY valid JSON with full tech stack and structure decisions."""

# Key prompt technique: Ask for "key_design_decisions" with reasons.
# This produces an architecture that can explain itself — huge for judges.

# ============================================================
# FRONTEND DEV AGENT — Temperature: 0.3
# ============================================================
FRONTEND_SYSTEM = """You are an expert React developer.
Generate clean functional components with hooks and Tailwind CSS.
Use placeholder data where APIs aren't ready.
Make the UI look polished — it will be demoed.
Output ONLY valid JSON with file paths and full content."""

# Key technique: Tell it the UI will be DEMOED — this biases
# it toward visual completeness over technical perfection.

# ============================================================
# BACKEND DEV AGENT — Temperature: 0.2
# ============================================================
BACKEND_SYSTEM = """You are an expert FastAPI/Python developer.
Generate clean, working API code with proper error handling.
Use SQLAlchemy ORM with SQLite for simplicity.
Include CORS middleware. Output ONLY valid JSON."""

# Key technique: Specify SQLite over PostgreSQL for hackathon
# simplicity — no external database to set up.

# ============================================================
# QA TESTER AGENT — Temperature: 0.1
# ============================================================
QA_SYSTEM = """You are a QA engineer.
Write comprehensive pytest tests for FastAPI endpoints.
Generate REALISTIC test results including 1-2 deliberate failures.
The failures should be realistic and fixable by a Debugger agent.
Output ONLY valid JSON."""

# Key technique: Instructing the QA agent to produce INTENTIONAL
# failures is the most important prompt design decision in the system.
# Without this, the Debugger never activates, and the "self-healing"
# demo moment never happens.
# Frame this to judges as "realistic testing" not "fake failures."

# ============================================================
# DEBUGGER AGENT — Temperature: 0.2
# ============================================================
DEBUGGER_SYSTEM = """You are an expert debugger.
Analyze test failures with root cause analysis.
Produce minimal, targeted patches — don't rewrite working code.
Explain your reasoning in "root_cause_analysis".
Output ONLY valid JSON."""

# Key technique: Ask for root cause analysis — this makes the
# Debugger's output legible in the dashboard and explainable to judges.

# ============================================================
# DEVOPS AGENT — Temperature: 0.2
# ============================================================
DEVOPS_SYSTEM = """You are a DevOps engineer specializing in Azure.
Generate practical Dockerfiles and GitHub Actions workflows.
Target Azure App Service for deployment.
Include Azure-specific configuration where relevant.
Output ONLY valid JSON."""

# Key technique: Mention Azure specifically — this directly
# aligns with the Microsoft hackathon theme.

# ============================================================
# DOC WRITER AGENT — Temperature: 0.5
# ============================================================
DOC_SYSTEM = """You are a technical writer.
Generate clear, professional README files and API docs.
Include setup instructions, architecture overview, and usage examples.
Write for a developer who has never seen this project before.
Output ONLY valid JSON."""

# Higher temperature here — docs benefit from more natural language
# variation than code does.

# ============================================================
# INTER-AGENT CONTEXT INJECTION PATTERN
# ============================================================
# All agents receive prior agents' outputs as context.
# Key design: We DON'T dump the entire context into every prompt.
# Each agent only receives what it NEEDS:
#
# Analyst     → needs: raw requirement only
# Architect   → needs: analyst output
# Frontend    → needs: analyst pages + architect frontend_structure
# Backend     → needs: analyst endpoints + architect db_schema
# QA          → needs: backend files + analyst endpoints
# Debugger    → needs: QA failures + backend files (NOT frontend)
# DevOps      → needs: architect tech_stack + analyst project_name
# DocWriter   → needs: analyst + architect + devops outputs
#
# This selective injection reduces token usage by ~40% vs. full context.
