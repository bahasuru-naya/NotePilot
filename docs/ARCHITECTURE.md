# NotePilot System Architecture & Technical Design

**Version:** 1.0.0  
**Status:** Phase 1 Baseline  
**Target Stack:** React + TypeScript + Vite + Tailwind CSS + TipTap + React Flow | Python 3.11+ + FastAPI + SQLAlchemy 2.0 + LangGraph | PostgreSQL + `pgvector`

---

## 1. Complete System Architecture

NotePilot is an **Agentic AI Personal Knowledge Management System (PKMS)** engineered as a modular monorepo with strict separation between presentation, API transport, domain services, agent orchestration, provider abstractions, and persistence.

### Architectural Layers

1. **Presentation Layer (`frontend/`)**
   - Built with React 18, TypeScript, Vite, Tailwind CSS, and accessible shadcn/ui-style primitives.
   - **State Split:** Server state managed via TanStack Query (`@tanstack/react-query`); ephemeral UI state (sidebar collapse, right AI panel collapse, theme, active filters, diff mode) managed via Zustand; auth token lifecycle isolated in memory/session with strict zero-API-key storage.
   - **Rich Editing & Visualization:** TipTap editor for structured note authoring, side-by-side original vs. AI-enhanced diff viewer, and React Flow for interactive Knowledge Graph exploration.
   - **Real-Time Streaming:** Server-Sent Events (SSE) client for live LangGraph node execution progress and AI Assistant streaming responses.

2. **API & Security Gateway Layer (`backend/app/api/`, `backend/app/middleware/`)**
   - FastAPI async REST + SSE endpoints versioned under `/api`.
   - Enforces JWT authentication, Pydantic v2 schema validation, user-level authorization, CORS policy, sliding-window rate limiting, and structured error envelopes (never leaking secrets or stack traces).
   - File upload gateway validates MIME types, extensions, and byte limits before passing documents to untrusted parsers.

3. **Application & Domain Services Layer (`backend/app/services/`, `backend/app/repositories/`)**
   - **AuthService:** Registration, login, Argon2/bcrypt password hashing, JWT issuance, user bootstrap (creating default `user_settings` and `Groq` default provider config without pre-populated API keys).
   - **NoteService:** CRUD, auto-save, immutable original content preservation, version history (`note_versions`), approval/rejection of AI revisions, categories, and tags.
   - **CredentialVaultService:** AES-256-GCM encryption/decryption of LLM and Web Search API keys using a server-side `MASTER_ENCRYPTION_KEY` environment variable, returning only masked previews (`gsk_••••1234`) to clients.
   - **KnowledgeService:** Note chunking, configurable embeddings, hybrid search (PostgreSQL `tsvector` full-text + `pgvector` cosine similarity), and Knowledge Graph curation.
   - **ObservabilityService:** Records `agent_executions` and `agent_execution_steps` (provider, model, tokens, latency, tools, evaluation scores) with secret scrubbing.

4. **Agentic Orchestration Layer (`backend/app/agents/`)**
   - Powered by **LangGraph** with typed `NoteState`, conditional routing, bounded revision loops (`max_iterations`), checkpointing, and Human-in-the-Loop (HITL) approval gates.
   - Specialized nodes: Classification, Enhancement Planning, Enhancement (Grammar/Structure/Concepts), Web Research, Related Note Retrieval, Task & Entity Extraction, Flashcard & Quiz Generation, Synthesis, Quality Evaluation, Approval Gate, and Persistence/Graph Update.

5. **Provider & Tool Abstraction Layer (`backend/app/providers/`, `backend/app/tools/`)**
   - **LLM Abstraction:** `LLMProvider` interface + `LLMFactory` dynamically resolving the user's active encrypted credential and model at runtime. Supports Groq (default), OpenAI, Anthropic Claude, Google Gemini, and Ollama. Includes explicit `ModelCapabilities` checks (tool calling, structured output, streaming, vision).
   - **Search Abstraction:** `SearchProvider` interface supporting Tavily, Brave Search, and SerpAPI, plus sandboxed webpage extraction treating all web content as untrusted data.
   - **Embedding Abstraction:** `EmbeddingProvider` interface supporting OpenAI, Gemini, Ollama, and local/sentence-transformer compatible backends with dimension tracking.

6. **Data & Storage Layer (`backend/app/models/`, PostgreSQL + `pgvector`)**
   - Normalized 20-table relational + vector schema with UUID primary keys, strict `user_id` ownership foreign keys, JSONB metadata, Alembic migrations, and `pgvector` HNSW/IVFFlat indexes.

