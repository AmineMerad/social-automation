"""Thin wrapper around LLM providers. Routes through OpenRouter when configured,
falls back to Groq. Every other file talks to this."""
from __future__ import annotations

import json
import logging
from typing import Any

from groq import Groq
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import settings
from core import prompts

log = logging.getLogger(__name__)

_client: Groq | None = None


def client() -> Groq:
    global _client
    if _client is None:
        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY missing — fill .env first")
        _client = Groq(api_key=settings.groq_api_key)
    return _client


# Models on Groq free tier (2026 lineup — llama-3.3 was retired)
DEFAULT_MODEL = "openai/gpt-oss-120b"
FAST_MODEL = "openai/gpt-oss-20b"


def _openrouter_client():
    """Return an OpenRouterClient for text if configured, else None."""
    if settings.openrouter_api_key:
        from integrations.openrouter import OpenRouterClient
        return OpenRouterClient(model=settings.openrouter_llm_model)
    return None


def chat(messages: list[dict], model: str = DEFAULT_MODEL,
         temperature: float = 0.8, max_tokens: int = 4000) -> str:
    """Generic chat call. Tries OpenRouter first if configured, falls back to Groq.

    Default max_tokens is generous because the current Groq models are
    reasoning models: their thinking phase consumes the budget before the
    answer is written, so a tight cap yields empty or truncated content."""
    log.info(f"LLM call: model={model} messages={len(messages)}")

    orc = _openrouter_client()
    if orc:
        try:
            return orc.chat(messages, temperature=temperature, max_tokens=max_tokens)
        except Exception as e:
            log.warning(f"OpenRouter chat failed, falling back to Groq: {e}")

    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY missing — fill .env")

    groq_client = client()

    @retry(stop=stop_after_attempt(5), wait=wait_exponential(min=5, max=45))
    def _do_chat():
        resp = groq_client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content or ""

    return _do_chat()


def chat_json(messages: list[dict], model: str = DEFAULT_MODEL, temperature: float = 0.7) -> Any:
    """Like chat() but parses the response as JSON. Tries OpenRouter first if configured."""
    raw = chat(messages, model=model, temperature=temperature)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip().rstrip("`").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        log.error(f"JSON parse failed. Raw:\n{raw}")
        raise


# ---- Domain-specific helpers ----

def generate_platform_captions(topic: str) -> dict[str, str]:
    """Returns dict with keys x, linkedin, instagram, tiktok."""
    return chat_json(prompts.caption_messages(topic))


def propose_post_ideas(n: int, year: int, month: int) -> list[dict[str, Any]]:
    """Propose monthly content ideas as JSON objects for team voting."""
    data = chat_json(prompts.idea_proposal_messages(n, year, month))
    if isinstance(data, dict) and "ideas" in data:
        data = data["ideas"]
    if not isinstance(data, list):
        raise RuntimeError(f"Expected JSON array of ideas, got: {type(data)}")
    return data
