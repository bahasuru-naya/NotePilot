# NotePilot — Agentic AI Personal Knowledge Management System

NotePilot is an intelligent, production-oriented personal knowledge management system built with **React + TypeScript + Vite**, **FastAPI + SQLAlchemy 2.0 + LangGraph**, and **PostgreSQL + pgvector**.

> **Current Progress:** First Deliverable + **Phases 1–7** (Complete NotePilot Platform: Foundation, LLM Provider Management, LangGraph Enhancement, Web Research, Knowledge Base & Hybrid Search, Knowledge Graph/Tasks/Flashcards/Chat/Imports, Evaluation & Security Suite) implemented and verified.

---

## Documentation

- [System Architecture & Technical Design](docs/ARCHITECTURE.md) — Complete system architecture, Mermaid system/ER/LangGraph diagrams, LLM & Web Search provider designs, API specification, UI structure, security architecture, and 7-phase roadmap.

---

## Project Structure (Phase 1)

```text
NotePilot/
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   │   └── 0001_initial_schema.py   # 20-table PostgreSQL + pgvector schema
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   │   ├── auth.py              # Register, Login, Logout, Me
│   │   │   │   ├── health.py            # Health check
│   │   │   │   └── notes.py             # Notes CRUD, Versions, Categories, Dashboard
│   │   │   └── deps.py                  # JWT Bearer auth dependency
│   │   ├── core/
│   │   │   ├── config.py                # Environment settings
│   │   │   ├── logging.py               # Secret-redacting logger
│   │   │   └── security.py              # bcrypt, JWT, AES-256-GCM vault helpers
│   │   ├── database/
│   │   │   ├── base.py                  # DeclarativeBase & UTC timestamps
│   │   │   ├── session.py               # SQLAlchemy 2.0 engine & session
│   │   │   └── types.py                 # Cross-dialect UUID, JSONB, pgvector types
│   │   ├── middleware/
│   │   │   └── rate_limit.py            # Sliding-window rate limit + security headers
│   │   ├── models/                      # All 20 normalized ORM models
│   │   ├── repositories/                # User & Note data access repositories
│   │   ├── schemas/                     # Pydantic v2 request/response schemas
│   │   ├── services/                    # Auth & Note domain services
│   │   └── main.py                      # FastAPI application entrypoint
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_auth.py
│   │   ├── test_notes.py
│   │   └── test_security.py
│   ├── alembic.ini
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── __tests__/App.test.tsx
│   │   ├── components/
│   │   │   ├── editor/RichTextEditor.tsx # TipTap rich-text editor + toolbar
│   │   │   └── ui/                       # Button, Card, Input, Badge primitives
│   │   ├── layouts/MainLayout.tsx        # 3-pane Notion/Apple Notes/AI layout
│   │   ├── pages/
│   │   │   ├── DashboardPage.tsx         # KPIs, Quick Capture, Recent Notes
│   │   │   ├── LoginPage.tsx
│   │   │   ├── NotesPage.tsx             # Search/filter, TipTap editor, Compare & Versions
│   │   │   ├── RegisterPage.tsx
│   │   │   └── WorkspacePlaceholderPage.tsx
│   │   ├── services/api.ts
│   │   ├── stores/useAppStore.ts         # Zustand state (theme, layout, session JWT)
│   │   ├── types/index.ts
│   │   ├── utils/cn.ts
│   │   ├── App.tsx
│   │   ├── index.css
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── vite.config.ts
├── docker/
│   ├── postgres/init.sql
│   ├── backend.Dockerfile
│   └── frontend.Dockerfile
├── docs/
│   └── ARCHITECTURE.md
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

---

## Selected Package Versions

### Backend (`backend/requirements.txt`)
- `fastapi==0.115.6`, `uvicorn[standard]==0.34.0`
- `pydantic==2.10.4`, `pydantic-settings==2.7.1`
- `sqlalchemy==2.0.36`, `alembic==1.14.0`, `psycopg[binary]==3.2.3`, `pgvector==0.3.6`
- `PyJWT==2.10.1`, `bcrypt==4.2.1`, `cryptography==44.0.0`
- `langchain-core==0.3.29`, `langchain-groq==0.2.2`, `langchain-openai==0.2.14`, `langchain-anthropic==0.3.1`, `langchain-google-genai==2.0.7`, `langchain-ollama==0.2.2`, `langgraph==0.2.62`
- `pytest==8.3.4`, `pytest-asyncio==0.25.0`, `httpx==0.28.1`, `pypdf==5.1.0`, `python-docx==1.1.2`

### Frontend (`frontend/package.json`)
- `react@^18.3.1`, `react-dom@^18.3.1`, `react-router-dom@^6.28.0`
- `@tanstack/react-query@^5.62.7`, `zustand@^5.0.2`
- `@tiptap/react@^2.10.4`, `@tiptap/starter-kit@^2.10.4`, `@tiptap/extension-placeholder@^2.10.4`
- `reactflow@^11.11.4`, `lucide-react@^0.468.0`, `tailwindcss@^3.4.16`
- `vite@^6.0.3`, `vitest@^2.1.8`, `@testing-library/react@^16.1.0`

---

## Setup & Installation

### 1. Environment Variables
```bash
cp .env.example .env
# Edit .env and set strong JWT_SECRET_KEY and MASTER_ENCRYPTION_KEY values
```

### 2. Run with Docker Compose (PostgreSQL + pgvector, Backend, Frontend)
```bash
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API & Swagger Docs: `http://localhost:8000/docs`

### 3. Local Development (Without Docker for App Servers)

#### Option A: Docker-free with SQLite
The default `.env` uses a local SQLite database, so no database server or Docker is required:
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The SQLite database is created automatically at `backend/notepilot.db`.

#### Option B: Local PostgreSQL + pgvector
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

#### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

---

## Running Tests

### Backend (`pytest`)
```bash
cd backend
.\.venv\Scripts\pytest.exe -v
```

### Frontend (`vitest`, production build & Playwright E2E)
```bash
cd frontend
npm test
npm run build
# To run Playwright E2E against running backend + frontend:
npx playwright install chromium
npm run test:e2e
```

### Multi-Provider Evaluation Harness
```bash
python scripts/run_eval.py --providers groq openai
```

---

## Implementation Status

- [x] **Deliverable 1:** Complete architecture, Mermaid diagrams, ER schema, LangGraph workflow, provider & search designs, API spec, UI layout, security design, and phased plan (`docs/ARCHITECTURE.md`)
- [x] **Phase 1: Foundation** — Monorepo, PostgreSQL + `pgvector` Docker & Alembic 20-table schema, JWT auth, Groq default registration bootstrap, Notes CRUD with immutable `original_content` & version history, 3-pane React/Tailwind/TipTap workspace, backend & frontend tests.
- [x] **Phase 2:** LLM Provider Abstraction (`Groq`, `OpenAI`, `Anthropic`, `Gemini`, `Ollama`), encrypted credential endpoints, and Settings → AI Providers UI.
- [x] **Phase 3:** LangGraph Note Enhancement Engine & Original vs. Enhanced comparison/HITL approval.
- [x] **Phase 4:** Web Search Provider Abstraction & Settings → Web Search UI.
- [x] **Phase 5:** Chunking, Embeddings & `pgvector` Hybrid Semantic Search.
- [x] **Phase 6:** Knowledge Graph (React Flow), Tasks, Flashcards/Quizzes, Personal Knowledge Chat, Imports.
- [x] **Phase 7:** Evaluation benchmark dataset, security hardening, and E2E Playwright suite.