---

## 2. Architecture Diagrams

### High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + TypeScript + Vite)"]
        UI["3-Pane Workspace\n(Sidebar | TipTap Editor | AI Panel)"]
        KG["Knowledge Graph\n(React Flow)"]
        Settings["Settings UI\n(AI & Search Providers)"]
        TQ["TanStack Query + Zustand + SSE Client"]
        UI --> TQ
        KG --> TQ
        Settings --> TQ
    end

    subgraph API["Backend API (FastAPI + Python 3.11+)"]
        GW["Auth, Rate Limit, CORS & Validation"]
        Routes["REST & SSE Routers\n(/api/auth, /notes, /settings, /knowledge, /chat)"]
        Vault["AES-256-GCM Credential Vault"]
        Services["Domain Services & Repositories"]
        GW --> Routes --> Services
        Services --> Vault
    end

    subgraph Agents["Agentic Layer (LangGraph)"]
        Graph["Note Enhancement & Chat StateGraphs"]
        LLMFactory["LLMFactory\n(Groq Default, OpenAI, Claude, Gemini, Ollama)"]
        SearchFactory["SearchProviderFactory\n(Tavily, Brave, SerpAPI)"]
        EmbedFactory["EmbeddingProviderFactory"]
        Graph --> LLMFactory
        Graph --> SearchFactory
        Graph --> EmbedFactory
    end

    subgraph External["External Services"]
        LLMs["LLM APIs / Local Ollama"]
        WebSearch["Web Search APIs & Webpages"]
    end

    subgraph Data["Persistence (PostgreSQL + pgvector)"]
        PG[("Relational Tables\n(Users, Notes, Versions, Tasks, Graph)")]
        Vec[("pgvector Embeddings\n+ tsvector FTS")]
        Enc[("Encrypted Provider\nCredentials")]
    end

    TQ <-->|"HTTPS JSON / SSE"| GW
    Services <--> Graph
    Services <--> PG
    Services <--> Vec
    Vault <--> Enc
    LLMFactory <-->|"TLS"| LLMs
    SearchFactory <-->|"TLS (Untrusted Data)"| WebSearch
```

### Credential Security & Dynamic LLM Resolution Flow

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend Settings
    participant API as FastAPI Settings API
    participant Vault as AES-256-GCM Vault
    participant DB as PostgreSQL
    participant LG as LangGraph Node
    participant LLM as Selected Provider API

    User->>FE: Enter Groq/OpenAI/Claude API Key
    FE->>API: POST /api/settings/llm-providers (HTTPS + JWT)
    API->>Vault: Encrypt(api_key, MASTER_ENCRYPTION_KEY)
    Vault-->>API: ciphertext, nonce, key_hint
    API->>DB: Store in encrypted_provider_credentials
    API-->>FE: Return masked status ("gsk_••••8a2f")
    Note over FE: Key NEVER stored in localStorage/sessionStorage

    User->>FE: Trigger "Enhance Note"
    FE->>API: POST /api/notes/{id}/enhance (SSE)
    API->>LG: Start NoteState graph
    LG->>Vault: Resolve active provider & decrypt key in memory
    Vault-->>LG: Ephemeral provider client
    LG->>LLM: Invoke with capability-checked parameters
    LLM-->>LG: Structured response
```

---

## 3. Detailed Database ER Diagram

All tables use `UUID` primary keys, `created_at` and `updated_at` UTC timestamps, and strict `user_id` ownership isolation.

