# AGENTS.md – rules for every AI agent working in this repository

## Always
- Read docs/IMPLEMENTATION_BRIEF.md, docs/SRS.md and docs/TDD.md before starting a task.
- Work on ONE task per branch/PR. Branch name: feat/<task-id>-<short-name>.
- Python: 3.12, full type hints, mypy --strict clean, ruff clean, async code for I/O.
- Every feature ships with tests (pytest). Business logic coverage >= 70%.
- Validate ALL external input with Pydantic models. Never trust client-side prices, totals or roles.
- Layering: router -> service -> repository -> database. Routers contain no business logic.
- Third-party services only through adapter interfaces in app/adapters/ (EmailPort, WhatsAppPort, MediaPort, PaymentPort, AIPort).
- All configuration from environment variables via one typed Settings class (pydantic-settings). App must fail at start-up if a required variable is missing.
- Update .env.example and docs when you add a variable or endpoint.
- Use conventional commits (feat:, fix:, test:, docs:, chore:).
- Explain non-obvious decisions in short comments; add a PR description with: what changed, how to test, threat notes (what could go wrong and which control covers it).

## Never
- Never hard-code secrets, keys, passwords or real customer data. Never print secrets in logs.
- Never log passwords, OTPs, tokens or full personal data.
- Never build raw Mongo queries from unvalidated input (block $-operators in user input).
- Never disable security checks, tests or linters to make something pass.
- Never add dependencies without stating why; prefer well-maintained packages; pin versions.
- Never invent package names: verify that a package exists on PyPI/npm before adding it.
- Never implement Phase 2 features (payments, AI) now; only keep the extension points described in the brief.
- Never merge your own PR; a human reviews and merges.

## Definition of done (per task)
- Code + tests + docs updated; ruff, mypy, pytest, bandit, pip-audit all pass locally.
- Docker Compose still starts the whole stack.
- OpenAPI schema is accurate for new endpoints.
- Acceptance criteria in the task are demonstrably met (include how you verified).

