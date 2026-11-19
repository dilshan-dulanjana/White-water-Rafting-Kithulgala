# Kithulgala Rafting – Implementation Brief for AI Coding Agents

Version: 1.0 | Date: 19 November 2026 | Target tool: Google Antigravity (works with any AI coding agent)
Companion documents: SRS v1.0, Technical Design Document v1.0 (put both in docs/ of the repo)

## 0. How to use this brief

1. Create an empty GitHub repository and save this file as `docs/IMPLEMENTATION_BRIEF.md`. Save the SRS and Technical Design Document next to it.
2. Copy section 4 into a file named `AGENTS.md` at the repository root. The agent must read it before every task.
3. Give the agent one task at a time from section 13 (copy the prompt). Review the diff, run tests, then merge.
4. Never ask the agent to build the whole application in one go.

> **Instruction to the AI agent:** Treat this document as the source of truth. If something is unclear or conflicts with another document, stop and ask a question instead of guessing. Do not add features that are not listed.

## 1. Project summary

A dynamic, SEO-friendly website for a white-water rafting business in Kithulgala, Sri Lanka, for local and foreign tourists. Visitors see packages, prices, special events, photos and YouTube videos, can book with email verification, and can contact the business on WhatsApp. Staff use an admin dashboard to manage everything without a developer. Payments and AI chat are Phase 2 (design for them, do not build them now).

**Business goals:** rank for "rafting Sri Lanka", "Kithulgala rafting", "adventure Sri Lanka"; convert ad traffic into verified bookings; build a WhatsApp opt-in customer list; let staff edit all content.

**Secondary goal of the developer:** learn Python and DevOps. Prefer clear, idiomatic, well-explained code over clever code. Add short comments explaining why for non-obvious decisions.

## 2. Locked technology stack

| Layer | Technology |
|---|---|
| Backend language | Python 3.12 (type hints everywhere) |
| API framework | FastAPI + Pydantic v2, async |
| Database | MongoDB (Atlas in prod, container in dev) using Beanie (async ODM on Motor) |
| Background jobs | Celery + Redis (emails, WhatsApp, reminders, slot-hold expiry) |
| Auth | JWT (PyJWT) in HttpOnly cookies, Argon2id (argon2-cffi), TOTP MFA (pyotp) for admin |
| Frontend | Next.js 15 (App Router) + TypeScript + Tailwind CSS, Framer Motion |
| Images | Cloudinary (signed uploads from the browser) |
| Videos | YouTube (admin pastes URL; embed with lite player) |
| Email | Provider adapter (Resend or Amazon SES) with a console adapter for dev |
| WhatsApp | click-to-chat links now; WhatsApp Business Cloud API adapter for templates and webhooks |
| Package manager | uv (Python), pnpm (frontend) |
| Quality tools | ruff, mypy (strict), pytest, pytest-asyncio, httpx, Bandit, pip-audit, ESLint, Prettier, Playwright |
| Containers | Docker (multi-stage, non-root) + Docker Compose |
| CI/CD | GitHub Actions |
| IaC (later) | Terraform; Kubernetes with Helm and ArgoCD (platform-lab phase) |

Do not substitute frameworks without asking.

## 3. Architecture in one paragraph

Two web apps (`web` for the public site, `admin` for staff) call one REST API (`api`, FastAPI, `/api/v1`). The API uses MongoDB and Redis, and sends slow work (emails, WhatsApp, expiry jobs) to a Celery worker. Third parties (Cloudinary, YouTube, email provider, WhatsApp Cloud API) are reached only through adapter classes behind interfaces, selected by environment variables. Admin changes trigger a signed call to the web app's `/api/revalidate` endpoint so public pages update within seconds. Cloudflare sits in front in production.

## 4. AGENTS.md (rules for AI coding agents)

Refer to `AGENTS.md` at repo root.

## 5. Repository structure

```text
kithulgala-rafting/
AGENTS.md
README.md
docker-compose.yml              # api, worker, web, admin, mongo, redis, mailpit (dev email)
.env.example
.github/workflows/              # ci.yml, security.yml, deploy-staging.yml, release.yml
docs/                           # SRS.md, TDD.md, IMPLEMENTATION_BRIEF.md, ADRs, runbooks
apps/
  api/
    pyproject.toml
    Dockerfile
    app/
      main.py                   # FastAPI app factory, middleware, routers
      core/                     # config.py, security.py, logging.py, errors.py, rate_limit.py
      db/                       # beanie init, indexes
      modules/
        auth/ users/ packages/ categories/ availability/ bookings/
        customers/ events/ media/ videos/ content/ notifier/
        settings/ seo/ audit/ reports/
        # each module: router.py, service.py, repository.py, models.py, schemas.py, tests/
      adapters/                 # email/, whatsapp/, media/, payment/ (stub), ai/ (stub)
      worker/                   # celery_app.py, tasks/
      tests/                    # shared fixtures, integration tests
  web/                          # Next.js public site
  admin/                        # Next.js admin dashboard (or /admin route group)
packages/shared/                # OpenAPI-generated TypeScript client
infra/                          # docker/, terraform/, k8s/ (later)
```

