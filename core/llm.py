"""Thin wrapper around LLM providers. Routes through OpenRouter when configured,
falls back to Groq. Every other file talks to this."""
from __future__ import annotations

import base64
import json
import logging
import mimetypes
from pathlib import Path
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


# Models on Groq free tier (as of 2026): llama-3.3-70b, llama-3.1-8b-instant, mixtral-8x7b
DEFAULT_MODEL = "llama-3.3-70b-versatile"
FAST_MODEL = "llama-3.1-8b-instant"


def _openrouter_client():
    """Return an OpenRouterClient for text if configured, else None."""
    if settings.openrouter_api_key:
        from integrations.openrouter import OpenRouterClient
        return OpenRouterClient(model=settings.openrouter_llm_model)
    return None


def chat(messages: list[dict], model: str = DEFAULT_MODEL,
         temperature: float = 0.8, max_tokens: int = 1500) -> str:
    """Generic chat call. Tries OpenRouter first if configured, falls back to Groq."""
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

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    def _do_chat():
        resp = groq_client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content or ""

    return _do_chat()


def chat_json(messages: list[dict], model: str = DEFAULT_MODEL) -> Any:
    """Like chat() but parses the response as JSON. Tries OpenRouter first if configured."""
    raw = chat(messages, model=model, temperature=0.7)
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


def generate_single_caption(topic: str, platform: str) -> str:
    """Generate a caption for a single platform.

    Supported platforms: linkedin, facebook, instagram, tiktok, reddit.
    Falls back to multi-platform JSON extraction for legacy platforms (x).
    """
    msg_fn = prompts.single_caption_messages
    try:
        result = chat(msg_fn(topic, platform), temperature=0.8, max_tokens=1500)
        return result.strip().strip('"').strip("'")
    except Exception as e:
        log.warning(f"Single caption failed for {platform}, falling back: {e}")
        all_captions = generate_platform_captions(topic)
        return all_captions.get(platform, all_captions.get("linkedin", topic))


def generate_image_prompt(caption: str) -> str:
    return chat(prompts.image_prompt_messages(caption), model=FAST_MODEL,
                temperature=0.9, max_tokens=200).strip()


def generate_reply(caption: str, author: str, comment: str) -> str:
    return chat(prompts.reply_messages(caption, author, comment),
                model=FAST_MODEL, temperature=0.7, max_tokens=200).strip()


def generate_monthly_topics(n: int) -> list[tuple[int, str, str]]:
    """Returns list of (day_of_month, title, angle) tuples."""
    raw = chat(prompts.topic_messages(n), model=DEFAULT_MODEL,
               temperature=0.9, max_tokens=2000)
    parsed = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or ":" not in line or "|" not in line:
            continue
        day_str, rest = line.split(":", 1)
        title, angle = rest.split("|", 1)
        try:
            day = int(day_str.strip())
        except ValueError:
            continue
        parsed.append((day, title.strip(), angle.strip()))
    return parsed


def _image_data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    b64 = base64.standard_b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


@retry(stop=stop_after_attempt(2), wait=wait_exponential(min=2, max=10))
def describe_brand_image(path: Path) -> dict[str, Any]:
    """Fast vision extraction for brand bucket images.

    Uses OpenRouter if configured (stronger vision models), falls back to Groq.
    """
    if settings.openrouter_api_key:
        try:
            from integrations.openrouter import OpenRouterClient
            orc = OpenRouterClient()
            prompt = prompts.image_describe_messages()
            return orc.describe_image(path, prompt=prompt)
        except Exception as e:
            log.warning(f"OpenRouter vision failed, falling back to Groq: {e}")

    prompt = prompts.image_describe_messages()
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": _image_data_url(path)}},
            ],
        }
    ]
    raw = chat(messages, model=settings.vision_model, temperature=0.3, max_tokens=800)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip().rstrip("`").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        log.warning("Vision JSON parse failed — storing raw description")
        return {"description": raw, "colors": [], "tags": [], "use_cases": "", "visual_style": ""}


def propose_post_ideas(n: int, year: int, month: int) -> list[dict[str, Any]]:
    """Propose monthly ideas as JSON objects for team voting."""
    data = chat_json(prompts.idea_proposal_messages(n, year, month))
    if isinstance(data, dict) and "ideas" in data:
        data = data["ideas"]
    if not isinstance(data, list):
        raise RuntimeError(f"Expected JSON array of ideas, got: {type(data)}")
    return data
