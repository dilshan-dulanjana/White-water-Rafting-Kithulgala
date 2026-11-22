# Kithulgala Rafting – API Contract v1 (shared by API, Landing, Admin)

This file is the single source of truth for the HTTP interface between the three apps:

| App | Repo / folder | Local URL | Prod URL (example) |
|---|---|---|---|
| Backend API (FastAPI) | `White-water-Rafting-Kithulgala/apps/api` | http://localhost:8000 | https://api.yourdomain.com |
| Landing page (Next.js) | `kithulgala-rafting-frontend` | http://localhost:3000 | https://www.yourdomain.com |
| Admin dashboard (Next.js PWA) | `kithulgala-rafting-admin` | http://localhost:3001 | https://admin.yourdomain.com |

Base path for everything: `/api/v1`. All bodies are JSON unless stated. All ids are strings (`"id"`).
Errors: `{ "detail": "human readable message" }` with a proper 4xx/5xx status. Validation errors use FastAPI's 422 format.
Money amounts are integers in **minor units** (LKR cents / USD cents).

---

## 1. Auth (admin users)

Access token = short-lived JWT (15 min) sent as `Authorization: Bearer <token>`.
Refresh token = HttpOnly cookie `kr_refresh` (path `/api/v1/auth`, 14 days, rotating). Frontend must call with `credentials: "include"`.
Cookie flags come from env: `COOKIE_DOMAIN`, `COOKIE_SECURE` (bool), `COOKIE_SAMESITE` (`lax` | `none` | `strict`).

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/auth/login` | `{email, password}` | `200 {access_token, token_type:"bearer", expires_in, user}` + sets cookie |
| POST | `/auth/refresh` | – (cookie) | `200 {access_token, token_type, expires_in, user}` + rotates cookie; `401` if invalid |
| POST | `/auth/logout` | – (cookie) | `204`, revokes session, clears cookie |
| GET | `/admin/me` | – (Bearer) | `200 user` |

`user` = `{ id, name, email, role }`, role ∈ `SUPER_ADMIN | ADMIN | CONTENT_EDITOR | BOOKING_AGENT`.
Lockout: 5 failed logins → locked 15 minutes (`423` or `401` with message). Login is rate-limited.
First admin is created with: `python -m app.scripts.create_admin --email you@x.com --name "You"` (password prompted or `ADMIN_PASSWORD` env).

Role rules:
- Content (sections, packages, faqs, reviews, posts, events, media): `SUPER_ADMIN, ADMIN, CONTENT_EDITOR`
- Bookings, customers: `SUPER_ADMIN, ADMIN, BOOKING_AGENT`
- Settings, users, reports, audit: `SUPER_ADMIN, ADMIN`

---

## 2. Landing page sections (CMS)

Every landing-page section is one document keyed by `key`. The API validates `data` against the schema for that key.
Each section has `visible: boolean` (admin can hide a section).

Keys and `data` shapes:

```ts
type SectionHeader = { visible: boolean; eyebrow: string; title: string; highlight: string; subtitle: string };

