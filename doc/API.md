# API Contract — Dashboard Frontend

Base URL: `http://localhost:8000/api` (development)
Protocol: REST over JSON

## Authentication

All endpoints require `Authorization: Bearer {API_KEY}` header.
API key configured server-side via `DASHBOARD_API_KEY` env var (TODO).

---

## Resources

### `Post` — central entity

```json
{
  "id": 42,
  "status": "video_ready",
  "created_at": "2026-06-15T10:30:00Z",
  "scheduled_for": "2026-07-01T09:00:00Z",
  "published_at": null,

  "topic": "Why halal investing outperforms",
  "caption": "Base caption text...",
  "image_path": "/assets/post_42_master.png",
  "video_path": "/assets/post_42_tiktok.mp4",
  "video_url": "https://pub-xxxxx.r2.dev/generated/videos/post_42.mp4",

  "platforms": {
    "x": {
      "text": "Punchy 280-char version...",
      "status": "published",
      "post_url": "https://x.com/handle/status/123",
      "error": null
    },
    "linkedin": {
      "text": "Professional 800-char version...",
      "status": "pending",
      "post_url": null,
      "error": null
    },
    "instagram": {
      "text": "Storytelling caption...",
      "status": "failed",
      "post_url": null,
      "error": "Media upload failed: file too large"
    },
    "tiktok": {
      "text": "Short hook...",
      "status": "published",
      "post_url": "https://tiktok.com/@handle/video/456",
      "error": null
    }
  }
}
```

### Status state machine

```
DRAFT ──generate-video──→ VIDEO_PENDING ──→ VIDEO_GENERATING ──→ VIDEO_READY
                                  ↓ (failure)                         ↓
                                                            publish / schedule
                                                               ↓        ↓
                                                          PUBLISHING  SCHEDULED
                                                               ↓
                                                     PUBLISHED / FAILED
                                                          (per platform)
```

Status values:
- `draft` — post created, no video yet
- `video_pending` — video generation queued
- `video_generating` — video being generated (poll for updates)
- `video_ready` — video ready, can publish
- `video_failed` — video generation failed
- `scheduled` — scheduled for future publish
- `publishing` — being published now
- `published` — live on platform
- `failed` — publish error

---

## Endpoints

### Posts

#### `GET /posts`

List all posts, newest first.

**Query params:**

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `status` | string | — | Filter: `draft`, `video_ready`, `published`, `failed` |
| `platform` | string | — | Filter by platform status (`x`, `linkedin`, `instagram`, `tiktok`) |
| `scheduled` | boolean | — | Only scheduled posts |
| `page` | int | 1 | Page number |
| `per_page` | int | 20 | Items per page (max 100) |
| `q` | string | — | Search topic/caption |

**Response `200`:**

```json
{
  "data": [
    { /* Post */ },
    { /* Post */ }
  ],
  "meta": {
    "page": 1,
    "per_page": 20,
    "total": 156,
    "total_pages": 8
  }
}
```

#### `GET /posts/:id`

Get a single post with full platform details.

**Response `200`:** `{ /* Post */ }`

**Response `404`:** `{ "error": "Post not found" }`

#### `POST /posts`

Create a new post from a topic. Triggers caption generation and starts video generation.

**Request:**

```json
{
  "topic": "Why halal ETFs beat mutual funds",
  "scheduled_for": "2026-07-05T09:00:00Z"
}
```

`scheduled_for` is optional. If omitted, post is draft-only.

**Response `201`:**

```json
{
  "data": {
    "id": 43,
    "status": "video_pending",
    "topic": "Why halal ETFs beat mutual funds",
    "scheduled_for": "2026-07-05T09:00:00Z",
    "platforms": {
      "x": { "text": "...", "status": "draft" },
      "linkedin": { "text": "...", "status": "draft" },
      "instagram": { "text": "...", "status": "draft" },
      "tiktok": { "text": "...", "status": "draft" }
    }
  }
}
```

#### `PATCH /posts/:id`

Update post metadata: caption overrides, schedule, topic.

**Request:**

```json
{
  "scheduled_for": "2026-07-10T09:00:00Z",
  "caption": "Override base caption...",
  "platforms": {
    "x": { "text": "Override x text..." }
  }
}
```

**Response `200`:** `{ /* Post */ }`

#### `DELETE /posts/:id`

Remove a post (only if not published on any platform).

**Response `204`:** No content

**Response `409`:**

```json
{ "error": "Cannot delete post #42 — already published on x, tiktok" }
```

---

### Video Generation

#### `POST /posts/:id/generate-video`

Start video generation for a post via Higgsfield.

**Request:**

```json
{
  "model": "higgsfield-ai/dop/standard/image-to-video"
}
```

