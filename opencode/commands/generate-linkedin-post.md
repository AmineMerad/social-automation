---
name: generate-linkedin-post
description: Generate a LinkedIn post. Professional long-form content (600-1200 chars) with image, hashtags, and engagement hook.
---

# generate-linkedin-post

Generate a professional LinkedIn post optimized for the algorithm and audience.

## Usage

```
generate-linkedin-post <topic> [--media image|document|none]
```

## Arguments

- `topic` (required) — The post topic, angle, or insight
- `--media` (optional) — Media type: `image` (default, 1200×627), `document`, or `none`

## Platform Rules

- 600–1200 characters
- Open with insight, not greeting
- 3–5 hashtags at the end
- End with a question or concrete takeaway
- Professional but human — not corporate

## Examples

```
generate-linkedin-post "Why halal portfolios outperformed in Q2 2026"
generate-linkedin-post "5 things I learned building a fintech" --media document
```
