# Architecture

Covers the database schema, API endpoints, component boundaries, ingestion/retrieval flow, agent routing, the model toggle, security, and deployment topology.

## 1. Component boundaries

- **Frontend (Next.js)** — UI only; talks to the backend over HTTP. No direct DB or model access.
- **Backend API (FastAPI)** — owns sessions, chat, and health; the only writer to the database.
- **Agent layer** — pure orchestration: routes a message, decides whether to retrieve, calls a provider. No HTTP or persistence concerns.
- **RAG module** — ingestion, embedding, and retrieval; the only component that touches the vector store.
- **Provider adapter** — resolves and calls the active model; the only component that knows provider specifics.
- **Database (Postgres + pgvector, Supabase)** — single store for state and vectors.

```
Next.js ──HTTP──> FastAPI ──> Agent ──> Provider adapter ──> Groq | Ollama | Anthropic
                       │           └────> RAG ──> Postgres + pgvector
                       └──> Postgres (sessions, messages)
```

## 2. Database schema

**sessions** — `id` (uuid, pk), `user_id` (nullable), `title`, `provider`, `created_at`, `updated_at`.

**messages** — `id` (uuid, pk), `session_id` (fk → sessions, cascade delete), `role` (`user`|`assistant`), `content` (text), `citations` (json), `artifact` (json), `created_at`.

**document_chunks** — `id` (uuid, pk), `source` (episode folder), `episode_title`, `url`, `chunk_index` (int), `content` (text), `embedding` (`vector(384)`).

Postgres serves both persistence and retrieval, avoiding a second datastore. Citations/artifact are stored on the message so a reloaded conversation renders fully.

## 3. API endpoints

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/api/health` | — | status, database, provider, model, llm_reachable |
| GET | `/api/config` | — | provider, model, available_providers |
| POST | `/api/sessions` | `{user_id?, title?}` | session |
| GET | `/api/sessions` | — | session[] (recent first) |
| GET | `/api/sessions/{id}` | — | session + messages |
| DELETE | `/api/sessions/{id}` | — | 204 |
| POST | `/api/sessions/{id}/chat` | `{message, provider?}` | `{message, intent, provider, latency_ms}` |

Validation via Pydantic. Errors: 404 unknown session, 422 invalid input, 503 provider unreachable (with guidance), 500 unexpected (logged).

## 4. Ingestion / retrieval flow

**Ingestion** (`scripts/ingest.py`): walk episode transcripts → parse YAML frontmatter and validate `title` against `guest` (mislabeled episodes fall back to the guest name and drop the wrong URL) → chunk the body (~700 tokens, 100 overlap, word-based fallback if the tokenizer can't load) → embed on CPU (`BAAI/bge-small-en-v1.5`, 384-dim) → store chunks + vectors. `--reset` refreshes; `--limit` ingests a subset.

**Retrieval**: embed the query → cosine-distance nearest neighbors (`RAG_TOP_K`) via pgvector → cap each chunk in the prompt to bound latency → **relevance gate**: if the closest distance exceeds `RAG_MAX_DISTANCE`, treat as out-of-corpus and refuse rather than ground on loosely related text.

## 5. Agent routing

A keyword/anaphora router (no extra model call) picks an intent:

- **greeting / identity / thanks** → instant canned replies, no retrieval, no model call (prevents adopting a guest persona).
- **follow-up** (anaphoric or short transform, only with history) → answered from conversation history, no re-retrieval.
- **ship30 / artifact** → retrieve on topic, run the skill.
- **qa** → retrieve, gate, answer under a strict grounding prompt (scope-limited, exact-phrase refusal, no invented facts).

## 6. Model toggle

Groq and Ollama both speak the **OpenAI-compatible** Chat Completions API, so provider switching is only a change of base URL, key, and model — no application code changes. Anthropic is supported via its own SDK behind the same interface. `LLM_PROVIDER` or a per-request `provider` selects it; a resolver returns the client kind, endpoint, and model. Per-intent token budgets and capped context keep prompts small for local latency.

## 7. Security

- **Untrusted generated HTML** — sanitized with DOMPurify and rendered in a fully sandboxed iframe (`sandbox=""`: no scripts, same-origin, or network).
- **Secrets** — only via environment; nothing hard-coded or committed (`.env` is gitignored; `.env.example` documents keys).
- **Input validation** — typed request contracts; bounded message length.
- **Grounding as a safety property** — retrieval gate + generation-side refusal contract make off-topic input fail closed.
- **DB access** — parameterized via SQLAlchemy; Supabase connections require SSL.

## 8. Deployment topology

Docker Compose builds and runs **backend** and **frontend** containers. The backend connects out to **Supabase** (managed Postgres + pgvector) and to **Ollama on the host** (`host.docker.internal`, or the WSL gateway IP). Cloud inference (Groq) is a normal outbound HTTPS call. One command — `docker compose up -d --build` — brings up the stack; ingestion is a one-line script; `.env.example` documents every setting.

## 9. Key trade-offs

- **Custom agent loop instead of the named Agent SDK** — the chosen providers are OpenAI-compatible, not Anthropic-native; a thin loop over the same protocol was more reliable in the timebox and keeps the toggle trivial.
- **Retrieve-then-answer, not retrieval-as-a-tool** — small local models call tools unreliably; pre-retrieval keeps grounding deterministic.
- **CPU embeddings** — frees the GPU for generation and decouples retrieval from the provider toggle.