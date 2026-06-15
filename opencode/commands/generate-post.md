---
name: generate-post
description: Generate a social media post for any topic. Creates platform-specific captions (X, LinkedIn, Instagram, TikTok) using the brand voice.
---

# generate-post

Generate a social media post for a given topic.

## Usage

```
generate-post <topic> [--platform <platform>]
```

## Arguments

- `topic` (required) — The topic, angle, or hook for the post
- `--platform` (optional) — Target platform: `x`, `linkedin`, `instagram`, `tiktok`, or `all` (default)

## Examples

```
generate-post "Why Shariah-compliant ETFs outperform during rate cuts" --platform linkedin
generate-post "Ramadan financial planning tips"
```

## See also

- `research-topic` — Research a topic before generating
- `monthly-status` — Check current month's plan
