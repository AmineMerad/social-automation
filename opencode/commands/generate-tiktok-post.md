---
name: generate-tiktok-post
description: Generate a TikTok post. Short caption (≤300 chars) for a 9:16 video. Hook-driven, trend-aware, with 3-5 hashtags.
---

# generate-tiktok-post

Generate a TikTok caption + video concept optimized for the For You Page.

## Usage

```
generate-tiktok-post <topic> [--media video|image|none]
```

## Arguments

- `topic` (required) — The video concept or hook
- `--media` (optional) — Media type: `video` (default, 9:16, 30-60s), `image`, or `none`

## Platform Rules

- ≤ 300 characters for the caption
- First 1–2 lines readable without tapping "more"
- 3–5 hashtags — trending + niche combos
- The video is the star, caption earns the watch
- Educational: "POV:", "Here's why…", "Wait until you see…"

## Examples

```
generate-tiktok-post "POV: you just found out your 401k has riba"
generate-tiktok-post "3 halal investing apps compared in 60 seconds" --media video
```
