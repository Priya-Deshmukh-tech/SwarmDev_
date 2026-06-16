# SwarmDev

> Describe what you want to build. An AI agent swarm generates a full-stack project scaffold.

![Python](https://img.shields.io/badge/Python-3.11+-3776ab?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi)
![React](https://img.shields.io/badge/React-18-61dafb?logo=react)
![License](https://img.shields.io/badge/License-MIT-green)

---

# Overview

SwarmDev is an AI-powered software engineering platform that converts natural language project requirements into a structured full-stack project scaffold.

A swarm of specialized AI agents collaborates to:

- Analyze requirements
- Design architecture
- Generate frontend code
- Generate backend code
- Perform QA validation
- Apply debugging fixes
- Create deployment configurations
- Generate documentation

The platform provides a real-time dashboard where users can monitor agent activity, generated files, and project progress.

---

# Features

## Multi-Agent Architecture

Eight specialized AI agents collaborate sequentially:

| Agent | Responsibility |
|---------|--------------|
| Analyst | Requirements engineering |
| Architect | System design and planning |
| Frontend Developer | React UI generation |
| Backend Developer | FastAPI backend generation |
| QA Tester | Quality assurance checks |
| Debugger | Automated issue fixing |
| DevOps Engineer | Deployment configuration |
| Technical Writer | Project documentation |

---

## Real-Time Monitoring

- Live WebSocket event streaming
- Agent activity feed
- Pipeline visualization
- Progress tracking
- Generated file explorer

---

## Project Generation

The swarm produces:

- Requirements specification
- Architecture blueprint
- React frontend scaffold
- FastAPI backend scaffold
- QA report
- Deployment configuration
- Documentation

---

## Deployment Support

Generated projects include:

- Docker configuration
- Docker Compose setup
- GitHub Actions workflow template
- Environment configuration examples

---

# Architecture

```text
User Input
    │
    ▼
Landing Page
    │
    ▼
Project API
    │
    ▼
Orchestrator
    │
    ├── Analyst Agent
    ├── Architect Agent
    ├── Frontend Agent
    ├── Backend Agent
    ├── QA Agent
    ├── Debugger Agent
    ├── DevOps Agent
    └── Documentation Agent
    │
    ▼
Generated Project Files
    │
    ▼
Download ZIP
```

---

# Technology Stack

## Backend

- Python 3.11+
- FastAPI
- Uvicorn
- WebSockets
- Pydantic

## Frontend

- React
- Vite
- React Router
- Tailwind CSS

## AI

- GitHub Models
- OpenAI Compatible API
- GPT-4o Mini

---

# Project Structure

```text
swarmdev/
│
├── backend/
│   ├── agents/
│   ├── api/
│   ├── core/
│   ├── schemas/
│   ├── main.py
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── hooks/
│   │   └── utils/
│   └── package.json
│
├── generated/
│   └── projects/
│
├── docker-compose.yml
└── README.md
```

---

# Installation

## Prerequisites

- Python 3.11+
- Node.js 18+
- GitHub Personal Access Token OR OpenAI API Key

---

# Backend Setup

```bash
cd backend

pip install -r requirements.txt

uvicorn main:app --reload --port 8001
```

Backend:

```text
http://localhost:8001
```

Swagger Docs:

```text
http://localhost:8001/docs
```

Health Check:

```text
http://localhost:8001/health
```

---

# Frontend Setup

```bash
cd frontend

npm install

npm run dev
```

Frontend:

```text
http://localhost:5173
```

---

# Environment Configuration

Create a `.env` file.

## GitHub Models

```env
GITHUB_TOKEN=<github_personal_access_token>

LLM_MODEL=gpt-4o-mini
LLM_TEMPERATURE=0.2
LLM_MAX_TOKENS=4000
```

## OpenAI

```env
OPENAI_API_KEY=<openai_api_key>

LLM_MODEL=gpt-4o-mini
LLM_TEMPERATURE=0.2
LLM_MAX_TOKENS=4000
```

---

# API Endpoints

| Method | Endpoint | Description |
|----------|-----------|-------------|
| POST | /api/projects | Create project |
| GET | /api/projects | List projects |
| GET | /api/projects/{id} | Project status |
| GET | /api/projects/{id}/files | List generated files |
| GET | /api/projects/{id}/download | Download ZIP |
| POST | /api/projects/{id}/approve | Approve stage |
| POST | /api/projects/{id}/reject | Reject stage |

---

# WebSocket Events

| Event | Description |
|---------|-------------|
| agent_start | Agent begins execution |
| agent_complete | Agent completed successfully |
| agent_error | Agent execution failed |
| file_created | New file generated |
| progress | Pipeline progress update |
| approval_needed | Human approval required |
| pipeline_complete | Project generation completed |
| pipeline_failed | Pipeline terminated |

---

# Generated Artifacts

Typical generated files include:

```text
requirements.json
blueprint.json

frontend/
backend/

qa_report.json

deployment/
├── Dockerfile.backend
├── Dockerfile.frontend
├── docker-compose.yml
└── .github/workflows

README.md
```

---

# Future Improvements

- Parallel agent execution
- Multi-model support
- Database persistence
- GitHub repository export
- Cloud deployment integration
- Advanced code validation

---

# License

MIT License

---

# Authors

Developed as a multi-agent AI software engineering platform for hackathon and educational use.