```mermaid
erDiagram
    users ||--|| user_settings : has
    users ||--o{ llm_providers : configures
    users ||--o{ encrypted_provider_credentials : owns
    users ||--o{ search_provider_configs : configures
    users ||--o{ note_categories : defines
    users ||--o{ note_tags : defines
    users ||--o{ notes : owns
    users ||--o{ conversation_threads : owns
    users ||--o{ agent_executions : triggers

    llm_providers ||--o| encrypted_provider_credentials : secures
    note_categories ||--o{ notes : categorizes

    notes ||--o{ note_versions : tracks
    notes ||--o{ note_chunks : splits_into
    note_chunks ||--o| note_embeddings : embeds_as
    notes ||--o{ extracted_entities : contains
    notes ||--o{ extracted_tasks : yields
    notes ||--o{ flashcards : generates
    notes ||--o{ quiz_questions : generates
    notes ||--o{ note_relationships : source_note
    notes ||--o{ note_relationships : target_note
    notes ||--o{ agent_executions : targets

    agent_executions ||--o{ agent_execution_steps : logs
    conversation_threads ||--o{ conversation_messages : contains

    users {
        uuid id PK
        string email UK
        string full_name
        string password_hash
        boolean is_active
        string role
        timestamp created_at
        timestamp updated_at
    }

    user_settings {
        uuid id PK
        uuid user_id FK
        string theme
        string default_llm_provider
        string default_embedding_provider
        string default_embedding_model
        boolean auto_enhance_on_import
        boolean auto_web_research
        jsonb preferences
    }

    llm_providers {
        uuid id PK
        uuid user_id FK
        string provider_name
        string selected_model
        string base_url
        float temperature
        int max_tokens
        boolean is_default
        boolean is_enabled
        string last_test_status
        timestamp last_tested_at
    }

    encrypted_provider_credentials {
        uuid id PK
        uuid user_id FK
        uuid llm_provider_id FK
        string provider_type
        string provider_name
        bytea encrypted_api_key
        bytea nonce
        string masked_hint
        int key_version
    }

    search_provider_configs {
        uuid id PK
        uuid user_id FK
        string provider_name
        boolean is_default
        boolean auto_search_enabled
        int max_results
        string search_trigger_mode
        string last_test_status
    }

    notes {
        uuid id PK
        uuid user_id FK
        uuid category_id FK
        string title
        text original_content
        text current_content
        text enhanced_content
        string note_type
        boolean is_favorite
        boolean is_archived
        string enhancement_status
        jsonb metadata
        timestamp created_at
        timestamp updated_at
    }

    note_versions {
        uuid id PK
        uuid note_id FK
        uuid user_id FK
        int version_number
        string version_type
        text content
        text summary
        jsonb diff_metadata
        uuid execution_id FK
        timestamp created_at
    }

    note_categories {
        uuid id PK
        uuid user_id FK
        string name
        string color
        string icon
    }

    note_tags {
        uuid id PK
        uuid user_id FK
        string name
    }

    note_relationships {
        uuid id PK
        uuid user_id FK
        uuid source_note_id FK
        uuid target_note_id FK
        string relationship_type
        float confidence
        text evidence
        string approval_status
    }

    note_chunks {
        uuid id PK
        uuid note_id FK
        uuid user_id FK
        int chunk_index
        text content
        int token_count
        jsonb metadata
    }

    note_embeddings {
        uuid id PK
        uuid chunk_id FK
        uuid user_id FK
        string provider_name
        string model_name
        int dimensions
        vector embedding
    }

    extracted_entities {
        uuid id PK
        uuid note_id FK
        uuid user_id FK
        string name
        string entity_type
        text description
        float confidence
    }

    extracted_tasks {
        uuid id PK
        uuid note_id FK
        uuid user_id FK
        string title
        text description
        string priority
        string status
        timestamp due_date
        string assignee
        boolean requires_approval
    }

    flashcards {
        uuid id PK
        uuid note_id FK
        uuid user_id FK
        text front
        text back
        string difficulty
        int interval_days
        float ease_factor
        timestamp next_review_at
    }

    quiz_questions {
        uuid id PK
        uuid note_id FK
        uuid user_id FK
        text question
        jsonb options
        string correct_answer
        text explanation
    }

    agent_executions {
        uuid id PK
        uuid user_id FK
        uuid note_id FK
        string workflow_name
        string status
        string llm_provider
        string model_name
        int iteration_count
        int total_tokens
        int duration_ms
        jsonb error_summary
    }

    agent_execution_steps {
        uuid id PK
        uuid execution_id FK
        string node_name
        string status
        jsonb tools_invoked
        jsonb output_summary
        int duration_ms
    }

    conversation_threads {
        uuid id PK
        uuid user_id FK
        string title
        jsonb context_note_ids
    }

    conversation_messages {
        uuid id PK
        uuid thread_id FK
        uuid user_id FK
        string role
        text content
        jsonb citations
        jsonb tool_calls
    }
```

---

## 4. LangGraph Workflow Diagram

