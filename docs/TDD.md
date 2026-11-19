# Kithulgala Rafting - Technical Design Document (TDD) v1.0

## 1. System Context & Overview
Platform for local and foreign tourists to browse rafting packages, view media/videos, book with email verification, and contact the business on WhatsApp.
Staff manage all aspects via an Admin Dashboard.

## 2. Technology Choices
- API: FastAPI (Python 3.12 async) with Pydantic v2 and Beanie ODM
- DB: MongoDB Atlas (or local container) + Redis (BullMQ/Celery)
- Frontend: Next.js 15 (App Router) + TypeScript + Tailwind CSS
- Design Tokens:
  - Forest Green: `#1F5130`
  - Leaf Green: `#4C9A2A`
  - Sun Yellow: `#F4B400`
  - Earth Brown: `#5B3A29`
  - Charcoal: `#121212`
  - Cream: `#F8F4E9`

## 3. Data Collections
- `users`: User credentials, Argon2id hash, role, MFA secrets, lockout
- `sessions`: Token hash, refresh family, TTL
- `categories`: Taxonomies for packages, blogs, videos
- `packages`: Adventure packages, pricing tiers (local/foreign, adult/child), inclusions, itinerary, images, SEO
- `slot_inventory`: Atomic availability tracking per package, date, and slot
- `bookings`: Booking lifecycle, guest snapshots, price calculation, status, OTP hold
- `email_verifications`: OTP hash, expiry (TTL), attempts
- `customers`: Profiles, consent tracking, booking history
- `consents`: Channel opt-in/opt-out audit trail
- `events` & `promo_codes`: Marketing discounts, time-limited campaigns
- `media` & `videos`: Cloudinary assets and YouTube video references
- `posts`, `faqs`, `reviews`: Dynamic CMS content
- `settings`: Singleton store for contact info, currency fx rates, SEO defaults
- `audit_logs`: Immutable append-only audit trail
- `payments`: Phase 2 reserved schema

## 4. Security & Architecture Decision Records (ADRs)
- ADR-01: Modular Monolith API
- ADR-02: Embed read-mostly content, reference transactional data
- ADR-03: SlotInventory collection with atomic counters to prevent overbooking
- ADR-04: Short JWT access token + rotating refresh token in HttpOnly cookies
- ADR-05: On-demand ISR revalidation via signed webhook
- ADR-06: WhatsApp Cloud API with opt-in compliance
- ADR-07: Ports and adapters pattern (EmailPort, WhatsAppPort, MediaPort, PaymentPort, AIPort)
- ADR-08: Transactional outbox for domain events
- ADR-09: Environment schema validation at start-up

