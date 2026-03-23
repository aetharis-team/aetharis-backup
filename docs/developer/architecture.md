# Architecture

## Overview

Aetharis follows a modular architecture with clear separation between
backend and frontend, and between domain modules.

```
aetharis/
  backend/           # Python/FastAPI REST API
    core/            # Config, database, auth, middleware, module system
    modules/         # 4 domain modules (isolated)
    api/v1/          # Transversal endpoints (auth, users, admin, formulas)
    shared/          # Shared services (orbital, LLM, data sources, cache)
    tests/           # pytest test suite (mirrors source structure)
    migrations/      # Alembic database migrations
  frontend/          # React/TypeScript SPA
    src/
      api/           # HTTP client (axios) + TanStack Query config
      core/          # Auth, layout, settings, routing
      modules/       # 4 module UIs (isolated)
      shared/        # Design system components
      store/         # Zustand global stores
```

## Backend: 4-Layer Pattern

Each backend module follows a strict 4-layer architecture:

| Layer | Files | Responsibility |
|-------|-------|----------------|
| **Router** | `router.py` | HTTP adapter: dependency injection, call service, return schema |
| **Service** | `service.py` | Orchestration: coordinate layers, manage transactions |
| **Logic** | `*_calculator.py`, `*_evaluator.py` | Pure stateless functions (no I/O) |
| **Repository** | `*_repository.py`, `*_data.py` | All I/O: SQL, external APIs, cache |

Key invariants:

- **No cross-module imports** -- shared code goes in `backend/shared/`
- **Error hierarchy** -- all errors use `AetharisError` subclasses, never raw `HTTPException`
- **No silent exceptions** -- every `except` must log and re-raise or wrap

## Frontend: api/keys/hooks Pattern

Each frontend module follows this file convention:

| File | Contains |
|------|----------|
| `api.ts` | Pure async fetch functions via `apiClient` |
| `keys.ts` | TanStack Query key factory (tuples `as const`) |
| `hooks.ts` | React Query hooks wrapping `api.ts` with `keys.ts` |
| `*.tsx` | Components that consume hooks only |

## Infrastructure

- **Database**: PostgreSQL 16 with async SQLAlchemy 2.0 + asyncpg
- **Cache**: Redis 7 with hiredis
- **Auth**: JWT (HS256) with access + refresh tokens
- **Migrations**: Alembic with async support
- **Task scheduling**: APScheduler for periodic data refresh

## Module System

Modules are registered dynamically via `BaseModule` + `ModuleManifest`.
Each module declares its name, version, tier (free/premium), and router.
The module system mounts routers at `/api/v1/{module-name}`.