## 6. Environment variables (.env.example)

```env
# App / SEO
ENVIRONMENT=development         # development|staging|production
SITE_URL=http://localhost:3000
SITE_NAME=Kithulgala Rafting
SITE_DEFAULT_TITLE=
SITE_DEFAULT_DESCRIPTION=
SITE_DEFAULT_KEYWORDS=rafting sri lanka,kithulgala rafting,adventure sri lanka
SITE_OG_IMAGE=
DEFAULT_LOCALE=en
CORS_ORIGINS=http://localhost:3000,http://localhost:3001

# Data
MONGODB_URI=mongodb://mongo:27017
MONGODB_DB_NAME=kithulgala
REDIS_URL=redis://redis:6379/0

# Auth / crypto (generate 32+ random bytes each)
JWT_ACCESS_SECRET=
JWT_REFRESH_SECRET=
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=14
OTP_PEPPER=
FIELD_ENCRYPTION_KEY=
COOKIE_DOMAIN=localhost

# Integrations
CLOUDINARY_CLOUD_NAME=
CLOUDINARY_API_KEY=
CLOUDINARY_API_SECRET=
YOUTUBE_API_KEY=
EMAIL_PROVIDER=console          # console|resend|ses
EMAIL_API_KEY=
EMAIL_FROM=
WHATSAPP_PHONE_NUMBER=
WHATSAPP_PHONE_ID=
WHATSAPP_CLOUD_API_TOKEN=
WHATSAPP_VERIFY_TOKEN=
WHATSAPP_APP_SECRET=
TURNSTILE_SECRET_KEY=
REVALIDATE_SECRET=
WEB_INTERNAL_URL=http://web:3000

# Analytics (public IDs)
GA_MEASUREMENT_ID=
GSC_VERIFICATION=
META_PIXEL_ID=

# Phase 2 switches (keep disabled)
PAYMENT_PROVIDER=none
AI_ENABLED=false
```

## 7. Data model (MongoDB collections)

Use Beanie Document classes. Index definitions live with each model. `_id` is ObjectId; timestamps are UTC; money is stored as integer minor units plus a currency code.

- **users**: `name`, `email`, `password_hash` (Argon2id), `role` (`SUPER_ADMIN`, `ADMIN`, `CONTENT_EDITOR`, `BOOKING_AGENT`), `mfa_enabled`, `mfa_secret_enc`, `status`, `failed_logins`, `locked_until` (unique email)
- **sessions**: `user_id`, `token_hash`, `family`, `ip`, `user_agent`, `expires_at`, `revoked_at` (unique token_hash, TTL on expires_at)
- **categories**: `name`, `slug`, `type` (package/blog/video), `parent_id`, `order`, `is_active` (unique slug)
- **packages**: `title`, `slug`, `category_ids`, `summary`, `description_html`, `duration_minutes`, `difficulty`, `min_age`, `capacity_per_slot`, `slots[]`, `pricing[{audience, age_group, currency, amount}]`, `seasonal_pricing[]`, `inclusions[]`, `exclusions[]`, `itinerary[]`, `images[{media_id, url, alt}]`, `youtube_urls[]`, `seo{title, description, keywords, og_image}`, `status` (DRAFT/PUBLISHED/ARCHIVED) (unique slug; index on status, category_ids)
- **slot_inventory**: `package_id`, `date`, `slot`, `capacity`, `booked`, `held` (unique on package_id, date, slot)
- **events**: `title`, `slug`, `banner`, `description`, `start_date`, `end_date`, `discount_type`, `discount_value`, `package_ids[]`, `show_on_home`, `status` (index on status, start_date, end_date)
- **promo_codes**: `code`, `event_id`, `type`, `value`, `max_uses`, `used`, `valid_from`, `valid_to`, `status` (unique code)
- **customers**: `name`, `email`, `whatsapp` (E.164), `country`, `is_local`, `tags[]`, `bookings_count`, `total_spent` (unique email)
- **consents**: `customer_id`, `channel`, `opt_in`, `text_version`, `ip`, `source`, `timestamp` (index on customer_id, channel, timestamp desc)
- **bookings**: `reference`, `package_id`, `customer_id`, `event_id?`, `promo_code?`, `date`, `slot`, `guests{adults, children}`, `contact{name, email, phone}`, `price_snapshot{lines, subtotal, discount, total, currency}`, `status`, `email_verified`, `verified_at`, `payment_status` (default UNPAID), `source{utm_*}`, `hold_expires_at` (unique reference; index on status, date)
- **email_verifications**: `booking_id`, `email`, `otp_hash`, `expires_at`, `attempts`, `used_at` (TTL on expires_at)
- **messages**: `customer_id`, `booking_id?`, `channel`, `template_id`, `direction`, `status`, `provider_msg_id`, `sent_by`, `timestamp`
- **media**, **videos**, **reviews**, **posts**, **faqs**, **settings** (singleton), **audit_logs** (append-only)
- **payments** (Phase 2): `booking_id`, `provider`, `provider_ref`, `amount`, `currency`, `status`, `raw_event_id` (create model only, no routes)

