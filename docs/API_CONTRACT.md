# API contract

What the API, the website and the admin app agree on. In development, every field and limit is listed at http://localhost:8000/api/docs, which is generated from the code. This page covers what that list cannot say.

- Everything is under `/api/v1`. Bodies are JSON. Ids are strings.
- Errors are `{"detail": "A sentence that can be shown to the user"}` with a 4xx or 5xx status.
- Money is a whole number of cents (Rs 4,500 is `450000`). `LOCAL` guests pay in LKR, `FOREIGN` guests in USD.
- Dates are `YYYY-MM-DD` and times `HH:MM`, both in Sri Lanka.

## Sessions

Signing in returns `{access_token, expires_in, user | customer}` and sets a refresh token as an HttpOnly cookie. Send the access token as `Authorization: Bearer …` and keep it in memory. On a 401, call `refresh` once and repeat the request. Never run two refreshes at the same time: each one replaces the cookie. Always use `credentials: "include"`.

| | Customers, `/customer-auth` | Staff, `/auth` |
|---|---|---|
| Start | `register`, `login`, `reset-password` | `login`. With a sign-in code it returns `{mfa_required, mfa_token}`; send that with the code to `mfa` |
| Continue and end | `refresh`, `logout` | `refresh`, `logout` |
| Own account | `GET/PATCH me`, `forgot-password` | `/admin/me`, `/admin/me/password`, `/admin/me/mfa/{setup,enable,disable}` |

`forgot-password` always answers 202. The email links to `/reset-password#token=…`; a fragment is never sent to a server.

## Public

| Path | Returns |
|---|---|
| `GET /content/sections` | Every home page section, with defaults filled in. Hide those with `visible: false` |
| `GET /packages`, `/packages/{slug}`, `/activities` | What is on the website, in order |
| `GET /events` | Running offers |
| `GET /content/faqs`, `/content/reviews`, `/content/posts`, `/content/posts/{slug}` | Reviews are only those staff chose to show |
| `GET /media?folder=gallery`, `/videos`, `/settings` | Settings are contact and search details only |
| `GET /availability/calendar?month=YYYY-MM` | Each day with its departures: `AVAILABLE`, `BOOKED`, `BLOCKED` or `PAST` |
| `POST /bookings/quote` | Price lines, discount and total |

Uploaded photos have relative addresses, `/uploads/<name>.webp`, served by the website.

## Customers

| Path | |
|---|---|
| `POST /bookings/checkout` | `{date, slot, audience, adults, children, package_id?, activity_ids, promo_code?, phone?, notes}`. The server calculates the price. 409 when the departure is full |
| `GET /customer-auth/bookings`, `/{id}` | Own bookings only |
| `POST /customer-auth/bookings/{id}/cancel` | Until `cancellation_hours` before the trip |
| `POST /customer-auth/bookings/{id}/review` | Once, after a completed trip |

## Staff

Content (Super Admin, Admin, content editor): `/admin/{activities,packages,events,media,videos}` and `/admin/content/{sections,faqs,reviews,posts}`. `GET` lists, `POST` adds, `PATCH /{id}` changes only the fields sent, `DELETE /{id}` removes. Sections are replaced with `PUT /{key}`. A review's words cannot be changed, only `is_featured`.

Bookings (Super Admin, Admin, booking agent): `GET /admin/bookings` with `status, payment_status, q, date_from, date_to, page, page_size`, `/admin/bookings/calendar`, `/admin/customers`, `/admin/reports/summary` and `/admin/availability/blocked`.

`DELETE /admin/customers/{id}` (Super Admin only) removes the account, sessions, reviews, contact details and notes. Bookings stay without a name, so reports still add up. It answers 409 while the customer has a request or a confirmed trip.

| `POST /admin/bookings/{id}/…` | From | To |
|---|---|---|
| `confirm` | `PENDING_APPROVAL` | `CONFIRMED`, or 409 when the departure is full |
| `reject {reason}` | `PENDING_APPROVAL` | `REJECTED` |
| `cancel {reason}` | `PENDING_APPROVAL`, `CONFIRMED` | `CANCELLED` |
| `complete`, `no-show` | `CONFIRMED` | `COMPLETED`, `NO_SHOW` |
| `mark-paid {payment_method, paid_amount, payment_notes, mark_completed}` | `CONFIRMED`, `COMPLETED` | Records the payment |

Super Admin and Admin: `/admin/settings`, `/admin/users`, `/admin/audit-logs`.

## Between services

After any content change the API sends `POST {WEB_REVALIDATE_URL}` with the header `x-revalidate-secret`, and the website drops its cached content. `/healthz` says the process runs, `/readyz` that the database answers. `/metrics` is for Prometheus and is blocked at the public address.
