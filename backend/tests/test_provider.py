"""Provider resolution: correct kind/base_url/model per provider (no network)."""
import os
os.environ["GROQ_API_KEY"] = "test-key"
from app.agent import _resolve


def test_groq_resolves_to_openai_kind():
    kind, base_url, key, model, prov = _resolve("groq")
    assert kind == "openai"
    assert base_url.endswith("groq.com/openai/v1")
    assert prov == "groq"


def test_ollama_uses_openai_v1_endpoint():
    kind, base_url, key, model, prov = _resolve("ollama")
    assert kind == "openai"
    assert base_url.endswith("/v1")
    assert prov == "ollama"


def test_anthropic_kind():
    kind, base_url, key, model, prov = _resolve("anthropic")
    assert kind == "anthropic"
    assert prov == "anthropic"
