# wasat Social Automation — Roadmap & Deployment Plan

> **Green land of ideas.** This doc is the living map: where we are, where we're
> going, and how we get posts from Groq → FLUX → Chromium → four platforms
> without babysitting a laptop.

---

## Where we are today

A working **local Python pipeline**:

```
generate-month  →  SQLite (posts + captions + image paths)
       ↓
scheduler (every 15 min)  →  Playwright Chromium  →  IG / X / LI / TikTok
       ↓
reply_agent  →  fetch comments  →  Groq reply  →  post reply
```

| Layer | Status | Notes |
|-------|--------|-------|
| Content (Groq + FLUX) | ✅ Works | Cloud APIs — no VPS special setup |
| SQLite + local assets | ✅ Works | `data/social.db`, `assets/*.png` |
| Playwright publishers | 🟡 Fragile | Selectors break; sessions expire |
| Comment scraping | 🟡 Partial | LI/TikTok skeletons |
| Deployment | ❌ Missing | No Docker, systemd, or backup |
| Observability | ❌ Missing | Logs to `logs/` only; no alerts |
| API fallbacks | 🟡 Optional | X API, IG Graph API coded but not required |

**The gap:** everything assumes a human runs `python main.py run` on a machine
with valid session cookies. We need that machine to be a VPS that survives
reboots, backs up state, and re-authenticates without pain.

---

## North star (6–12 months)

```
┌─────────────────────────────────────────────────────────────────┐
│  "Set niche + voice once → forget about social for the month"   │
└─────────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
   Generate              Publish                 Engage
   15 posts/mo           4 platforms             AI replies
   on-brand              Playwright-first        same voice
        │                     │                     │
        └──────────►  durable store  ◄───────────────┘
                   (DB + images + sessions)
                              │
                    backup ───┼─── metrics/alerts
                   (Drive/S3) │    (Telegram/Slack)
                              ▼
                    one always-on worker
              (VPS today → containers later)
```

**Principles we keep:**

1. **Playwright-first** — official APIs are nice-to-have, not the default path.
2. **Human-paced posting** — ~15 posts/month, not spam. Accounts stay alive longer.
3. **Sessions are sacred** — cookies + DB + assets must survive deploys.
4. **Login is local, run is remote** — 2FA/captcha happen on your laptop once;
   cookies get copied to the server.
5. **Boring infra first** — one VPS beats Kubernetes until we run multiple brands.

---

## Deployment options (brainstorm)

### Option A — Single VPS + systemd ⭐ **Start here**

One cheap VPS (Hetzner CX22, DigitalOcean $6, etc.), Ubuntu 24.04, Python venv
or Docker, `systemd` keeps `python main.py run` alive.

```
Your laptop                    VPS (always on)
───────────                    ───────────────
scripts/*_login.py  ──scp──►   data/*_session.json
.env (secrets)      ──scp──►   /opt/social-automation/.env
                               systemd: social-automation.service
                               cron: generate-month on 1st of month
```

**Pros:** Simple, cheap (~€5/mo), easy to debug, SSH + logs.  
**Cons:** Single point of failure; you manage OS updates.

**Playwright on Linux:** install Chromium deps (`playwright install-deps chromium`).
Use `headless=True` for publishing. For emergency re-login on server: Xvfb +
VNC (see Phase 2).

---

### Option B — Docker Compose on VPS ⭐ **Best "tonight" deliverable**

Same single VPS, but reproducible:

```
social-automation/
├── Dockerfile          # python + playwright + chromium deps
├── docker-compose.yml  # app + named volumes for data/assets/logs
└── deploy/
    ├── .env.production.example
    └── upload-sessions.sh
```

Volumes persist across container restarts:

| Volume | Contents |
|--------|----------|
| `./data` | SQLite, `*_session.json` |
| `./assets` | Generated PNGs |
| `./logs` | Scheduler + platform logs |

**Pros:** "Works on my machine" = works on VPS; easy rollback.  
**Cons:** Slightly more setup once; still one node.

---

### Option C — Kubernetes (later, not tonight)

Worth it when:

- Running **multiple brands** (one Deployment per brand, isolated sessions).
- Need **zero-downtime** rolling updates.
- Team grows and wants GitOps (Argo CD, Helm).

```
┌──────────── K8s cluster ────────────┐
│  CronJob: generate-month (monthly)  │
│  Deployment: scheduler (replicas=1) │  ← Playwright needs 1 replica per
│  PVC: data + assets                 │    account (no parallel posting)
│  Secret: .env                       │
└─────────────────────────────────────┘
```

**Pros:** Scale, isolation, secrets management.  
**Cons:** Overkill for one brand; Playwright in K8s needs privileged-ish
settings, large images (~1.5 GB), anti-bot platforms hate datacenter IPs.

