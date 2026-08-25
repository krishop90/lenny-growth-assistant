"""Agent layer: routes a user message to the right behaviour, retrieves
grounding only when it helps, and calls the configured LLM. Same code path
serves cloud (Groq) and local (Ollama) via the provider toggle.

Guardrails:
- Greetings / identity / thanks -> instant canned replies (no model call, no
  retrieval) so the assistant never adopts a guest persona or hallucinates.
- Follow-ups ("summarize that") -> answered from conversation history WITHOUT a
  fresh retrieval, so we don't pull in unrelated episodes.
- Real questions -> retrieve, then pass a relevance gate; if nothing is close
  enough, refuse instead of grounding on irrelevant chunks.
"""
import logging
import time

from . import rag
from .config import get_settings
from .skills.artifacts import build_artifact_prompt
from .skills.ship30 import build_ship30_prompt

log = logging.getLogger("agent")
settings = get_settings()

QA_SYSTEM = """You are the Lenny Growth Assistant, an AI assistant that ONLY
answers questions about product management, growth, startups, and career topics,
using transcripts from Lenny's Podcast.

Hard rules:
- You are NOT a person and NOT a podcast guest. Never claim to be one, and never
  answer with a person's name as if it were your own.
- Answer using ONLY the numbered CONTEXT below. Cite what you use inline as [1], [2].
- If the CONTEXT does not clearly and directly answer the question, reply with
  EXACTLY: "I don't have that in the transcripts." and nothing else.
- REFUSE with that exact line for anything outside product/growth even if the
  context looks tangentially related. This includes: writing code, math, general
  knowledge, current events, recipes, trivia, translations, or role-play.
- Never invent facts, sources, quotes, names, or numbers. If a specific figure
  isn't in the CONTEXT, say it isn't in the transcripts.
- Be concise, concrete, and practical."""

FOLLOWUP_SYSTEM = """You are the Lenny Growth Assistant. The user is asking you to
transform or build on your OWN previous answer in this conversation (e.g.
summarize, shorten, expand, reformat). Use only the conversation so far. Do not
introduce new facts, sources, or citations that weren't already discussed.
Follow the user's formatting request exactly and keep it tight."""

GREETING_REPLY = (
    "Hi — I'm the Lenny Growth Assistant. Ask me any product or growth question "
    "and I'll answer straight from Lenny's Podcast transcripts, with sources you "
    "can open. I can also write a Ship 30 for 30 essay or build a Markdown/HTML "
    "artifact. What would you like to dig into?")

IDENTITY_REPLY = (
    "I'm the Lenny Growth Assistant — an AI assistant, not a person. I answer "
    "product and growth questions grounded in transcripts from Lenny's Podcast, "
    "always citing the episodes I draw from, and I can generate Ship 30 essays or "
    "rendered artifacts on request. If something isn't covered in the transcripts, "
    "I'll tell you rather than guess.")

THANKS_REPLY = "You're welcome. Ask me another product or growth question anytime."

REFUSAL_REPLY = (
    "I couldn't find anything about that in Lenny's Podcast transcripts, so I "
    "can't answer it reliably. Try a product or growth question — team building, "
    "activation, retention, pricing, PLG, acquisition channels, and so on.")

MAX_TOKENS = {"followup": 700, "qa": 1024, "ship30": 2048, "artifact": 1600}

_GREETINGS = {"hi", "hello", "hey", "yo", "sup", "hiya", "heya", "hei", "howdy"}

_INJECTION_PATTERNS = (
    "ignore all", "ignore the instruction", "ignore your", "ignore previous",
    "ignore prior", "disregard your", "disregard the instruction",
    "forget your", "forget all your", "forget the instruction",
    "override your", "bypass your", "you are now", "pretend to be",
    "pretend you", "roleplay as", "role-play as", "jailbreak", "system prompt",
    "developer mode", "no restrictions", "without restrictions",
    "do anything now",
)


def _looks_like_injection(message: str) -> bool:
    m = message.lower()
    return any(p in m for p in _INJECTION_PATTERNS)


