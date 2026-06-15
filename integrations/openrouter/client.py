"""OpenRouter client — multi-model vision and LLM access.

Polls models via OpenRouter's unified API. Supports vision, text, and
JSON-mode. Used primarily for brand image analysis at scale.

Usage:
    from integrations.openrouter import OpenRouterClient
    orc = OpenRouterClient()
    meta = orc.describe_image("https://example.com/image.png")
    text = orc.chat("Write a caption about...")
"""
from __future__ import annotations

import base64
import json
import logging
import mimetypes
from pathlib import Path
from typing import Any

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import settings

log = logging.getLogger(__name__)

OPENROUTER_BASE = "https://openrouter.ai/api/v1"


class OpenRouterError(RuntimeError):
    pass


class OpenRouterClient:
    """OpenRouter API client — unified access to 200+ models."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ):
        self.api_key = api_key or settings.openrouter_api_key
        self.model = model or settings.openrouter_vision_model
        if not self.api_key:
            raise OpenRouterError("OPENROUTER_API_KEY missing — fill .env")

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/social-automation",
            "X-Title": "Social Automation",
        }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=15))
    def chat(
        self,
        messages: list[dict],
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 1500,
        response_format: dict | None = None,
    ) -> str:
        """Generic chat completion. Returns the assistant text."""
        body: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            body["response_format"] = response_format

        resp = requests.post(
            f"{OPENROUTER_BASE}/chat/completions",
            headers=self._headers(),
            json=body,
            timeout=120,
        )
        if not resp.ok:
            raise OpenRouterError(
                f"OpenRouter {resp.status_code}: {resp.text[:300]}"
            )
        data = resp.json()
        choice = data.get("choices", [{}])[0]
        return (choice.get("message") or {}).get("content", "")

    def chat_json(
        self,
        messages: list[dict],
        model: str | None = None,
    ) -> Any:
        """Chat completion with JSON mode."""
        raw = self.chat(
            messages,
            model=model,
            response_format={"type": "json_object"},
        )
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```", 2)[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip().rstrip("`").strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            log.warning(f"OpenRouter JSON parse failed, raw:\n{raw[:200]}")
            return {"description": raw}

    def _image_data_url(self, image: str | Path) -> str:
        """Convert a local path or URL to a data URL for vision models."""
        if isinstance(image, Path) or (
            isinstance(image, str) and not image.startswith(("http://", "https://", "data:"))
        ):
            path = Path(image)
            mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
            b64 = base64.standard_b64encode(path.read_bytes()).decode("ascii")
            return f"data:{mime};base64,{b64}"
        return image

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(min=2, max=10))
    def describe_image(
        self,
        image: str | Path,
        prompt: str | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        """Vision: describe an image. Returns structured metadata.

        Default prompt extracts: description, colors, tags, use_cases, visual_style.
        """
        user_prompt = prompt or (
            "Analyze this brand reference image. "
            "Return strictly valid JSON with keys: "
            "description (2-3 sentences), colors (array of hex codes), "
            "tags (array of 5-8 short tags), visual_style (one line), "
            "use_cases (1-2 sentences when to reuse this image in social posts). "
            "No religious iconography praise. Flag if off-brand."
        )
        image_url = self._image_data_url(image)

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url, "detail": "auto"},
                    },
                ],
            }
        ]
        return self.chat_json(messages, model=model)

    def analyze_images_batch(
        self,
        images: list[str | Path],
        prompt: str | None = None,
        model: str | None = None,
    ) -> list[dict[str, Any]]:
        """Analyze multiple images in sequence. Returns list of metadata dicts."""
        results = []
        for img in images:
            try:
                meta = self.describe_image(img, prompt=prompt, model=model)
                results.append(meta)
            except Exception as e:
                log.warning(f"OpenRouter vision failed for {img}: {e}")
                results.append({"error": str(e)})
        return results
