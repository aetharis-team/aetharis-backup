# CLAUDE.md - Aetharis v0.20.0

Plateforme spatiale modulaire. Stack: FastAPI REST + React/TypeScript + PostgreSQL/Redis.

## Quick Start

```bash
docker compose up -d                                    # Postgres + Redis
pip install -e ".[dev]"                                 # Backend deps
python3 -m pytest backend/tests/ -x --tb=short          # Tests
python3 -m ruff check backend/                           # Lint
python3 -m mypy backend/                                 # Types
```

## Architecture

- `backend/core/` -- Config, database, auth, middleware, module system
- `backend/modules/` -- 4 modules domaine (cosmic_queries, discovery_engine, launch_risk, globe_3d)
- `backend/api/v1/` -- Endpoints transversaux (auth, users, admin, formulas)
- `backend/shared/` -- Data sources, external catalogs, orbital, LLM, cache, formula engine
- `backend/tests/` -- pytest + Factory Boy, structure miroir du code
- `frontend/src/` -- React + TypeScript + Tailwind + Zustand + TanStack Query

## Conventions

- TDD strict : tests AVANT code
- Conventional commits : feat: / fix: / chore: / docs: / refactor: / test:
- Python 3.12+, mypy strict, ruff
- Pas d'emojis (utiliser [OK], [WARN], [TODO])
- Repondre en francais quand l'utilisateur ecrit en francais

## Source de reference

`../App-RefactorV3/` -- lecture seule, code a migrer

## Documentation

`../Aetharis-Vault/` -- Vault Obsidian unique, ADRs + guide + diagrammes D2