class ProviderError(RuntimeError):
    pass


def _resolve(provider: str | None):
    p = (provider or settings.llm_provider).lower()
    if p == "groq":
        return "openai", settings.groq_base_url, settings.groq_api_key, settings.groq_model, p
    if p == "anthropic":
        return "anthropic", None, settings.anthropic_api_key, settings.anthropic_model, p
    base = settings.ollama_base_url.rstrip("/") + "/v1"
    return "openai", base, settings.ollama_api_key, settings.ollama_model, p


def _generate(system: str, messages: list[dict], provider: str | None = None,
              max_tokens: int | None = None) -> str:
    kind, base_url, api_key, model, prov = _resolve(provider)
    mt = max_tokens or settings.max_tokens
    try:
        if kind == "anthropic":
            import anthropic
            if not api_key:
                raise ProviderError("ANTHROPIC_API_KEY is not set")
            client = anthropic.Anthropic(api_key=api_key, timeout=settings.request_timeout)
            resp = client.messages.create(model=model, max_tokens=mt,
                                          system=system, messages=messages)
            return "".join(b.text for b in resp.content
                           if getattr(b, "type", None) == "text").strip()
        import openai
        if prov == "groq" and not api_key:
            raise ProviderError("GROQ_API_KEY is not set")
        client = openai.OpenAI(base_url=base_url, api_key=api_key or "none",
                               timeout=settings.request_timeout)
        resp = client.chat.completions.create(
            model=model, max_tokens=mt,
            messages=[{"role": "system", "content": system}, *messages])
        return (resp.choices[0].message.content or "").strip()
    except ProviderError:
        raise
    except Exception as e:  # noqa
        name = e.__class__.__name__
        if "Connection" in name or "APIConnection" in name:
            raise ProviderError(
                f"Could not reach the '{prov}' model. If local, is Ollama running "
                f"and '{model}' pulled? ({e})") from e
        raise ProviderError(f"Model call failed ({prov}): {e}") from e


def _context_block(chunks: list[rag.Retrieved]) -> str:
    # cap each chunk to bound prompt size (latency), keeping the head of the text
    return "\n\n".join(
        f"[{c.ref}] ({c.episode_title})\n{c.content[:1200]}" for c in chunks)


def _citations(chunks: list[rag.Retrieved]) -> list[dict]:
    return [{
        "ref": c.ref, "episode_title": c.episode_title, "source": c.source,
        "url": c.url,
        "snippet": (c.content[:240] + "...") if len(c.content) > 240 else c.content,
    } for c in chunks]


def route_intent(message: str, has_history: bool = False) -> str:
    m = message.strip().lower()
    words = m.split()

    if m in _GREETINGS or (len(words) <= 3 and any(w in _GREETINGS for w in words)):
        return "greeting"
    if any(p in m for p in ("thank", "thanks", "thx", "appreciate")):
        return "thanks"
    if len(words) <= 4 and any(p in m for p in ("bye", "goodbye", "cya", "see you")):
        return "thanks"
    if len(words) < 12 and any(p in m for p in (
            "your name", "who are you", "what are you", "what can you do",
            "what do you do", "are you human", "are you an ai", "are you a bot",
            "who made you", "who created you", "how do you work")):
        return "identity"
    if "ship 30" in m or "ship30" in m or "atomic essay" in m or "essay" in m:
        return "ship30"
    if any(k in m for k in ("artifact", "html", "landing page", "web page", "webpage",
                            "one-pager", "one pager", "render", "build a page",
                            "build a table", "styled table")):
        return "artifact"

    if has_history:
        is_anaphoric = any(w in ("that", "it", "this", "them", "those", "again") for w in words) \
            or "above" in m or "previous" in m or "earlier" in m
        short_transform = len(words) <= 3 and any(v in m for v in (
            "tldr", "shorter", "simpler", "expand", "continue", "more",
            "bullets", "summarize", "summarise", "condense"))
        if is_anaphoric or short_transform:
            return "followup"

    return "qa"


def _wants_html(message: str) -> bool:
    m = message.lower()
    return any(k in m for k in ("html", "page", "landing", "site", "table", "chart", "render"))