`model` is optional (uses default from .env).

**Response `202`:**

```json
{
  "data": {
    "id": 43,
    "status": "video_generating",
    "message": "Video generation started"
  }
}
```

#### `GET /posts/:id/generation-status`

Check video generation status.

**Response `200`:**

```json
{
  "data": {
    "status": "video_ready",
    "video_path": "/assets/post_43.mp4",
    "video_url": "https://pub-xxxxx.r2.dev/generated/videos/post_43.mp4",
    "duration_seconds": 15,
    "generated_at": "2026-06-15T10:35:00Z"
  }
}
```

Status transitions: `video_pending` → `video_generating` → `video_ready` / `video_failed`

---

### Publishing

#### `GET /platforms`

List connected platforms and their status.

**Response `200`:**

```json
{
  "data": [
    { "id": "x", "name": "X / Twitter", "connected": true, "username": "@wasat_invest" },
    { "id": "linkedin", "name": "LinkedIn", "connected": true, "username": "wasat" },
    { "id": "instagram", "name": "Instagram", "connected": true, "username": "wasat.invest" },
    { "id": "tiktok", "name": "TikTok", "connected": false, "username": null },
    { "id": "facebook", "name": "Facebook", "connected": false, "username": null },
    { "id": "reddit", "name": "Reddit", "connected": false, "username": null }
  ]
}
```

#### `POST /posts/:id/publish`

Publish a post to one or more platforms.

**Request:**

```json
{
  "platforms": ["x", "linkedin", "tiktok"],
  "scheduled_at": "2026-07-05T09:00:00Z"
}
```

- `platforms` — array of platform IDs to publish to. Required.
- `scheduled_at` — optional. If set, schedules instead of publishing immediately.

**Response `202`:**

```json
{
  "data": {
    "id": 43,
    "platforms": {
      "x": { "status": "publishing" },
      "linkedin": { "status": "publishing" },
      "instagram": { "status": "skipped", "reason": "not in request" },
      "tiktok": { "status": "publishing" }
    }
  }
}
```

#### `POST /posts/:id/publish/:platform`

Publish to a single platform. Convenience wrapper.

**Request:** (optional body)

```json
{
  "scheduled_at": "2026-07-05T09:00:00Z"
}
```

**Response `202`:** `{ /* Post */ }`

#### `GET /posts/:id/publish-status`

Get publish status for all platforms.

**Response `200`:**

```json
{
  "data": {
    "status": "video_ready",
    "platforms": {
      "x": { "status": "published", "post_url": "https://x.com/...", "published_at": "..." },
      "linkedin": { "status": "failed", "error": "Authentication expired — reconnect in Outstand", "published_at": null },
      "instagram": { "status": "pending" },
      "tiktok": { "status": "pending" }
    }
  }
}
```

---

### Scheduling

#### `PATCH /posts/:id/schedule`

Set or update the scheduled publish time.

**Request:**

```json
{
  "scheduled_for": "2026-07-05T09:00:00Z",
  "platforms": ["x", "linkedin", "instagram", "tiktok"]
}
```

If `platforms` is omitted, applies to all platforms that haven't been published yet.

**Response `200`:** `{ /* Post */ }`

#### `DELETE /posts/:id/schedule`

Unschedule a post (remove scheduled time, keep as draft).

**Response `200`:** `{ /* Post */ }`

---

### Planning

#### `GET /plans`

List monthly content plans.

**Query params:**

| Param | Type | Description |
|-------|------|-------------|
| `year` | int | Filter by year |
| `status` | string | Filter: `voting`, `approved`, `generated` |

**Response `200`:**

```json
{
  "data": [
    {
      "id": 1,
      "year": 2026,
      "month": 7,
      "status": "voting",
      "ideas_count": 15,
      "approved_count": 8,
      "generated_count": 0
    }
  ]
}
```

#### `GET /plans/:id`

Get plan details with all ideas.

**Response `200`:**

```json
{
  "data": {
    "id": 1,
    "year": 2026,
    "month": 7,
    "status": "voting",
    "ideas": [
      {
        "id": 101,
        "day": 3,
        "title": "Sukuk vs bonds",
        "angle": "Why sukuk actually have lower correlation to interest rates",
        "category": "Methodology & transparency",
        "status": "approved",
        "vote_note": null,
        "post_id": 42
      }
    ]
  }
}
```

#### `POST /plans/:id/propose`

Generate AI-proposed ideas for the plan.

**Request:**

```json
{
  "count": 15
}
```

`count` is optional (defaults to `POSTS_PER_MONTH` from .env).

**Response `201`:**

