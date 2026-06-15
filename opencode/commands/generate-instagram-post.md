---
name: generate-instagram-post
description: Generate an Instagram post. Visual-first (800-1500 chars) with image, carousel, or Reel. Storytelling caption with 5-10 hashtags.
---

# generate-instagram-post

Generate an Instagram post with a visual-first approach. The image is the star, the caption earns the engagement.

## Usage

```
generate-instagram-post <topic> [--media image|carousel|reel|none]
```

## Arguments

- `topic` (required) — The post idea or story angle
- `--media` (optional) — Media type: `image` (default, 1080×1080), `carousel` (multi-slide), `reel` (short video), or `none`

## Platform Rules

- 800–1500 characters, storytelling tone
- First line is the hook
- Line breaks every 1–2 sentences
- 5–10 hashtags at the end
- Emojis OK when they do narrative work
- Speak directly to the reader ("you")

## Examples

```
generate-instagram-post "A day in the life of a Shariah compliance analyst"
generate-instagram-post "Carousel: 5 halal investing myths debunked" --media carousel
```