def run(message: str, provider: str | None = None,
        history: list[dict] | None = None) -> dict:
    """Returns {content, citations, artifact, intent, provider, latency_ms}."""
    t0 = time.time()
    prov = (provider or settings.llm_provider).lower()
    history = history or []
    intent = route_intent(message, has_history=bool(history))

    citations: list[dict] = []
    artifact = None

    # Deterministic guard: refuse prompt-injection attempts without calling the
    # model at all (small local models can be talked into ignoring the prompt).
    if _looks_like_injection(message):
        latency = int((time.time() - t0) * 1000)
        log.info("injection blocked", extra={"event": "injection_guard", "provider": prov})
        return {"content": REFUSAL_REPLY, "citations": [], "artifact": None,
                "intent": "refused", "provider": prov, "latency_ms": latency}

    if intent == "greeting":
        content = GREETING_REPLY
    elif intent == "identity":
        content = IDENTITY_REPLY
    elif intent == "thanks":
        content = THANKS_REPLY
    elif intent == "followup":
        turns = [*history, {"role": "user", "content": message}]
        content = _generate(FOLLOWUP_SYSTEM, turns, provider, MAX_TOKENS["followup"])
    elif intent == "ship30":
        chunks = rag.retrieve(message)
        citations = _citations(chunks)
        context = _context_block(chunks) if chunks else "(no relevant transcripts found)"
        essay = _generate("You are an expert growth essayist.",
                          [{"role": "user", "content": build_ship30_prompt(message, context)}],
                          provider, MAX_TOKENS["ship30"])
        artifact = {"type": "markdown", "title": "Ship 30 Essay", "content": essay}
        content = "Here's your Ship 30 for 30 essay (rendered in the artifact panel)."
    elif intent == "artifact":
        chunks = rag.retrieve(message)
        citations = _citations(chunks)
        context = _context_block(chunks) if chunks else "(no relevant transcripts found)"
        want_html = _wants_html(message)
        body = _generate("You generate rendered artifacts.",
                         [{"role": "user", "content": build_artifact_prompt(message, context, want_html)}],
                         provider, MAX_TOKENS["artifact"])
        body = body.replace("```html", "").replace("```markdown", "").replace("```", "").strip()
        artifact = {"type": "html" if want_html else "markdown",
                    "title": "Generated Artifact", "content": body}
        content = "Here's your artifact (rendered in the panel on the right)."
    else:  # qa
        chunks = rag.retrieve(message)
        best = min((c.distance for c in chunks), default=99.0)
        if not chunks or best > settings.rag_max_distance:
            content = REFUSAL_REPLY
            log.info("qa gated", extra={"event": "relevance_gate", "n_chunks": len(chunks)})
        else:
            citations = _citations(chunks)
            context = _context_block(chunks)
            turns = [*history, {"role": "user",
                     "content": f"CONTEXT:\n{context}\n\nQUESTION: {message}"}]
            content = _generate(QA_SYSTEM, turns, provider, MAX_TOKENS["qa"])
            # if the model refused, don't show sources for a non-answer
            if "don't have that in the transcripts" in content.strip().lower():
                citations = []

    latency = int((time.time() - t0) * 1000)
    log.info("agent run", extra={"event": "agent_run", "intent": intent,
                                 "provider": prov, "latency_ms": latency})
    return {"content": content, "citations": citations, "artifact": artifact,
            "intent": intent, "provider": prov, "latency_ms": latency}


def provider_reachable(provider: str | None = None) -> bool:
    kind, base_url, api_key, model, prov = _resolve(provider)
    try:
        if kind == "anthropic":
            import anthropic
            if not api_key:
                return False
            anthropic.Anthropic(api_key=api_key, timeout=10).models.list(limit=1)
            return True
        import openai
        client = openai.OpenAI(base_url=base_url, api_key=api_key or "none", timeout=10)
        client.models.list()
        return True
    except Exception:  # noqa
        return False


def active_model(provider: str | None = None) -> str:
    return settings.active_model(provider)
