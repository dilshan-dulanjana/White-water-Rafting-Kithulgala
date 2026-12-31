# Kithulgala White Water Rafting

The booking platform of a rafting center on the Kelani River, Sri Lanka. Guests choose a trip on their phone, sign in, and return to exactly the trip they chose. Staff confirm bookings and edit the whole website from theirs.

| Repository | What it is | Local address |
|---|---|---|
| this one | API, background jobs, and everything needed to run and host the platform | http://localhost:8000/api/docs |
| `kithulgala-rafting-frontend` | Public website | http://localhost:3000 |
| `kithulgala-rafting-admin` | Staff app, installable on a phone | http://localhost:3001 |

FastAPI, MongoDB, Redis and Celery. Next.js 16 and Tailwind CSS. Docker, GitHub Actions, Caddy, Prometheus and Grafana.

## Run it

You need Docker, with the three repositories side by side in one folder.

```bash
cp .env.example .env
docker compose up -d --build --wait
docker compose exec api python -m app.scripts.create_admin --email you@example.com --name "Your Name"
```

An empty database gets starter packages, activities, questions and photos once. **Their prices and texts are placeholders.** Every email the platform sends appears at http://localhost:8025.

## Check it

```bash
docker compose up -d mongo
cd apps/api
uv sync
uv run pytest -n auto --cov          # against a real MongoDB
uv run ruff check app && uv run mypy app && uv run bandit -c pyproject.toml -q -r app
bash ../../deploy/tests/deploy_test.sh   # the release script, including rollback
```

Each app's repository has its own unit tests and phone-sized browser tests (`npm test`, `npm run test:e2e`).

## Read more

- [Architecture](docs/ARCHITECTURE.md): how it fits together, and why
- [Security](docs/SECURITY.md): what is protected, and how
- [Hosting and CI/CD](docs/DEVOPS_GUIDE.md): from an empty server to automatic releases
- [API contract](docs/API_CONTRACT.md): what the apps agree on

`docs/IMPLEMENTATION_BRIEF.md` and `docs/TDD.md` are the original plans, kept as history.

Proprietary. All rights reserved.