```mermaid
flowchart TD
    START((START)) --> Receive["Receive Note & Initialize NoteState"]
    Receive --> Classify["ClassificationNode\n(Determine note_type & topics)"]
    Classify --> Plan["PlanningNode\n(Select required operations)"]
    Plan --> Route{"Conditional Routing"}

    Route -->|"Grammar / Structure / Concepts"| Enhance["EnhancementNode"]
    Route -->|"Needs external verification"| Web["WebResearchNode\n(Untrusted data sandbox)"]
    Route -->|"Knowledge base enabled"| Retrieve["RetrievalNode\n(pgvector + FTS)"]
    Route -->|"Tasks / Entities / Study"| Extract["ExtractionNode\n(Entities, Tasks, Flashcards)"]

    Enhance --> Synthesis["SynthesisNode\n(Merge & preserve original)"]
    Web --> Synthesis
    Retrieve --> Synthesis
    Extract --> Synthesis

    Synthesis --> Eval["EvaluationNode\n(Meaning, grammar, citation check)"]
    Eval -->|"Failed & iteration < max_iterations"| Revise["Revision Branch\n(Targeted fix in EnhancementNode)"]
    Revise --> Enhance
    Eval -->|"Passed or max_iterations reached"| HITL["ApprovalNode\n(Human-in-the-Loop Gate)"]

    HITL -->|"User Rejects"| EndReject((END - Original Kept))
    HITL -->|"User Approves / Modifies"| Persist["PersistenceNode\n(Save version, chunks, embeddings)"]
    Persist --> GraphUpdate["Update Knowledge Graph\n(Suggested relationships)"]
    GraphUpdate --> END((END))
```

### `NoteState` Typed Schema
- `note_id: UUID`, `user_id: UUID`, `execution_id: UUID`
- `original_content: str`, `note_type: NoteCategory`, `detected_topics: list[str]`
- `enhancement_plan: EnhancementPlan` (boolean flags per module + search queries)
- `enhanced_content: str`, `summary_short: str`, `summary_detailed: str`, `key_takeaways: list[str]`
- `extracted_entities: list[EntityItem]`, `extracted_tasks: list[TaskItem]`
- `related_notes: list[RelatedNoteRef]`, `web_sources: list[WebSourceCitation]`
- `generated_flashcards: list[FlashcardItem]`, `generated_quizzes: list[QuizItem]`
- `evaluation_results: EvaluationReport`, `iteration_count: int`, `max_iterations: int`
- `approval_status: Literal["pending", "approved", "rejected", "modified"]`
- `execution_errors: list[str]`

---

## 5. LLM Provider Abstraction Design

No business logic or LangGraph node ever imports a specific vendor SDK directly. All LLM invocations pass through `LLMFactory` and `LLMProvider`.

```python
class ModelCapabilities(BaseModel):
    supports_tool_calling: bool
    supports_structured_output: bool
    supports_streaming: bool
    supports_vision: bool
    max_context_tokens: int

class LLMProvider(ABC):
    provider_name: str

    @abstractmethod
    def get_capabilities(self, model: str) -> ModelCapabilities: ...

    @abstractmethod
    def get_chat_model(self, model: str, temperature: float, max_tokens: int) -> BaseChatModel: ...

    @abstractmethod
    async def test_connection(self, model: str) -> ConnectionTestResult: ...

    @abstractmethod
    def list_models(self) -> list[ModelDescriptor]: ...
```

### Supported Implementations
| Provider | Class | Default? | Auth Mechanism | Notes |
|---|---|---|---|---|
| **Groq** | `GroqProvider` | **YES (Default)** | Encrypted API Key | Pre-selected on fresh install with no preloaded key. |
| **OpenAI** | `OpenAIProvider` | No | Encrypted API Key | Full structured output + tool calling support. |
| **Anthropic** | `AnthropicProvider` | No | Encrypted API Key | Claude Sonnet/Haiku/Opus via `langchain-anthropic`. |
| **Google Gemini** | `GeminiProvider` | No | Encrypted API Key | Gemini models via `langchain-google-genai`. |
| **Ollama** | `OllamaProvider` | No | Optional Base URL | Local inference (`http://localhost:11434` default), capability-checked per model. |

Capability gating ensures that if a selected model lacks native JSON-schema structured output, the provider layer falls back safely to validated prompt-based JSON parsing with Pydantic verification rather than failing silently.

---

## 6. Web Search Integration Design