## 8. Business rules the code must enforce

### Booking flow and states
`DRAFT` -> `EMAIL_PENDING` -> `PENDING_APPROVAL` -> `CONFIRMED` -> `COMPLETED`; side exits: `EXPIRED`, `REJECTED`, `CANCELLED`, `NO_SHOW`. A setting `AUTO_APPROVE_AFTER_VERIFY` (default false) can move verified bookings straight to `CONFIRMED`.
1. `POST /bookings` validates input and captcha, recomputes the price on the server, and (in a DB transaction) holds capacity and creates the booking in `EMAIL_PENDING` with `hold_expires_at = now + 15 min`.
2. Slot hold is a single atomic conditional update:
```python
await SlotInventory.find_one(
    SlotInventory.package_id == pkg_id,
    SlotInventory.date == d,
    SlotInventory.slot == s,
    {"$expr": {"$lte": [{"$add": ["$booked", "$held", n]}, "$capacity"]}},
    session=session,
).update({"$inc": {"held": n}})
```
3. OTP: 6 random digits from `secrets`, stored as HMAC-SHA256 hash with `OTP_PEPPER`, expires in 10 minutes, max 5 attempts, resend limited to 1 per 60 s and 3 per booking, constant-time comparison.
4. Successful verification sets `email_verified`, moves state to `PENDING_APPROVAL` (or `CONFIRMED`), converts held to booked only on `CONFIRMED`, and queues confirmation emails and an admin alert.
5. A Celery beat job every minute expires `EMAIL_PENDING` bookings whose hold ended and releases held.
6. Cancel / reject / expire release the slot. Terminal states are final.
7. Every state change writes an audit log and emits a domain event (for Phase 2).

## 9. API (Phase 1), base path /api/v1
- Public: `GET /packages`, `GET /packages/{slug}`, `GET /categories`, `GET /events/active`, `GET /gallery`, `GET /videos`, `GET /reviews`, `GET /faqs`, `GET /posts`, `GET /settings/public`, `GET /availability`, `POST /bookings`, `POST /bookings/{id}/verify-email`, `POST /bookings/{id}/resend-otp`, `GET /bookings/{ref}?token=`, `POST /contact`, `POST /subscribe`.
- Auth: `POST /auth/login`, `/auth/mfa`, `/auth/refresh`, `/auth/logout`, `POST /auth/password-reset/*`.
- Admin: CRUD `/admin/packages`, `/admin/categories`, `/admin/events`, `/admin/promo-codes`, `/admin/media` (+ `/admin/media/sign`), `/admin/videos`, `/admin/posts`, `/admin/faqs`, `/admin/reviews`, `/admin/users`, `PUT /admin/settings`, `GET/PATCH /admin/bookings`, `GET /admin/customers`, `POST /admin/whatsapp/broadcast`, `GET /admin/whatsapp/chat-link`, `GET /admin/reports/bookings`, `GET /admin/audit-logs`.
- Webhooks & Health: `POST /webhooks/whatsapp`, `GET /healthz`, `GET /readyz`.

## 10. Security requirements
- Argon2id, min 12 chars, lockout, TOTP MFA mandatory for admin.
- Short JWT access (15 min) + rotating refresh token in HttpOnly, Secure, SameSite=Strict cookies.
- RBAC deny-by-default on all admin endpoints.
- Pydantic validation, strip or reject Mongo operator keys ($).
- Sanitise rich text (nh3/bleach).
- Security headers and CORS. Rate limiting with Redis.
- Direct Cloudinary uploads via signed params.

## 11. SEO & 12. UI Direction
- Server-rendered Next.js pages with clean slugs. JSON-LD structured data.
- Forest Green `#1F5130`, Leaf Green `#4C9A2A`, Sun Yellow `#F4B400`, Earth Brown `#5B3A29`, Charcoal `#121212`, Cream `#F8F4E9`.
- Headline font Bebas Neue/Anton, body Nunito/Inter.