hero: {
  visible: boolean;
  badge: string;                 // "Sri Lanka's #1 Rafting Experience"
  title_line1: string;           // "Ride the"
  title_highlight: string;       // "Wild Rapids"
  title_line3: string;           // "of Kithulgala"
  subtitle: string;
  primary_cta_label: string;  primary_cta_href: string;
  secondary_cta_label: string; secondary_cta_href: string;
  background_image_url: string;  // "" = gradient only
  stats: { value: string; label: string; icon: "users"|"clock"|"shield"|"waves"|"star"|"award" }[]; // max 6
}
about: SectionHeader & {          // "Why choose us"
  paragraphs: string[];
  mini_stats: { value: string; label: string }[];
  features: { icon: "shield"|"award"|"clock"|"users"|"leaf"|"zap"|"waves"|"star"; title: string; description: string }[];
}
packages: SectionHeader
events:   SectionHeader
gallery:  SectionHeader & { instagram_url: string }
reviews:  SectionHeader
booking:  SectionHeader & { trust_badges: string[] }
faq:      SectionHeader
blog:     SectionHeader
contact:  SectionHeader & { intro: string }
footer:   { visible: boolean; tagline: string; copyright: string }
```

| Method | Path | Auth | Response |
|---|---|---|---|
| GET | `/content/sections` | public | `200 { [key]: data }` – every key always present (defaults filled in) |
| GET | `/content/sections/{key}` | public | `200 data` |
| GET | `/admin/content/sections` | content roles | `200 [{ key, data, updated_at, updated_by }]` |
| PUT | `/admin/content/sections/{key}` | content roles | body = full `data`; `200 { key, data, updated_at, updated_by }` |

---

## 3. Collections

Public endpoints only return published/active items. Admin endpoints return everything.
Admin CRUD pattern for each resource `R`: `GET /admin/R`, `POST /admin/R`, `GET /admin/R/{id}`, `PATCH /admin/R/{id}` (partial), `DELETE /admin/R/{id}` → `204`.

### Packages — `R = packages`
```ts
Package = {
  id, title, slug, summary, description_html, duration_minutes, difficulty: "EASY"|"MODERATE"|"HARD"|"EXTREME",
  min_age, capacity_per_slot, slots: string[] /* "08:00" */,
  pricing: { audience:"LOCAL"|"FOREIGN"; age_group:"ADULT"|"CHILD"; currency:string; amount:number }[],
  inclusions: string[], exclusions: string[], itinerary: string[],
  images: { media_id:string; url:string; alt:string }[], youtube_urls: string[],
  status: "DRAFT"|"PUBLISHED"|"ARCHIVED", order: number, created_at, updated_at
}
```
Public: `GET /packages` (published, sorted by `order`, full objects), `GET /packages/{slug}`.
`slug` is auto-generated from title if omitted and must be unique.

### FAQs — `R = content/faqs`
`Faq = { id, question, answer, category, order, is_active }` (plain text answer).
Public: `GET /content/faqs` (active, sorted by order).

### Reviews — `R = content/reviews`
`Review = { id, customer_name, country, rating (1-5), comment, package_id|null, is_featured, is_verified, source: "manual"|"google"|"tripadvisor", created_at }`
Public: `GET /content/reviews` (`?featured=true` → only featured).

### Blog posts — `R = content/posts`
`Post = { id, title, slug, summary, content_html, cover_image, tags: string[], author, status: "DRAFT"|"PUBLISHED"|"ARCHIVED", published_at|null, created_at, updated_at }`
Public: `GET /content/posts` (published, newest first), `GET /content/posts/{slug}`.

### Events / promotions — `R = events`
`Event = { id, title, slug, banner, description, start_date (YYYY-MM-DD), end_date, discount_type: "PERCENT"|"FIXED", discount_value, promo_code, package_ids: string[], show_on_home, status: "ACTIVE"|"INACTIVE"|"ARCHIVED" }`
Public: `GET /events` (status ACTIVE, show_on_home, end_date ≥ today, sorted by start_date).

### Media / gallery — `R = media`
`Media = { id, url, alt, caption, folder: "gallery"|"packages"|"hero"|"blog"|"general", order, width, height, created_at }`
- `POST /admin/media` – `multipart/form-data`: `file` (image, ≤ 10 MB), `alt`, `caption`, `folder` → uploads to Cloudinary → `201 Media`
- `POST /admin/media/url` – JSON `{url, alt, caption, folder}` → register an external image URL (works without Cloudinary) → `201 Media`
- `PATCH /admin/media/{id}`, `DELETE /admin/media/{id}`
Public: `GET /media?folder=gallery` (sorted by order).

### Site settings (singleton)
```ts
SiteSettings = {
  whatsapp_number, phone_number, email, address, google_maps_url,
  facebook_url, instagram_url, youtube_channel_url, tripadvisor_url,
  seo_title, seo_description, seo_keywords,
  default_currency, fx_rates: Record<string, number>,
  auto_approve_after_verify: boolean, updated_at
}
```
Public: `GET /settings` → contact + social + SEO fields only. Admin: `GET /admin/settings`, `PUT /admin/settings` (partial allowed).

---

## 4. Bookings (admin)

| Method | Path | Notes |
|---|---|---|
| GET | `/admin/bookings?status=&q=&date_from=&date_to=&page=1&page_size=20` | `200 { items: AdminBooking[], total, page, page_size }`, newest first. `q` searches reference / name / email |
| GET | `/admin/bookings/{id}` | `200 AdminBooking` |
| POST | `/admin/bookings/{id}/confirm` | PENDING_APPROVAL → CONFIRMED |
| POST | `/admin/bookings/{id}/reject` | body `{reason}` → REJECTED, releases slot |
| POST | `/admin/bookings/{id}/cancel` | body `{reason?}` → CANCELLED, releases slot |
| POST | `/admin/bookings/{id}/complete` | CONFIRMED → COMPLETED |
| POST | `/admin/bookings/{id}/no-show` | CONFIRMED → NO_SHOW |

`AdminBooking = BookingOut + { package_title, contact: {name, email, phone}, notes? }` (phone IS included for admins).
Invalid transitions → `409 {detail}`.

## 5. Reports
`GET /admin/reports/summary` → `{ total_bookings, pending_bookings, confirmed_bookings, bookings_today, total_revenue, currency, new_customers_30d, bookings_by_status: Record<string, number>, revenue_by_month: {month:"2026-06", amount:number}[] /* last 6 months */, upcoming: AdminBooking[] /* next 5 confirmed */ }`

## 6. Users (SUPER_ADMIN / ADMIN)
`GET /admin/users`, `POST /admin/users {name,email,password,role}`, `PATCH /admin/users/{id} {name?, role?, status?, password?}`. Never return `password_hash`.

---

## 7. Landing page revalidation (ISR webhook)

After any successful admin mutation of sections, packages, faqs, reviews, posts, events, media or settings, the API calls (fire-and-forget, 3 s timeout, failures only logged):

```
POST {WEB_REVALIDATE_URL}            e.g. https://www.yourdomain.com/api/revalidate
Header: x-revalidate-secret: {REVALIDATE_SECRET}
Body:   { "tags": ["content"] }
```

The landing page tags all its API fetches with `content` (`fetch(url, { next: { tags: ["content"], revalidate: 300 } })`) and its `/api/revalidate` route calls `revalidateTag("content")` after checking the secret. Result: edits in the admin show up on the live site within seconds, and the site still refreshes every 5 minutes even if the webhook fails.

## 8. Health
`GET /healthz` → `{status:"ok"}` (liveness). `GET /readyz` → pings Mongo → `{status:"ok"}` or `503`.
