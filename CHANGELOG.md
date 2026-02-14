# Changelog

All notable changes to Aetharis will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.7.0] - 2026-02-14

### Added

- Async LLM client (`backend/shared/llm/client.py`): `LLMClient` class with `AsyncOpenAI`, factory `create_llm_client`, exponential backoff retry on transient errors, content extraction helpers (think-tag stripping, code block, JSON, repetition detection)
- LLM agent functions (`backend/shared/llm/agents.py`): `natural_language_to_adql`, `synthesize_results`, `interpret_anomaly`, `parse_user_intent` with regex fallback `_basic_intent_parsing`
- System prompt templates (`backend/shared/llm/prompts.py`): 4 constants ported from RefactorV3 (ADQL, synthesis, anomaly, intent)
- LLM config fields: `llm_local_model`, `llm_local_api_key`, `llm_timeout` in Settings
- 66 new unit tests (client: 40, agents: 17, prompts: 9)

### Changed

- Added `allowed-confusables = ["σ"]` to ruff config for scientific prompt content

## [0.6.0] - 2026-02-14

### Added

- External catalog abstraction: `ExternalCatalogSource` ABC, `ExternalMatch` dataclass, `CatalogError` exception (`backend/shared/external_catalogs/base.py`)
- SIMBAD catalog source: async queries via astroquery with Redis cache and stale fallback (`backend/shared/external_catalogs/simbad.py`)
- VSX catalog source: VizieR B/vsx/vsx adapter for variable star cross-identification (`backend/shared/external_catalogs/vsx.py`)
- Catalog matcher: haversine crossmatch with 3-tier confidence scoring (0-2": 0.95, 2-5": 0.70, 5-10": 0.40) (`backend/shared/external_catalogs/matcher.py`)
- Orbital calculations: altitude from TLE, orbital period, orbit classification (LEO/MEO/GEO/HEO) (`backend/shared/orbital/calculations.py`)
- SGP4 propagator: TEME-to-geodetic conversion via sgp4 library (`backend/shared/orbital/propagator.py`)
- CZML generator: Cesium-compatible JSON output with XSS escaping (`backend/shared/orbital/czml.py`)
- scipy>=1.12.0 dependency
- 105 new unit tests (simbad: 21, vsx: 19, matcher: 22, orbital calculations: 15, propagator: 14, czml: 14)

## [0.5.0] - 2026-02-14

### Added

- Redis cache layer with stale fallback, get_or_set cache-aside pattern, and key prefixing (`backend/shared/cache.py`)
- VizieR catalog service with 9 async query methods (Gaia, 2MASS, SDSS, AllWISE, PanSTARRS, GALEX, APASS, Hipparcos, ROSAT), SIMBAD name resolution, and crossmatch (`backend/shared/data_sources/vizier.py`)
- Space-Track.org async API client with httpx, retry with exponential backoff, re-auth on 401/403, batch NORAD ID queries, TLE checksum validation (`backend/shared/data_sources/spacetrack.py`)
- Celestrak TLE client with single-flight locking per category, async httpx, TLE text parsing (`backend/shared/data_sources/celestrak.py`)
- FastAPI dependency `get_cache()` for Redis injection (`backend/core/deps.py`)
- Factory Boy factories for astronomical test data: SpaceObjectFactory, SatelliteFactory, GpResponseFactory (`backend/tests/factories/astronomical.py`)
- fakeredis[dragonfly] dev dependency for in-memory Redis testing
- 151 new unit tests (cache: 21, vizier: 37, spacetrack: 57, celestrak: 28, factories: 8)

## [0.4.0] - 2026-02-14

### Added

- BaseModule abstract class with ModuleManifest and ModuleTier (FREE/PREMIUM) (`backend/core/base_module.py`)
- ModuleRegistry for module registration, listing, tier filtering, and route mounting (`backend/core/module_registry.py`)
- Structured exception hierarchy: AetharisError, NotFoundError, ConflictError, ForbiddenError, ServiceUnavailableError (`backend/core/exceptions.py`)
- Middleware stack: RequestIdMiddleware (UUID), SecurityHeadersMiddleware (nosniff, DENY, referrer, permissions), CORSMiddleware (`backend/core/middleware.py`)
- UserSettings model with enabled_modules JSON field and per-user uniqueness (`backend/core/models.py`)
- Middleware and exception handlers integrated in app factory (`backend/main.py`)
- 40 new unit tests (base_module: 9, registry: 8, exceptions: 9, middleware: 8, user_settings: 6)

## [0.3.0] - 2026-02-14

### Added

- Security utilities: bcrypt password hashing, JWT access/refresh tokens, API key generation with SHA-256 (`backend/core/security.py`)
- User model with UUID PK, email unique, RBAC via StrEnum (USER/PREMIUM/ADMIN) (`backend/core/models.py`)
- ApiKey model with FK to users, SHA-256 hash, expiration (`backend/core/models.py`)
- Pydantic schemas for auth: RegisterRequest, LoginRequest, TokenResponse, UserResponse (`backend/core/schemas.py`)
- FastAPI dependencies: get_db, get_current_user (JWT + API key), require_role factory (`backend/core/deps.py`)
- Auth endpoints: POST /auth/register (201), POST /auth/login, POST /auth/refresh, GET /auth/me (`backend/api/v1/auth.py`)
- Auth router integrated in main.py
- Shared test fixtures: test_engine (SQLite), test_session, test_app, test_client, test_user (`backend/tests/conftest.py`)
- 52 new unit tests (security: 18, models: 6, schemas: 6, deps: 9, auth: 13)
- Added email-validator dependency for Pydantic EmailStr

### Changed

- Switched from passlib to direct bcrypt usage (passlib incompatible with bcrypt 5.x)

## [0.2.0] - 2026-02-13

### Added

- Centralized configuration with Pydantic Settings v2 (`backend/core/config.py`)
- Async SQLAlchemy database layer (`backend/core/database.py`)
- Alembic async migration setup with autogenerate support
- 33 unit tests (config: 23, database: 6, migrations: 4)
- ADR-003: Schema PostgreSQL multi-schema
- D2 diagram: Schema database

## [0.1.0] - 2026-02-13

### Added

- Project initialization with full directory structure (backend + frontend)
- `pyproject.toml` with all backend dependencies (FastAPI, SQLAlchemy async, Pydantic, httpx, asteval, sgp4)
- Docker Compose configuration (PostgreSQL 16 + PostGIS + Redis 7)
- Testing infrastructure (pytest, pytest-asyncio, Factory Boy, conftest.py)
- Quality tooling (ruff strict, mypy strict, pip-audit)
- CI/CD pipeline (GitHub Actions: lint, type-check, test, audit)
- Documentation structure (`aetharis-docs/` with ADRs, guide, D2 diagrams)
- ADR-001: Architecture modulaire
- ADR-002: Stack technique
- Guide chapter 1: Presentation produit
- D2 diagram: Architecture globale