**Verdict:** sketch now, build after Option B is stable for 30 days.

---

### Option D — Hybrid: generate locally, publish remotely

Split pipeline:

| Step | Where | Why |
|------|-------|-----|
| `generate-month` | Laptop or CI | Cheaper; inspect posts before they go live |
| Review / approve | Not built yet | Optional human gate |
| `run` (publish) | VPS | Needs sessions + stable IP |

Add later: `main.py export-month` → zip of captions + images → Google Drive;
VPS pulls and imports. Good if you want to **read every post before it ships**.

---

### Option E — Asset backup to Drive / S3

Posts already land as files. Backup strategy:

```
assets/post_*.png  ──┐
data/social.db     ──┼──► rclone sync → Google Drive / Backblaze B2
data/*_session.json──┘     (daily cron, encrypt sessions separately)
```

**rclone** is the pragmatic pick: one config, Drive + S3 + anything else.

Session files are credentials — encrypt at rest (age/sops) or store in VPS
secrets only and **never** sync sessions to Drive unless encrypted.

---

## The Playwright-on-VPS playbook

Social platforms fight bots. This is the realistic flow:

### 1. First-time login (always on a real browser)

On your **Mac**, with display:

```bash
python scripts/instagram_login.py   # solve 2FA manually
python scripts/linkedin_login.py
python scripts/x_login.py
python scripts/tiktok_login.py
```

Cookies land in `data/*_session.json`.

### 2. Copy sessions to VPS

```bash
scp data/*_session.json user@vps:/opt/social-automation/data/
```

### 3. VPS runs headless publish loop

Chromium launches headless, loads cookies, posts. No display needed until
cookies expire (~2–6 weeks per platform).

### 4. When a session dies

| Platform | Re-login difficulty | Tip |
|----------|----------------------|-----|
| LinkedIn | Easy | Re-run login script locally, scp cookies |
| X | Medium | Same; watch for email verification |
| Instagram | Hard | Captcha/2FA — always local first |
| TikTok | Hardest | Prefer residential IP; datacenter VPS often blocked |

**TikTok mitigation:** run TikTok from home IP (small home server / Raspberry Pi)
or a residential proxy; keep LI/IG/X on the VPS. Split by platform if needed.

### 5. Server-side re-login (Phase 2+)

If you want re-login without your laptop:

- Install **Xvfb** + **noVNC** on VPS.
- SSH tunnel → browser UI → solve captcha remotely.
- Still painful; local login remains the default.

---

## Phased roadmap

### Phase 0 — Tonight 🌙 ✅ (scaffolding shipped)

**Goal:** reproducible container + one-command VPS bootstrap.

| Task | Output | Status |
|------|--------|--------|
| `Dockerfile` | Playwright v1.48 image + app code | ✅ |
| `docker-compose.yml` | `scheduler` service, volumes, `shm_size: 2gb` | ✅ |
| `deploy/bootstrap.sh` | Docker install, build, `init`, `up -d` | ✅ |
| `deploy/upload-sessions.sh` | scp cookies (+ optional `.env`) | ✅ |
| `.dockerignore` | skip `.venv`, secrets, local state | ✅ |
| `README.md` Deploy section | copy-paste VPS workflow | ✅ |

**Done when:** `docker compose up -d` on VPS runs the scheduler and picks up a
due post using copied session files. *(Scaffolding ready — validate on your VPS.)*

---

### Phase 1 — Week 1: production hardening

| Task | Why |
|------|-----|
| `systemd` unit (if not using Docker restart policy) | Auto-start on reboot |
| Structured logging (JSON or logrotate) | Debug failed posts |
| Health check script | Cron pings; Telegram bot on failure |
| Monthly cron: `generate-month` | Hands-off content |
| Document session refresh runbook | Future-you will need it |

---

### Phase 2 — Week 2–3: backup & visibility

| Task | Why |
|------|-----|
| rclone → Google Drive for `assets/` + DB dump | Don't lose generated content |
| `main.py status` | Show next due post, session ages, last error |
| Simple web dashboard (optional) | Preview queue without SSH |
| Platform-specific failure alerts | "IG post 14 failed 2×" |

---

### Phase 3 — Month 2: quality gates

| Task | Why |
|------|-----|
| `main.py approve <id>` | Human-in-the-loop before publish |
| Export/import month bundle | Review on laptop, publish on VPS |
| Comment reply tuning | Test LI/TikTok scrapers on real posts |
| Selector maintenance pass | Harden locators after first VPS failures |

---

### Phase 4 — Month 3+: scale (only if needed)

