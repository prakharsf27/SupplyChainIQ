# SupplyChainIQ — Generative AI Copilot Architecture (Phase 6)

## 1. Overview

SupplyChainIQ Copilot replaces the Phase 4 placeholder with a **live, database-aware Generative AI assistant** powered by **Google Gemini** (`google-genai` official Python SDK) running asynchronously inside FastAPI. No AWS resources or paid billing are used.

```mermaid
flowchart LR
    UI["React CopilotPage<br/>(Markdown + CRUD + Origin Badges)"]
    API["FastAPI /api/v1/copilot/*<br/>(JWT Auth + Owner Isolation)"]
    TOOLS["copilot_tools.py<br/>(7 Read-Only Allowlisted Tools<br/>+ Context Budget Cap)"]
    SVC["Existing Services & ORM<br/>(dashboard, shipments, sellers,<br/>forecasts, predictions, inventory, pipeline)"]
    DB[("PostgreSQL 16<br/>copilot_conversations<br/>copilot_messages")]
    PROV["LLMProvider ABC<br/>(GeminiProvider async)"]
    GEM["Google Gemini API<br/>(gemini-3.5-flash-lite)"]

    UI -->|"Bearer JWT"| API
    API -->|"Ownership Check"| DB
    API --> TOOLS --> SVC --> DB
    API --> PROV -->|"Async generate_content"| GEM
    API -->|"Persist answer + metadata"| DB
```

## 2. Database-Aware Read-Only Tool Layer (`backend/app/services/copilot_tools.py`)

Gemini **never** executes SQL, writes to PostgreSQL, or accesses unrestricted tables. Instead, the backend runs predefined, validated, read-only tool functions and passes bounded structured JSON (`COPILOT_MAX_CONTEXT_CHARS=12000`) inside `<retrieved_context>`:

| Tool | Data Origin Tag | Source |
| --- | --- | --- |
| `get_dashboard_kpis` | `historical_olist_2016_2018` | `analytics_service` (summary, top categories, 6-month trend) |
| `get_delivery_delay_analysis` | `historical_olist_2016_2018` | Status distribution, delivery buckets, worst/best states (`>=100` orders) |
| `get_demand_forecast_summary` | `ml_prediction_xgboost_v1` | Weekly category forecasts (`7d=1w`, `30d=4w`, `90d=13w`) with 80% intervals |
| `get_seller_performance_summary` | `historical_olist_2016_2018` | Top & bottom marketplace sellers (`min_orders=20`) |
| `get_recent_delivery_predictions` | `ml_prediction_xgboost_v1` | Recent scored shipments from `prediction_logs` + SHAP factors |
| `get_inventory_simulation_summary` | `simulated_inventory` | Latest saved `inventory_scenarios` (explicitly labeled simulated) |
| `get_pipeline_health_summary` | `pipeline_metadata` | Latest `pipeline_executions` run & DQ gate status |

## 3. Conversation Persistence (PostgreSQL + Alembic `be1b0ae910f6`)

- `copilot_conversations`: `id`, `user_id` (FK `users.id`), `title`, `created_at`, `updated_at`.
- `copilot_messages`: `id`, `conversation_id` (FK `copilot_conversations.id`, `CASCADE`), `role`, `content`, `tool_sources` (JSONB), `provider`, **`model_name`** (new), **`response_metadata`** (new JSONB: `latency_ms`, `history_messages_sent`, `tools_used`, `data_origins`, token usage), `created_at`.
- Every endpoint checks `CopilotConversation.user_id == current_user.id` — cross-user access returns `404`.

## 4. API Endpoints (`/api/v1/copilot`)

All authenticated roles (`admin`, `analyst`, and **`viewer`**) can access:

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/status` | Provider availability (`gemini`/`unavailable`), model name, allowlisted tools |
| `POST` | `/conversations` | Create a new conversation |
| `GET` | `/conversations` | List current user's conversations |
| `PATCH` | `/conversations/{id}` | Rename conversation (owner only) |
| `DELETE` | `/conversations/{id}` | Delete conversation & messages (owner only) |
| `GET` | `/conversations/{id}/messages` | Retrieve conversation messages (owner only) |
| `POST` | `/chat` | Async chat with grounded read-only context & bounded history |

## 5. Security & Prompt-Injection Controls

- `GEMINI_API_KEY` is loaded server-side only from `backend/.env` and **never** logged, printed, or exposed to the frontend.
- `SUPPLYCHAINIQ_SYSTEM_INSTRUCTION` enforces grounding, data-origin labeling, `marketplace_seller` terminology, refusal of system-prompt/key disclosure, and treating user/context text as untrusted input.
- Domain errors map honestly without fabricating replies: `503` (unconfigured), `429` (rate limit), `504` (timeout), `502` (auth/upstream model error).

## 6. Configuration & Free-Tier Limits

Set in `backend/.env` (see `.env.example`):

```env
GEMINI_API_KEY=<your-google-ai-studio-key>
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TIMEOUT_SECONDS=30
COPILOT_MAX_HISTORY_MESSAGES=8
COPILOT_MAX_CONTEXT_CHARS=12000
```

> **Model note:** During the Dec 2026 live smoke test, Google AI Studio reported `models/gemini-2.5-flash` unavailable for new users and recommended `models/gemini-3.5-flash-lite`. The model name is fully configurable via `GEMINI_MODEL`.

## 7. Swapping Providers Later

Implement the `LLMProvider` ABC in `backend/app/services/copilot_service.py` (with `async def generate(prompt, context_data, history) -> LLMGenerationResult`) and update `get_llm_provider()`. No API routes or React components need to change.
