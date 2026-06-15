---
name: generate-post
description: Generate a post for any social platform. Use platform-specific commands (generate-linkedin-post, generate-instagram-post, etc.) for targeted creation with media options.
---

# generate-post

Generate a post for a specific social platform. This is the generic entry point — prefer platform-specific commands for richer options.

## Usage

```
generate-post <topic> --platform linkedin|facebook|instagram|tiktok|reddit
```

## Arguments

- `topic` (required) — The post topic or angle
- `--platform` (required) — Target platform

## Platform Commands (recommended)

For full control with media options, use:

| Command | Description |
|---------|-------------|
| `generate-linkedin-post` | Professional long-form, 600-1200 chars, image/document |
| `generate-facebook-post` | Conversational, 300-800 chars, image/video/carousel |
| `generate-instagram-post` | Visual-first, 800-1500 chars, image/carousel/reel |
| `generate-tiktok-post` | Short caption, ≤300 chars, 9:16 video |
| `generate-reddit-post` | Community discussion, 1000-2000 chars, text/link/image |
