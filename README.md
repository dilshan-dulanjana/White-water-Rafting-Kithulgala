# Kithulgala Rafting – Web Platform

## Stack
- **API**: FastAPI (Python 3.12) · MongoDB + Beanie ODM · Redis + Celery
- **Frontend**: Next.js 15 (App Router) · TypeScript · Tailwind CSS
- **Auth**: Argon2id · JWT · TOTP MFA
- **Media**: Cloudinary · YouTube embeds
- **Email**: Pluggable adapter (console / Resend / SES)
- **WhatsApp**: click-to-chat + Cloud API adapter

## Quick Start (Development)

### Prerequisites
- Docker Desktop
- Node.js 20+, pnpm
- Python 3.12+, uv

### 1. Clone and configure
```bash
git clone <repo-url>
cd kithulgala-rafting
cp .env.example .env
# Edit .env – fill in your secrets
```

### 2. Start all services
```bash
docker compose up --build
```

| Service | URL |
|---|---|
| Public website | http://localhost:3000 |
| Admin dashboard | http://localhost:3001 |
| API docs (Swagger) | http://localhost:8000/api/docs |
| Email catcher | http://localhost:8025 |

### 3. Run API tests locally
```bash
cd apps/api
uv venv .venv
uv pip install -e ".[dev]"
.venv/Scripts/pytest      # Windows
.venv/bin/pytest          # Mac/Linux
```

## Project Structure

```
apps/api/           FastAPI backend
apps/web/           Next.js public site (TODO)
apps/admin/         Next.js admin dashboard (TODO)
docs/               Implementation brief, SRS, TDD, ADRs
.github/workflows/  CI/CD pipelines
```

## Task List

| ID | Branch | Status |
|---|---|---|
| T0 – Repo & tooling | feat/t0-repo-tooling | ✅ In progress |
| T1 – Data models & DB init | feat/t1-models | ✅ Done |
| T2 – Auth (login, MFA, JWT) | feat/t2-auth | ⬜ Next |
| T3 – Packages & Categories CRUD | feat/t3-packages | ⬜ |
| T4 – Availability & Slot Inventory | feat/t4-availability | ⬜ |
| T5 – Booking flow & OTP | feat/t5-bookings | ✅ Core done |
| T6 – Media (Cloudinary) | feat/t6-media | ⬜ |
| T7 – Events & Promo Codes | feat/t7-events | ⬜ |
| T8 – CMS (Posts, FAQs, Reviews) | feat/t8-cms | ⬜ |
| T9 – Admin CRUD APIs | feat/t9-admin | ⬜ |
| T10 – Next.js public site | feat/t10-web | ⬜ |
| T11 – Next.js admin dashboard | feat/t11-admin | ⬜ |
| T12 – SEO (JSON-LD, sitemap) | feat/t12-seo | ⬜ |

## Contributing / AI Agent Rules

See [AGENTS.md](./AGENTS.md).

## License
Proprietary – all rights reserved.