```json
{
  "data": {
    "id": 1,
    "status": "voting",
    "ideas_count": 15,
    "message": "15 ideas proposed — vote to approve or reject"
  }
}
```

#### `POST /ideas/:id/vote`

Approve or reject an idea.

**Request:**

```json
{
  "decision": "approve",
  "note": "Great angle for Ramadan"
}
```

`decision`: `"approve"` or `"reject"`. `note` is optional.

**Response `200`:**

```json
{
  "data": {
    "id": 101,
    "status": "approved",
    "vote_note": "Great angle for Ramadan"
  }
}
```

**Response `422`:**

```json
{ "error": "decision must be 'approve' or 'reject'" }
```

#### `POST /plans/:id/finalize`

Lock the plan after enough ideas are approved.

**Response `200`:**

```json
{
  "data": {
    "id": 1,
    "status": "approved",
    "message": "Plan finalized — run generate to create posts"
  }
}
```

**Response `409`:**

```json
{ "error": "Need 15 approved ideas, have 8. Vote on more first." }
```

#### `POST /plans/:id/generate`

Generate posts from approved ideas.

**Response `202`:**

```json
{
  "data": {
    "status": "generating",
    "generated_count": 0,
    "total": 15
  }
}
```

---

### Brand Assets

#### `GET /assets`

List ingested brand bucket assets.

**Query params:**

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `tags` | string | — | Filter by comma-separated tags |
| `limit` | int | 20 | Items per page |

**Response `200`:**

```json
{
  "data": [
    {
      "id": 1,
      "filename": "dashboard-ui.png",
      "tags": "ui, dashboard, portfolio",
      "description": "Wasat investor dashboard showing portfolio performance",
      "colors": "#00CC99, #6953FE, #1A1A2E",
      "url": "https://pub-xxxxx.r2.dev/brand/dashboard-ui.png"
    }
  ]
}
```

#### `POST /assets/ingest`

Ingest a new brand image (vision analysis + optional R2 upload).

**Request:** `multipart/form-data`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `file` | file | yes | Image file (png, jpg, webp) |
| `note` | string | no | Team context note |

**Response `201`:**

```json
{
  "data": {
    "id": 12,
    "filename": "hero-section.png",
    "tags": "hero, gradient, cta",
    "description": "Wasat hero section with gradient background and CTA button",
    "colors": "#00CC99, #1A1A2E",
    "url": "https://pub-xxxxx.r2.dev/brand/hero-section.png"
  }
}
```

---

### Dashboard / Stats

#### `GET /stats`

Quick overview stats for the dashboard header.

**Response `200`:**

```json
{
  "data": {
    "total_posts": 156,
    "published_this_month": 12,
    "scheduled": 8,
    "drafts": 3,
    "failed": 1,
    "connected_platforms": 3,
    "next_scheduled": "2026-07-01T09:00:00Z",
    "current_plan": {
      "month": 7,
      "year": 2026,
      "status": "voting",
      "approved": 8,
      "needed": 15
    }
  }
}
```

---

### Errors

Consistent error format:

```json
{
  "error": "Human-readable error message",
  "code": "POST_NOT_FOUND",
  "details": { /* optional context-specific data */ }
}
```

Standard codes:

| HTTP | Code | Meaning |
|------|------|---------|
| 400 | `VALIDATION_ERROR` | Invalid request body/params |
| 401 | `UNAUTHORIZED` | Missing or invalid API key |
| 404 | `NOT_FOUND` | Resource doesn't exist |
| 409 | `CONFLICT` | State conflict (e.g. delete published post) |
| 422 | `UNPROCESSABLE` | Valid JSON but semantic error |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Server error (check logs) |

---

## Frontend State Mapping

The `Post.platforms[].status` field drives the UI directly:

| Status | UI State | Action Available |
|--------|----------|-----------------|
| `draft` | Gray badge | Generate video |
| `video_pending` | Spinner | — |
| `video_generating` | Spinner | — |
| `video_ready` | Green badge | Publish / Schedule |
| `video_failed` | Red badge | Retry generate |
| `scheduled` | Clock icon | Unschedule |
| `publishing` | Spinner | — |
| `published` | Green check + link | Open link |
| `failed` | Red badge + error | Retry publish |
| `skipped` | Dimmed | — |

### Primary dashboard flow (video-centric)

```
1. GET /stats                         → header cards
2. GET /posts?status=video_ready      → posts ready to publish
   GET /posts?status=draft            → posts needing video
   GET /posts?status=scheduled        → upcoming posts
3. POST /posts/:id/publish            → publish button → per-platform checkboxes
4. GET /posts/:id/publish-status      → poll until done
5. POST /posts/:id/generate-video     → generate button on draft posts
6. GET /posts/:id/generation-status   → poll until video_ready
```
