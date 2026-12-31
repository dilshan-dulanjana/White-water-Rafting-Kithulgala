# Architecture

```mermaid
flowchart LR
  guest([Guest]) --> caddy
  staff([Staff]) --> caddy
  caddy[Caddy, HTTPS] --> web[web: Next.js]
  caddy --> admin[admin: Next.js]
  caddy --> api[api: FastAPI]
  web -- private network --> api
  api -- "content changed" --> web
  api --> mongo[(MongoDB)]
  api --> redis[(Redis)]
  redis --> worker[worker: Celery]
  beat[beat: schedule] --> redis
  worker --> email[Email provider]
```

## Inside the API

`app/modules/<feature>` holds everything about one feature: `models` (what is stored), `router` (public), `admin_router` (staff), and `service` where there are rules to enforce. Routers check input and role, services decide, models store.

Things that touch the outside world sit behind an interface in `app/adapters` (`EmailPort`, `MediaPort`). The provider is chosen by one setting, so changing it changes no feature code.

**To add a feature:** create its module, list its router in `app/main.py`, list its models in `app/db/init.py`, and add tests. **To add a home page section:** add a model in `sections_defaults.py`, draw it in the website's `page.tsx`, and list it in the admin's `content/page.tsx`.

## The booking journey

1. Choices live in the address: `/book?package=classic-rafting&date=2027-01-05&slot=08:00`. A link can be shared, and a reload loses nothing.
2. A visitor who is not signed in goes to `/login?next=<that address>`. Registering keeps `next` as well. Afterwards they land on the same choices. `next` only accepts paths on this website.
3. The price shown is a quote from the API. Checkout calculates it again on the server; no price is accepted from the browser.
4. A request is `PENDING_APPROVAL` until staff confirm it. Confirming takes a place in that departure in one atomic step, so two staff cannot fill the last place twice.
5. Emails are jobs for the worker. A slow email provider never delays a guest.

```mermaid
stateDiagram-v2
  [*] --> PENDING_APPROVAL
  PENDING_APPROVAL --> CONFIRMED
  PENDING_APPROVAL --> REJECTED
  PENDING_APPROVAL --> CANCELLED
  PENDING_APPROVAL --> EXPIRED: trip time passed
  CONFIRMED --> COMPLETED
  CONFIRMED --> NO_SHOW
  CONFIRMED --> CANCELLED
```

## Decisions

| Decision | Because | The cost |
|---|---|---|
| One API with modules, not microservices | One small team and one database. Modules keep the borders without network calls between them | All of it scales together |
| Money as whole cents | `0.1 + 0.2` is not `0.3` in floating point | Divide by 100 to display |
| Prices, names and discounts copied onto each booking | Changing a package must not change what a guest agreed to | Some repeated data |
| Pages cached until staff edit something | Fast for guests, and edits show at once. The API calls `/api/revalidate` after each change | A shared secret between two services |
| Tests use a real MongoDB | Unique indexes and atomic updates are the design. A fake would hide those bugs | Tests need Docker |
| One server with Docker Compose, not Kubernetes | Matches the traffic and the budget | A release or a server fault can mean a short pause |

## Roles

| | Super Admin | Admin | Content editor | Booking agent |
|---|---|---|---|---|
| Bookings, calendar, customers, reports | yes | yes | | yes |
| Home page, packages, activities, offers, photos, reviews | yes | yes | yes | |
| Settings, activity log | yes | yes | | |
| Manage editors and agents | yes | yes | | |
| Manage Admins | yes | | | |
| Delete a customer's details | yes | | | |

Customers have separate accounts and separate tokens, which staff addresses do not accept.