| Task | Why |
|------|-----|
| Helm chart / K8s manifests | Second brand or tenant |
| Per-platform worker split | TikTok on residential IP |
| Postgres instead of SQLite | Multi-writer / dashboard |
| Official API migration for X/IG | Reduce Playwright surface |

---

## Infrastructure sketch (target: Phase 1)

```
                    Internet
                        │
                   ┌────▼────┐
                   │   VPS   │  Ubuntu 24.04, 2 vCPU, 4 GB RAM
                   │         │  (Playwright + Chromium hungry)
                   └────┬────┘
                        │
         ┌──────────────┼──────────────┐
         ▼              ▼              ▼
   docker compose   /opt/data/    cron (monthly)
   scheduler:run    sessions+db    generate-month
         │              │
         │              └── rclone ──► Google Drive (Phase 2)
         │
         └── outbound HTTPS ──► Groq, Together, IG/X/LI/TikTok
```

**Minimum VPS spec:** 2 vCPU, 4 GB RAM, 40 GB disk.  
**Avoid:** $3 VPS with 1 GB RAM — Chromium will OOM.

**Recommended providers:** Hetzner (EU, good price), DigitalOcean, Vultr.  
**Avoid for TikTok:** obvious datacenter IP ranges without a proxy.

---

## Open questions (park here, decide later)

- [ ] **One VPS or split?** All platforms on one box vs TikTok at home.
- [ ] **Auto-generate vs approve?** Trust the pipeline or review every post?
- [ ] **Timezone:** scheduler uses `Europe/Paris` — keep or follow audience TZ?
- [ ] **Video for TikTok/Reels?** Today we ship images + caption; video gen is
      a whole new pipeline (Runway, ffmpeg templates, etc.).
- [ ] **Multi-brand:** one repo per brand or `BRAND_NAME` env + separate volumes?
- [ ] **Secrets:** plain `.env` on VPS vs Docker secrets vs Vault — `.env` is
      fine until K8s.

---

## Cost estimate (monthly)

| Item | Cost |
|------|------|
| VPS (4 GB) | ~€5–12 |
| Groq | $0 (free tier) |
| Together AI | $0 (free credits) |
| Google Drive (backup) | $0 (15 GB) or ~$2 |
| X API (optional) | $100 if you switch X to API |
| Residential proxy (optional, TikTok) | ~$10–30 |
| **Total (Playwright path)** | **~€5–15/mo** |

---

## Tonight's pick — what to build first

### 🎯 Task: **Phase 0 — Docker + deploy scaffolding**

This unblocks everything else. Without a container you can't reliably SSH to a
VPS and know Playwright will behave the same as on your Mac.

**Deliverables:**

1. `Dockerfile` — multi-stage or single; `playwright install chromium` +
   `playwright install-deps`
2. `docker-compose.yml` — `command: python main.py run`, volume mounts, `env_file`
3. `deploy/bootstrap.sh` — copy-paste VPS setup
4. `deploy/upload-sessions.sh` — push cookies after local login
5. Short **Deploy** section added to `README.md` (or keep details here in `plan.md`)

**After tonight you can:**

```bash
# On Mac — login once
python scripts/linkedin_login.py && ...

# Ship sessions + env
./deploy/upload-sessions.sh user@your-vps

# On VPS — first time
./deploy/bootstrap.sh
docker compose up -d
docker compose logs -f
```

**Not tonight:** Kubernetes, dashboard, approve flow, rclone — those are Phase 1–2
once the container runs a successful publish pass.

---

## Success criteria (first VPS publish)

- [ ] Session files copied from Mac → VPS
- [ ] `docker compose up` stays running 24h without OOM
- [ ] `generate-month` creates 15 posts in VPS SQLite
- [ ] At least **one platform** (LinkedIn recommended — most reliable) publishes
      a scheduled post headless
- [ ] Logs show the publish URL stored in DB
- [ ] Restart container → scheduler resumes, no duplicate posts

When that works, we're in production. Everything after is polish.

---

*Last updated: 2026-06-06 — living doc; strike through ideas we reject, add new
ones as we learn what breaks on real platforms.*


flowchart LR
    subgraph gen [Content generation]
        Groq[Groq API\n captions + topics]
        HF[Higgsfield API\n images + video]
    end
    subgraph store [Your app]
        DB[(SQLite queue)]
        Sched[scheduler]
    end
    subgraph pub [Publishing SaaS]
        SaaS[Outstand / Ayrshare / Zernio]
    end
    subgraph platforms [Platforms]
        IG[Instagram]
        X[X]
        LI[LinkedIn]
        TT[TikTok]
    end

    Groq --> DB
    HF --> DB
    Sched --> SaaS
    SaaS --> IG & X & LI & TT
