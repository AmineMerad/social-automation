# ADR-004: Cloudflare R2 Object Storage

## Status

Accepted

## Context

Brand assets (reference images, guidelines) and AI-generated media (images, videos) need durable, scalable, globally-accessible cloud storage. Requirements:

1. **S3-compatible** — use standard boto3 SDK, no proprietary client
2. **Zero egress fees** — images served via CDN at no cost for bandwidth
3. **Global CDN** — fast delivery across regions
4. **Public URLs** — generated assets shared directly to social platforms
5. **Local-first fallback** — system works without cloud config for development

## Decision

Use Cloudflare R2 as the cloud storage backend:

- **SDK**: `boto3` with R2 endpoint (`https://{account_id}.r2.cloudflarestorage.com`)
- **Bucket name**: `social-automation` (configurable via `R2_BUCKET_NAME`)
- **Public access**: via R2 public bucket URL (`R2_PUBLIC_URL`)
- **Key prefixes**: `brand/` for ingested assets, `generated/images/` for AI-generated output
- **Fallback**: if `R2_ACCESS_KEY` is not set, all operations use local filesystem

The `R2Client` class in `integrations/cloudflare/r2.py` wraps boto3 with these methods:

| Method | Purpose |
|--------|---------|
| `upload(key, data)` | Upload file/bytes, returns public URL |
| `download(key, dest)` | Download to memory or file |
| `list(prefix)` | List objects under prefix |
| `delete(key)` | Remove object |
| `sync_directory(local_dir, prefix)` | Bulk upload directory contents |

## Rationale

- **R2 vs S3**: R2 has zero egress fees; S3 charges $0.09/GB for data transfer out
- **R2 vs Backblaze B2**: R2 has global CDN (Cloudflare's network); B2 requires separate CDN
- **R2 vs local-only**: Cloud storage enables sharing generated assets with Outstand API, team access, and future multi-region deployment
- **boto3**: Mature, well-tested, familiar to any Python developer; no R2-specific SDK needed

## Consequences

- Requires `boto3` in dependencies
- R2 credentials must be stored in `.env` (never committed)
- Public bucket URLs are readable by anyone — suitable for generated content, not secrets
- R2 free tier: 10 GB storage, 1 million A-class operations/month (sufficient for current scale)
- Bucket must be created manually via Cloudflare dashboard before first use

## Future

- Add R2 signed URLs for private assets (e.g. draft posts before publishing)
- Add bucket lifecycle policies for old generated media
- Migrate video storage to R2 when HF video generation is integrated