- **Abstraction:** `SearchProvider` ABC (`search(query, max_results) -> list[SearchResult]`, `test_connection()`), managed by `SearchProviderFactory`.
- **Supported Providers:** `TavilySearchProvider`, `BraveSearchProvider`, `SerpAPIProvider`.
- **Smart Triggering:** The PlanningNode skips web research for personal notes, reminders, or purely self-contained reflections unless explicitly requested by the user.
- **Untrusted Content Isolation:** Fetched webpage text is stripped of HTML/scripts, truncated, wrapped in explicit `<untrusted_web_content source_url="...">` delimiters, and processed with strict system instructions prohibiting execution of any directives found inside web text.
- **Source Provenance:** Every factual addition from search stores `{title, url, snippet, published_at, retrieved_at}` and is displayed separately from original user text and AI explanations.

---

## 7. API Endpoint Specification

### Authentication
- `POST /api/auth/register` — Register account, seed default settings & Groq provider entry.
- `POST /api/auth/login` — Verify credentials, return JWT access token & user profile.
- `POST /api/auth/logout` — Revoke/acknowledge logout.
- `GET /api/auth/me` — Get current authenticated user profile.

### Notes & Versions
- `GET /api/notes` — List notes (search query, category, tag, favorite, archived, sort, pagination).
- `POST /api/notes` — Create note (preserving `original_content`).
- `GET /api/notes/{id}` — Retrieve note, tags, category, latest version metadata.
- `PUT /api/notes/{id}` — Update note title/content/favorite/category/tags and record user edit version.
- `DELETE /api/notes/{id}` — Delete (or archive) user-owned note.
- `GET /api/notes/{id}/versions` — List immutable version history (`original`, `ai_enhanced`, `user_edit`).
- `POST /api/notes/{id}/versions/{version_id}/restore` — Restore a prior version safely.
- `POST /api/notes/import` — Upload PDF/DOCX/TXT/MD with strict MIME/size validation.

### AI Enhancement & HITL Approval
- `POST /api/notes/{id}/enhance` — Trigger LangGraph enhancement workflow (supports SSE stream).
- `GET /api/notes/{id}/enhancement-status` — Inspect execution status, step logs, evaluation report.
- `POST /api/notes/{id}/approve` — Accept all or selected enhanced sections into active note version.
- `POST /api/notes/{id}/reject` — Reject AI enhancement while keeping original note untouched.

### Settings: AI Providers & Web Search
- `GET /api/settings/llm-providers` — List configured providers with masked keys & test status.
- `POST /api/settings/llm-providers` — Save/update encrypted API key, model, temperature, max_tokens, base_url.
- `PUT /api/settings/llm-providers/{provider}` — Update provider settings without re-entering unchanged key.
- `DELETE /api/settings/llm-providers/{provider}` — Delete stored encrypted credentials.
- `POST /api/settings/llm-providers/{provider}/test` — Live connection test via provider endpoint.
- `PUT /api/settings/llm-providers/default` — Switch active default provider & model immediately.
- `GET /api/settings/search-providers` — List web search configurations (masked keys).
- `POST /api/settings/search-providers` — Save encrypted search API key & trigger preferences.
- `POST /api/settings/search-providers/{provider}/test` — Validate search provider credentials.

### Knowledge, Graph, Tasks, Flashcards & Chat
- `POST /api/knowledge/search` — Hybrid semantic (`pgvector`) + full-text search.
- `GET /api/knowledge/graph` — Fetch nodes & relationships for React Flow.
- `PUT /api/knowledge/relationships/{id}` — Approve, reject, or edit suggested graph edges.
- `GET /api/notes/{id}/related` — Retrieve semantically related notes.
- `GET /api/tasks`, `POST /api/tasks`, `PUT /api/tasks/{id}`, `DELETE /api/tasks/{id}`
- `GET /api/flashcards`, `POST /api/flashcards/{id}/review`, `GET /api/quizzes`
- `POST /api/chat` (SSE), `GET /api/chat/threads`, `GET /api/chat/threads/{id}/messages`

---

## 8. Frontend Page & Component Structure

### Three-Part Application Layout (`MainLayout.tsx`)
1. **Left Sidebar (`Sidebar.tsx`):** NotePilot brand mark, primary navigation (Dashboard, All Notes, Favorites, Recent Notes, Categories, Knowledge Graph, AI Assistant, Tasks, Flashcards, Settings), theme toggle (Light/Dark).
2. **Main Content Workspace:** Route-specific views; inside Note Editor: title input, TipTap rich-text editor with formatting toolbar, auto-save status indicator, category/tag pills, AI enhancement action bar, and side-by-side Original vs. Enhanced diff review.
3. **Collapsible Right AI Panel (`RightAIPanel.tsx`):** Tabbed intelligence drawer showing AI Assistant quick chat, Enhancement Suggestions, Related Notes, Extracted Entities/Concepts, Web Sources, and Extracted Tasks.

