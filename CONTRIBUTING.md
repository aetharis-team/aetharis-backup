# Contributing to Aetharis

Thank you for your interest in contributing to Aetharis. This document explains
how to set up a development environment and the conventions we follow.

## Code of Conduct

This project follows the [Contributor Covenant v2.1](CODE_OF_CONDUCT.md).

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker and Docker Compose
- PostgreSQL 16 and Redis 7 (via Docker)

### Setup

```bash
# Clone the repository
git clone https://github.com/aetharis-team/aetharis.git
cd aetharis

# One-command setup (recommended)
python3 dev.py

# Or manually:
docker compose up -d              # Start PostgreSQL + Redis
pip install -e ".[dev]"           # Install backend + dev dependencies
alembic upgrade head              # Run database migrations
uvicorn backend.main:app --reload --port 8000  # Start backend
cd frontend && npm install && npm run dev       # Start frontend
```

### Running Tests

```bash
# Backend tests
python3 -m pytest backend/tests/ -x --tb=short

# Frontend tests
cd frontend && npm test

# Linting and type checking
python3 -m ruff check backend/
python3 -m mypy backend/
cd frontend && npm run tsc
```

## Running CI Locally

You can run the same checks as CI before pushing. Make sure Docker services
are running (`docker compose up -d`).

### Backend

```bash
# Lint
ruff check backend/
ruff format --check backend/

# Type checking
mypy backend/ --exclude 'backend/tests'

# Architecture enforcement
lint-imports

# OpenAPI contract check
python3 scripts/export-openapi.py /tmp/openapi.check.json
diff <(python3 -m json.tool frontend/openapi.json) <(python3 -m json.tool /tmp/openapi.check.json)

# Tests
pytest backend/tests/ -x --tb=short -q
```

### Frontend

```bash
cd frontend

# Install dependencies
npm ci

# OpenAPI types check
npx openapi-typescript openapi.json -o /tmp/types.check.ts
diff src/api/types.generated.ts /tmp/types.check.ts

# Tests with coverage
npx vitest run --coverage

# Dependency rules
npx depcruise src --config .dependency-cruiser.cjs

# Build
npm run build

# Lint
npx eslint src/ --max-warnings=0
```

## Commit Conventions

We use [Conventional Commits](https://www.conventionalcommits.org/) with
mandatory scopes.

### Format

```
type(scope): message
```

### Types

| Type | Usage |
|------|-------|
| `feat` | New feature |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `refactor` | Code restructuring (no behavior change) |
| `test` | Adding or updating tests |
| `chore` | Maintenance, dependencies, CI |

### Scopes

Every commit must include one of these 8 scopes:

| Scope | Covers | Sub-scopes |
|-------|--------|------------|
| `cosmic-queries` | Cosmic Queries module (full-stack) | sed, history, saved, anomaly |
| `discovery-engine` | Discovery Engine module (full-stack) | rules, poi, matcher |
| `launch-risk` | Launch Risk module (full-stack) | risk-calc, orbital-data |
| `globe-3d` | Globe 3D module (full-stack) | czml, viewer |
| `formulas` | Cross-module formula feature | engine, seed, overrides |
| `core` | Auth, middleware, config, admin, health, GDPR | auth, admin, middleware, security, gdpr |
| `shared` | Shared services (orbital, LLM, data sources, cache) | orbital, llm, data-sources, cache |
| `infra` | CI, Docker, scripts, project config | ci, docker, deps |

Sub-scopes are optional: `feat(core): ...` or `feat(core/auth): ...`

### Examples

```
feat(cosmic-queries): add anomaly severity classification
fix(globe-3d/czml): handle empty TLE lines in GP JSON
refactor(core/auth): extract token validation to service layer
test(discovery-engine): add unit tests for rule evaluator
docs(infra): update deployment guide
chore(infra/deps): bump FastAPI to 0.115.3
```

## Architecture

### Backend (Python/FastAPI)

Each module in `backend/modules/` follows a 4-layer architecture:

| Layer | File(s) | Responsibility |
|-------|---------|----------------|
| Router | `router.py` | Thin adapter: dependency injection, call service, return typed schema |
| Service | `service.py` | Orchestration: coordinate calls between layers, transactions |
| Logic | `*_calculator.py`, `*_evaluator.py` | Pure stateless functions (no I/O, no DB, no cache) |
| Repository | `*_repository.py`, `*_data.py` | All I/O: SQL queries, external API calls, cache |

Key rules:
- No cross-module imports (shared code goes in `backend/shared/`)
- Use `AetharisError` hierarchy, never raw `HTTPException`
- No silent exception handling: every `except` must log and re-raise or wrap

### Frontend (React/TypeScript)

Each module in `frontend/src/modules/` follows this pattern:

| File | Contains |
|------|----------|
| `api.ts` | Pure async functions via `apiClient` |
| `keys.ts` | Query key factory (tuples `as const`) |
| `hooks.ts` | React Query wrappers using `api.ts` + `keys.ts` |
| `*.tsx` | Components consuming hooks only |

## Pull Requests

- One logical change per PR
- Reference the relevant issue (`Closes #123`)
- All CI checks must pass (tests, lint, type check)
- Add or update tests for any code change

## Reporting Bugs

Use [GitHub Issues](https://github.com/aetharis-team/aetharis/issues) with the
`type:bug` label. Include:

1. Steps to reproduce
2. Expected vs actual behavior
3. Environment details (OS, Python version, browser)

## Security Vulnerabilities

See [SECURITY.md](SECURITY.md) for the vulnerability reporting process.
