---
name: generate-reddit-post
description: Generate a Reddit post. Community-aware, discussion-focused (1000-2000 chars). No hashtags. Choose text, link, or image post type.
---

# generate-reddit-post

Generate an authentic Reddit post for a specific subreddit and post type.

## Usage

```
generate-reddit-post <topic> --subreddit <name> [--type text|link|image]
```

## Arguments

- `topic` (required) — The post title or idea
- `--subreddit` (required) — Target subreddit (e.g., "halalinvesting", "fintech", "SaaS")
- `--type` (optional) — Post type: `text` (default, self-post), `link`, or `image`

## Platform Rules

- 1000–2000 characters for text posts
- Title: 50–120 characters, specific, curiosity-gap
- No hashtags. No emojis (unless subreddit culture expects them).
- Lead with value. Redditors smell ads.
- For SaaS: frame as "I built X" or "We found Y" or AMA-style
- Respond to comments after posting

## Examples

```
generate-reddit-post "What's the biggest misconception about halal investing?" --subreddit halalinvesting
generate-reddit-post "I built an open-source tool that screens stocks for Shariah compliance" --subredredit SaaS --type text
```
