# SwarmDev — Architecture Documentation
## Microsoft AI Hackathon | Agent Swarms Theme

---

## System Overview

SwarmDev is a multi-agent AI system that transforms natural language requirements into full-stack web applications. A coordinator agent manages a swarm of 8 specialized agents, each responsible for one phase of the software development lifecycle.

---

## Architecture Diagram (Text)

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE                           │
│   React Dashboard  ←→  WebSocket Feed  ←→  Approval Modals    │
└─────────────────────────────┬───────────────────────────────────┘
                              │ REST + WebSocket
┌─────────────────────────────▼───────────────────────────────────┐
│                     FastAPI BACKEND                             │
│                                                                 │
│   POST /api/projects → Orchestrator (Background Task)          │
│   GET  /ws/{id}      → WebSocket Manager                       │
│   GET  /api/projects/{id}/download → ZIP Generator             │
└──────────┬─────────────────────────────────────────────────────┘
           │
┌──────────▼──────────────────────────────────────────────────────┐
│                    ORCHESTRATOR AGENT                           │
│                                                                 │
│   Manages pipeline state, delegates to specialists,            │
│   handles retries, broadcasts events, manages approvals        │
│                                                                 │
│   Pipeline: Analyze → Architect → Frontend → Backend →        │
│             Test → [Debug] → Deploy → Document                 │
└──┬───┬────┬────┬────┬────┬───┬───────────────────────────────┘
   │   │    │    │    │    │   │
   ▼   ▼    ▼    ▼    ▼    ▼   ▼
 [A1] [A2] [A3] [A4] [A5] [A6] [A7] [A8]
  Analyst  Arch  FE   BE   QA  Debug DevOps Docs
           ↓
      Azure OpenAI GPT-4o (all agents use same LLM)
           ↓
      Structured JSON responses per agent schema
```

---

## Why Multi-Agent Architecture?

A single LLM call cannot reliably produce a complete web application because:

1. **Context window limits** — A full project requires more tokens than any single call
2. **Specialization** — Each stage requires different expertise, constraints, and output formats
3. **Validation** — Each agent can validate the previous agent's output before proceeding
4. **Recoverability** — Individual agent failures don't kill the entire pipeline
5. **Explainability** — Users see which agent produced what output
6. **Parallelism** — Frontend and Backend agents can run simultaneously (production architecture)

---

## Agent Specifications

### A1 — Analyst Agent
- **Input**: Raw requirement string
- **Output**: Structured JSON spec (features, pages, endpoints, data models)
- **Why separate**: Ambiguity resolution requires dedicated reasoning; all other agents consume this output
- **Prompt strategy**: JSON-only output with strict schema; low temperature (0.1)

### A2 — Architect Agent
- **Input**: Analyst spec
- **Output**: Tech stack, folder structure, component hierarchy, DB schema
- **Human gate**: YES — user reviews architecture before code generation begins
- **Why separate**: Architecture decisions affect all downstream agents

### A3 — Frontend Dev Agent
- **Input**: Spec + Architecture (frontend section)
- **Output**: React JSX files with Tailwind styling
- **Why separate**: UI generation needs different context than API generation

### A4 — Backend Dev Agent
- **Input**: Spec + Architecture (backend + DB sections)
- **Output**: FastAPI Python files
- **Parallel candidate**: Can run simultaneously with A3 in production

### A5 — QA Tester Agent
- **Input**: Backend files + API endpoints
- **Output**: pytest files + simulated test results
- **Key feature**: Produces intentional failures for Debugger to demonstrate self-healing

### A6 — Debugger Agent
- **Input**: QA failures + original code
- **Output**: Patched files + root cause analysis
- **Why impressive**: Shows the swarm detecting and recovering from its own failures
- **Conditional**: Skipped if all tests pass

### A7 — DevOps Agent
- **Input**: Full project context
- **Output**: Dockerfile, docker-compose, GitHub Actions, Azure config
- **Human gate**: YES — user approves before any real deployment

### A8 — Doc Writer Agent
- **Input**: Everything
- **Output**: README.md + API documentation
- **Why include**: Shows end-to-end thinking; judges notice completeness

---

## Communication Protocol

All inter-agent communication goes through the **shared context dict**:

```python
# Each agent receives this:
{
    "requirement": "user's original requirement",
    "analyze": { ...analyst output... },
    "architect": { ...architect output... },
    "frontend": { ...frontend output... },
    # etc.
}
```

Agents are stateless — the Orchestrator owns all state. This enables:
- Easy retry (re-run any agent with same context)
- Easy inspection (full context is inspectable at any point)
- Easy extension (add new agents without changing existing ones)

---

## WebSocket Event Schema

```json
{
  "type": "agent_start | agent_complete | agent_error | status | approval_needed | pipeline_complete",
  "data": {
    "agent": "analyst",
    "stage": "analyze",
    "message": "human-readable description",
    "output_preview": "truncated output",
    "error": "error message if failed"
  },
  "timestamp": "2024-01-01T00:00:00Z"
}
```

---

## Azure Integration

| Service | Usage | Required for MVP? |
|---------|-------|-------------------|
| Azure OpenAI (GPT-4o) | All LLM calls | YES — core |
| Azure App Service | Deploy SwarmDev itself | YES for demo |
| Azure CosmosDB | Persist project history | NO — use in-memory |
| Azure Cache for Redis | Agent task queue | NO — use asyncio |
| Azure Container Registry | Store Docker images | NO — describe only |
| Azure Functions | Serverless agent triggers | NO — use FastAPI BG tasks |
| Microsoft Fabric | Analytics | NO — overkill |

**Hackathon recommendation**: Azure OpenAI + Azure App Service is sufficient. Describe CosmosDB and Azure Functions as the "production architecture."

---

## Failure Handling

```
Agent fails (exception or bad output)
    → Retry up to 3 times (exponential backoff: 1s, 2s, 4s)
    → If still failing, mark stage as "failed"
    → Broadcast failure event to dashboard
    → Offer user option to retry or skip stage
    → Preserve partial outputs from completed stages
```

---

## Scalability Path (Tell Judges This)

Current (hackathon): Sequential pipeline, in-memory state, single instance
Next: Parallel A3+A4, Redis for state, multiple Orchestrator instances
Production: Azure Service Bus for agent queue, CosmosDB for persistence, Azure Container Apps for auto-scaling

---

## GitHub Copilot Integration Notes

In the production vision, GitHub Copilot would be integrated as:
- **Code review agent**: Copilot reviews generated code before QA runs
- **Suggestion API**: Backend Dev agent uses Copilot completions for code generation
- **GitHub Actions**: Auto-PRs for each generated project via `gh` CLI
- **Copilot Chat API**: Debugger agent uses Copilot Chat for root cause analysis

For the hackathon: mention this integration in the presentation as "the production architecture leverages GitHub Copilot's code generation API for higher-quality output."

---

## Demo Strategy

**Most important**: Use `DEMO_MODE=true` with pre-recorded event sequences for the live demo.
This ensures:
- No API rate limits during presentation
- Consistent timing (not too fast, not too slow)  
- No unexpected LLM errors during the demo
- You can pause/explain at each stage

**After demo**: Show the real LLM-powered version running in the background on your laptop.
