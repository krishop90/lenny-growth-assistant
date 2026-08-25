# Lenny Growth Assistant

A full-stack conversational assistant that answers product and growth questions **grounded in transcripts from Lenny's Podcast**, with citations you can open. It also generates Ship 30 for 30 essays and rendered artifacts (Markdown / sandboxed HTML), runs on either a **cloud** model (Groq) or a **local** model (Ollama) via a no-code-change toggle, and starts with a single command.

## What it does

- **Grounded Q&A** — retrieves the most relevant transcript passages and answers only from them, citing each source episode with a link.
- **Guardrails** — refuses anything outside product/growth (code, trivia, recipes, role-play, prompt-injection) and never adopts a podcast guest's identity or invents facts.
- **Follow-ups** — preserves conversation context ("summarize that in 3 bullets") without re-retrieving unrelated material.
- **Ship 30 essays** — a dedicated skill that writes ~1,250-word atomic essays against encoded Ship 30 principles, rendered in an artifact panel.
- **Artifacts** — generates Markdown or self-contained HTML, rendered in a fully sandboxed viewer.
- **Provider toggle** — switch Groq (cloud) ↔ Ollama (local) live from the UI or via one env var.

## Architecture at a glance

- **Frontend** — Next.js 14 + React + Tailwind. Split-view chat + artifact panel, session sidebar, light/dark themes.
- **Backend** — FastAPI. Session, chat, and health endpoints with typed contracts and structured errors.
- **Agent layer** — intent router → retrieval (when useful) → provider-agnostic LLM call.
- **Retrieval** — CPU embeddings (fastembed, BAAI/bge-small-en-v1.5) stored in Postgres + pgvector.
- **Database** — Postgres (Supabase) holds sessions, messages, and the vector index in one place.
- **Providers** — Groq and Ollama share one OpenAI-compatible code path; Anthropic is available as an option.

## Tech stack

FastAPI · SQLAlchemy 2 · Postgres + pgvector (Supabase) · fastembed · Groq / Ollama (OpenAI-compatible) · Next.js 14 · Tailwind · Docker Compose.

## Prerequisites

- Docker Desktop
- A Supabase project (free tier) with the `vector` extension enabled
- A Groq API key (cloud path) and/or Ollama installed locally (local path)

## Quickstart

```bash
# 1. configure
cp .env.example .env          # then fill in the values (see Configuration)

# 2. start the stack (backend + frontend)
docker compose up -d --build

# 3. ingest transcripts (start small; --limit keeps it fast)
docker compose exec backend python -m scripts.ingest \
  --path /data/transcripts/episodes --limit 40 --reset
```

Open **http://localhost:3000** for the app and **http://localhost:8000/docs** for the API.

## Configuration

All configuration is via `.env` (see `.env.example`). Key values:

| Variable | Purpose |
|---|---|
| `LLM_PROVIDER` | `groq` (cloud) or `ollama` (local) |
| `GROQ_API_KEY` / `GROQ_MODEL` | cloud provider + model (`openai/gpt-oss-20b`) |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | local endpoint + model (`qwen2.5:3b`) |
| `DATABASE_URL` | Supabase connection string (see below) |
| `RAG_TOP_K` / `RAG_MAX_DISTANCE` | retrieval breadth + relevance gate |

### Supabase connection string

Use the **Session pooler** string (Dashboard → Project Settings → Database → Connection string), then:

1. change `postgresql://` to `postgresql+psycopg://`
2. append `?sslmode=require`

```
DATABASE_URL=postgresql+psycopg://postgres.<REF>:<PASSWORD>@aws-0-<REGION>.pooler.supabase.com:5432/postgres?sslmode=require
```

Enable the extension once: Dashboard → Database → Extensions → enable **vector**.

### Local model (Ollama)

The backend runs in Docker and reaches Ollama on the host. Ollama must listen on all interfaces:

```
# set once, then restart Ollama
OLLAMA_HOST=0.0.0.0:11434
ollama pull qwen2.5:3b
```

On Docker Desktop the container reaches the host via `host.docker.internal`. On some WSL2 setups this maps to the wrong interface — use the WSL gateway IP instead (`ip route | grep default`) and set `OLLAMA_BASE_URL=http://<gateway-ip>:11434`.

## Ingestion

`scripts/ingest.py` walks a directory of episode transcripts, parses YAML frontmatter (validating the title against the `guest` field to catch mislabeled episodes), chunks the body, embeds on CPU, and stores vectors in Postgres. Re-run with `--reset` to refresh; use `--limit N` for a quick subset.

## API reference

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | DB + provider status |
| GET | `/api/config` | active provider/model |
| POST | `/api/sessions` | create a session |
| GET | `/api/sessions` | list sessions |
| GET | `/api/sessions/{id}` | session + messages |
| DELETE | `/api/sessions/{id}` | delete a session |
| POST | `/api/sessions/{id}/chat` | send a message, get a grounded reply |

## Testing

```bash
docker compose exec backend python -m pytest -q
```

20 tests cover intent routing and guardrails, chunking and frontmatter validation, provider resolution, and API contracts/error handling.

## Project structure

```
backend/    FastAPI app, agent, RAG, skills, tests, ingest
frontend/   Next.js app (chat + artifact viewer + sessions)
docker-compose.yml, .env.example
```

## Troubleshooting

- **`password authentication failed for user "postgres"`** — the Supabase pooler user must include the project ref (`postgres.<REF>`); re-copy the Session pooler string.
- **`llm_reachable: false` on local** — Ollama isn't on `0.0.0.0`, or the container is using the wrong host IP (see Local model).
- **Groq `provider must be ...` 422** — model names changed; use `openai/gpt-oss-20b`.
- **Ingest reports 0 files** — the transcripts aren't mounted at `/data/transcripts/episodes`; check the compose volume.
- **A real question gets refused** — raise `RAG_MAX_DISTANCE` slightly (e.g. `0.7`) and restart the backend.

## Included vs. intentionally excluded

**Included:** grounded RAG with a relevance gate, scope + injection guardrails, follow-up context, Ship 30 skill, sandboxed artifact viewer, cloud/local toggle, sessions with delete, structured logging, resilient error handling, tests, one-command startup.

**Intentionally excluded (with reason):** streaming responses (added latency/complexity for marginal demo value on a slow local model), auth/multi-tenant users (out of scope for the exercise), and citation de-duplication (kept per-chunk so inline `[n]` markers stay aligned with the grounding).