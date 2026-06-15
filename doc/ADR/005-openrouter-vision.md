# ADR-005: OpenRouter Vision API

## Status

Accepted

## Context

The brand bucket pipeline uses vision models to extract descriptions, tags, and design patterns from reference images. Requirements:

1. **Multi-model access** — try different vision models (GPT-4o, Claude 3.5 Sonnet) without changing infrastructure
2. **Batch analysis** — process hundreds of brand images for consistent tagging
3. **Fallback chain** — if primary vision model fails, fall back gracefully
4. **Single API key** — one provider for multiple model families
5. **Local image support** — encode local files as data URIs for API transport

## Decision

Use OpenRouter as the primary vision API for brand image analysis:

- **Endpoint**: `https://openrouter.ai/api/v1/chat/completions`
- **SDK**: Plain `requests` (no heavy SDK dependency)
- **Default model**: `openai/gpt-4o` (configurable via `OPENROUTER_VISION_MODEL`)
- **Fallback**: if `OPENROUTER_API_KEY` is not set, fall back to Groq vision (`llama-3.2-11b-vision-preview`)
- **Batch support**: `analyze_images_batch()` for parallel analysis
- **Image transport**: data URIs for local files, direct URLs for remote images
- **Headers**: `HTTP-Referer` and `X-Title` set for model provider telemetry

The `OpenRouterClient` class in `integrations/openrouter/client.py` implements:

| Method | Purpose |
|--------|---------|
| `chat(messages)` | Standard chat completion |
| `chat_json(messages)` | JSON-mode completion with markdown fence removal |
| `describe_image(path)` | Single image description |
| `analyze_images_batch(paths)` | Parallel batch analysis |

## Rationale

- **OpenRouter vs direct API keys**: One key for GPT-4o, Claude, Gemini, Llama — no per-provider signup or billing
- **OpenRouter vs Groq vision**: Groq vision is limited to Llama models; OpenRouter offers GPT-4o (best-in-class vision) and Claude 3.5 Sonnet (strong for design analysis)
- **No SDK**: `requests` already a dependency; OpenRouter's REST API is standard OpenAI-compatible
- **Data URIs**: No need to host images publicly just for API analysis; works entirely offline

## Consequences

- Requires OpenRouter account and API key (free credits available)
- OpenRouter adds ~10-20% latency overhead vs direct API calls (proxy routing)
- Image data URIs increase request size — large batches may hit payload limits
- JSON mode output needs markdown fence stripping (handled in `chat_json()`)
- Rate limits depend on the underlying model provider, not OpenRouter itself

## Future

- Replace Higgsfield image generation with OpenRouter-served models (Flux, DALL-E 3)
- Use OpenRouter text models as Groq fallback for LLM calls
- Add image analysis caching to avoid re-processing unchanged assets
- Explore model routing based on image type (design → Claude, realism → GPT-4o)