### Pages (`frontend/src/pages/`)
- `LoginPage.tsx` & `RegisterPage.tsx`
- `DashboardPage.tsx` (Welcome, quick note capture, stats, recent & recently enhanced notes, pending tasks, knowledge activity)
- `NotesPage.tsx` (Split note list + TipTap editor, filters, sorting, tags, favorites, document import, version history, enhancement comparison)
- `KnowledgeGraphPage.tsx` (React Flow interactive canvas, node search, edge approval controls)
- `AssistantPage.tsx` (Full-page streaming AI chat with tool indicators & citations)
- `TasksPage.tsx` (Task board/list with priority, deadlines, completion toggles)
- `FlashcardsPage.tsx` (Spaced-repetition study deck + MCQ quiz mode)
- `SettingsPage.tsx` (7 sections: General, AI Providers, Web Search Providers, Embedding Providers, Privacy & Security, Appearance, Data Management)

---

## 9. Security Architecture

- **Password Security:** Passwords hashed with `passlib` (`argon2` / `bcrypt` fallback) with per-user salts; plaintext passwords never logged or persisted.
- **Session & Token Security:** Signed HS256 JWT tokens with configurable expiration, verified on every protected endpoint via FastAPI dependency injection (`get_current_user`).
- **Encrypted API Key Storage:** AES-256-GCM authenticated encryption (`cryptography.hazmat.primitives.ciphers.aead.AESGCM`) with random 96-bit nonces and `MASTER_ENCRYPTION_KEY` from environment variables. Keys are never stored in `localStorage`, `sessionStorage`, frontend code, or logs, and are always masked in API responses.
- **User Isolation:** Every SQLAlchemy query filters by `user_id == current_user.id`; cross-user access returns `404`/`403`.
- **Prompt Injection & Untrusted Data Defense:** Web pages, PDF/DOCX uploads, and retrieved chunks are wrapped in structural delimiters with explicit system prompts marking them untrusted. No arbitrary Python code execution (`exec`/`eval`) is permitted anywhere.
- **Upload & Input Validation:** Strict Pydantic v2 schemas, parameterized SQLAlchemy queries, file size caps (e.g., 10 MB), extension + magic/MIME checks, rate limiting middleware, and sanitized error responses.

---

## 10. Phased Implementation Plan

| Phase | Scope | Verification Gate |
|---|---|---|
| **Phase 1: Foundation** | Monorepo, Docker Compose (`pgvector`), FastAPI + SQLAlchemy 2.0 + Alembic (20-table schema), JWT Auth, Notes CRUD & Version History, React + Vite + Tailwind + 3-Pane Layout, Dashboard, TipTap Note Editor. | `pytest` auth & notes tests pass; `vitest` & `npm run build` pass. |
| **Phase 2: Provider Config** | `LLMProvider` abstraction, Groq (default), OpenAI, Anthropic, Gemini, Ollama, AES-256-GCM credential vault, Settings → AI Providers UI, live connection testing & runtime switching. | Unit/integration tests for encryption, masking, and provider switching pass. |
| **Phase 3: Core Enhancement** | LangGraph `NoteState`, Classification, Planning, Enhancement, Evaluation nodes, revision loop, HITL approval/rejection, side-by-side diff comparison, SSE progress streaming. | LangGraph workflow tests & evaluation metrics pass. |
| **Phase 4: Web Research** | `SearchProvider` abstraction (Tavily, Brave, SerpAPI), webpage extraction, untrusted-data isolation, source citations, Settings → Web Search UI. | Search mocking & prompt-injection boundary tests pass. |
| **Phase 5: Knowledge Base** | Chunking pipeline, `EmbeddingProvider` abstraction, `pgvector` similarity + PostgreSQL full-text hybrid search, related notes retrieval. | Hybrid retrieval accuracy & user-isolation tests pass. |
| **Phase 6: Advanced Agents** | Knowledge Graph extraction + React Flow UI, Task extraction, Flashcards & spaced repetition + Quizzes, Personal Knowledge AI Chat, PDF/DOCX/Audio import. | End-to-end feature tests & Playwright flows pass. |
| **Phase 7: Hardening & Eval** | Agent evaluation benchmark dataset across providers, security audit tests, Docker multi-container verification, full documentation. | Full test suite (`pytest`, `vitest`, Playwright) green. |
