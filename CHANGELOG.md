# Changelog

All notable changes to Aetharis will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-02-15

### Added

- Advanced health probes: `/health/live` (liveness, always 200) and `/health/ready` (readiness, checks DB + Redis, 503 if degraded) replacing naive `/health` endpoint (`backend/core/health.py`, `backend/main.py`)
- Structured JSON logging: `JSONFormatter` for production, pretty format for dev, `setup_logging()` integrated in app factory with request_id and exception fields (`backend/core/logging_config.py`)
- Secret key production validation: `model_validator` rejects default dev secret key when `APP_ENV=production` (`backend/core/config.py`)
- HSTS header in production (`max-age=31536000; includeSubDomains`) and CSP header tailored for Cesium (`blob:`, workers) and Google Fonts (`backend/core/middleware.py`)
- Frontend bundle splitting: `manualChunks` in vite.config.ts for vendor/i18n separation, lazy-loading all 4 module pages (CosmicQueries, DiscoveryEngine, LaunchRisk, Globe3D) reducing main bundle from ~4.7MB to 517KB (`frontend/vite.config.ts`, `frontend/src/App.tsx`)
- React ErrorBoundary class component with fallback UI and reload button (`frontend/src/shared/components/ErrorBoundary.tsx`)
- Configurable API base URL via `VITE_API_BASE_URL` env variable with `/api/v1` fallback (`frontend/src/api/client.ts`)
- Backend Dockerfile: multi-stage build, non-root appuser, gunicorn with 4 uvicorn workers (`backend/Dockerfile`, `backend/gunicorn.conf.py`)
- Frontend Dockerfile: multi-stage build (Node 20 + nginx 1.27) with gzip, SPA routing, API reverse proxy, security headers, static asset caching (`frontend/Dockerfile`, `frontend/nginx.conf`)
- Production docker-compose: 4-service stack (PostGIS 16, Redis 7, backend, frontend) with healthchecks, restart policies, named volumes, required env vars (`docker-compose.prod.yml`)
- CI/CD: frontend job (npm ci, vitest, build) and docker-build job validating both Docker images (`/.github/workflows/ci.yml`)
- Favicon SVG, meta description, theme-color in index.html
- tsconfig.build.json excluding test files from production type check
- .env.production.example template, frontend .env.example, vite-env.d.ts for env var types
- ~27 new tests (backend: ~23, frontend: ~5)

### Changed

- Development Status classifier updated to "4 - Beta" in pyproject.toml

### Dependencies

- Added `gunicorn>=22.0.0` to project dependencies

## [0.20.0] - 2026-02-15

### Added

- RGPD consent fields on User model: `consented_at`, `newsletter_opt_in`, `deletion_requested_at` with Alembic migration 007 (`backend/core/models.py`, `backend/core/schemas.py`)
- GDPRService: data export (all user tables), soft delete (48h grace period), cancel deletion, hard purge with Redis cleanup (`backend/core/gdpr_service.py`)
- RGPD endpoints: GET /auth/export, POST /auth/delete-account, POST /auth/cancel-deletion, PATCH /auth/profile (`backend/api/v1/auth.py`)
- Admin RGPD endpoints: GET /admin/gdpr/pending-deletions, POST /admin/gdpr/purge/{user_id} (`backend/api/v1/admin.py`)
- Scheduled user purge job: daily purge of users with deletion_requested_at > 48h (`backend/core/scheduler.py`)
- Full i18n infrastructure: react-i18next with EN/FR translations, 6 namespaces (common, auth, modules, admin, settings, legal), language detector, LanguageSelector component (`frontend/src/core/i18n/`)
- Internationalized all frontend pages: auth (login, register, locked module), layout (topbar, sidebar, tier badge), all 4 module pages, admin pages (`frontend/src/`)
- RGPD consent checkbox on registration: non-pre-checked checkbox required for form submission, links to privacy policy (`frontend/src/core/auth/Register.tsx`)
- Cookie consent banner: essential cookies only, localStorage persistence (`frontend/src/shared/components/CookieBanner.tsx`)
- Settings page: profile (newsletter toggle), data export (JSON download), account deletion (modal with DELETE confirmation, 48h grace period, cancel option) (`frontend/src/core/settings/SettingsPage.tsx`)
- Legal pages: Privacy Policy (GDPR-compliant structure) and Terms of Service, accessible without authentication at /privacy and /terms (`frontend/src/core/legal/`)
- ~123 new tests (backend: ~47, frontend: ~76)

### Dependencies

- Added `react-i18next`, `i18next`, `i18next-browser-languagedetector`, `i18next-http-backend` to frontend

## [0.19.0] - 2026-02-15

### Added

- PipelineRun ORM model with PipelineStatus enum (PENDING/RUNNING/SUCCESS/FAILED), composite index on (source, started_at), Alembic migration 006 (`backend/core/pipeline_models.py`, `backend/migrations/versions/006_pipeline_run_table.py`)
- DataSourceHealthChecker service: async health checks for SpaceTrack (login), Celestrak (HEAD), VizieR (TAP query) with 10s timeout, 5-min Redis TTL caching (`backend/shared/data_sources/health.py`)
- PipelineScheduler with APScheduler 3.x AsyncIOScheduler: refresh_tle (6h interval), refresh_vizier (7d interval), manual trigger via run_job_now(), lifespan-managed startup/shutdown (`backend/core/scheduler.py`, `backend/main.py`)
- Scheduler config: `scheduler_enabled` (default False), `tle_refresh_interval_hours`, `vizier_refresh_interval_hours` (`backend/core/config.py`)
- Admin pipeline endpoints: GET pipeline/status, GET pipeline/history (paginated, filterable), POST pipeline/trigger/{job_id} (`backend/api/v1/admin.py`)
- Admin health endpoint: GET health/sources returning all data source health statuses (`backend/api/v1/admin.py`)
- Admin cache endpoints: GET cache/stats (hits/misses/sets/key_count), POST cache/clear/{source} (`backend/api/v1/admin.py`)
- Pipeline response schemas: PipelineJobStatusResponse, PipelineRunResponse, PipelineHistoryResponse, DataSourceHealthResponse, CacheStatsResponse (`backend/api/v1/admin_schemas.py`)
- Shared frontend components: generic Table, Pagination, Select (`frontend/src/shared/components/`)
- AdminRoute guard: redirects non-admin users to / (`frontend/src/core/auth/AdminRoute.tsx`)
- Admin navigation: Shield icon link in Sidebar, visible only for admin users (`frontend/src/core/layout/Sidebar.tsx`)
- Admin route: lazy-loaded /admin route wrapped in AdminRoute + Suspense (`frontend/src/App.tsx`)
- Admin API layer: TypeScript types, query key factory, TanStack Query hooks (useUsers, usePipelineStatus with 30s refetch, usePipelineHistory, useSourceHealth, useCacheStats), mutation hooks (useUpdateUserRole, useTriggerPipeline, useClearCache) (`frontend/src/core/admin/`)
- AdminPage with 3 tabs: Users (table, role filter, pagination, role change), Pipeline (health cards, cache stats, scheduled jobs, trigger buttons, run history), Usage (user select, per-module daily/monthly table) (`frontend/src/core/admin/AdminPage.tsx`, `frontend/src/core/admin/tabs/`)
- ~117 new tests (backend: ~56, frontend: ~52)

### Dependencies

- Added `apscheduler>=3.10,<4` to project dependencies

## [0.18.0] - 2026-02-15

### Added

- JWT role claim: `role` field added to access token payload for middleware-level tier enforcement without DB hits (`backend/core/security.py`, `backend/api/v1/auth.py`)
- Quota configuration: `QuotaConfig` dataclass with `TIER_QUOTAS` dict defining daily/monthly request limits per role per module (`backend/core/quotas.py`)
- Redis usage tracking: `UsageTracker` with daily/monthly INCR counters, TTL expiry, fail-open on Redis errors (`backend/core/usage.py`)
- Tier enforcement middleware: `TierEnforcementMiddleware` blocks free users from premium modules (403), enforces quotas (429), increments usage counters (`backend/core/middleware.py`)
- slowapi rate limiting: per-IP rate limiting (100/min default, 5000/hr application) via slowapi middleware (`backend/core/middleware.py`, `backend/core/config.py`)
- Admin endpoints: `GET /api/v1/admin/users` (paginated, filterable), `PATCH /api/v1/admin/users/{id}/role`, `GET /api/v1/admin/usage/{id}` (`backend/api/v1/admin.py`)
- Frontend route guards: `PremiumRoute` component blocks free users with `LockedModulePage` on premium module routes (`frontend/src/core/auth/PremiumRoute.tsx`, `LockedModulePage.tsx`)
- Module sync fix: `syncFromUser()` now called in `ShellWrapper` when user role changes (`frontend/src/App.tsx`)
- Shell derives modules from `useModuleStore` instead of props (`frontend/src/core/layout/Shell.tsx`)
- Sidebar click navigation via `useNavigate` (`frontend/src/core/layout/Sidebar.tsx`)
- `TierBadge` component with role-based styling (Free/Premium/Admin) in TopBar (`frontend/src/shared/components/TierBadge.tsx`, `frontend/src/core/layout/TopBar.tsx`)
- ~92 new tests (backend: ~70, frontend: ~22)

### Changed

- Removed per-endpoint `require_role(PREMIUM, ADMIN)` from globe_3d (14 endpoints) and launch_risk (1 endpoint) routers; tier enforcement now handled globally by middleware
- Endpoints retain `get_current_user` for authentication; tier/quota checks delegated to middleware

## [0.12.0] - 2026-02-14

### Added

- Formula engine: asteval-based expression evaluator with security sandbox (`backend/shared/formula_engine.py`)
- Formula storage: FormulaDefinition + FormulaVersion models with UUID PKs, module/key indexing, JSON parameters, versioning with revert support (`backend/shared/formula_models.py`, `backend/shared/formula_repository.py`)
- Alembic migration for formula tables (`backend/migrations/versions/005_formula_tables.py`)
- FormulaProvider: async loader with triple fallback (DB -> seed -> hardcoded defaults), per-module lazy loading (`backend/shared/formula_provider.py`)
- Seed data: 18 formula definitions across 3 modules (launch_risk, cosmic_queries, discovery_engine) with scientifically sourced coefficients (`backend/shared/formula_seed.py`)
- Formula CRUD API: GET/PUT/preview/revert endpoints at `/api/v1/formulas/` with admin-only write access (`backend/api/v1/formulas.py`, `backend/api/v1/formula_schemas.py`)
- Seed data loader integrated in app startup (`backend/main.py`)
- FormulaProvider wired into launch_risk, cosmic_queries, and discovery_engine routers for DB-driven coefficients
- 151 new tests (formula engine, models, provider, repository, seed, API)

## [0.11.0] - 2026-02-14

### Added

- Globe 3D module: 3D globe visualization with satellite tracking, CZML generation, and orbital data (`backend/modules/globe_3d/`)
- ORM models: `SavedView` (g3d_saved_views) with unique (user_id, name), JSON camera_position/orientation/filters, is_default; `TrackedObject` (g3d_tracked_objects) with unique (user_id, norad_id), custom_label/color, is_favorite (`backend/modules/globe_3d/models.py`)
- Alembic migration for globe_3d tables (`backend/migrations/versions/004_globe_3d_tables.py`)
- Pydantic schemas: CameraPosition validator, 4 request schemas (SavedViewCreate/Update, TrackedObjectCreate/Update), CZMLGenerateRequest, GroundTrackParams, VisibilityParams, 6 response schemas (SavedViewResponse, TrackedObjectResponse, CZMLResponse, GroundTrackResponse, VisibilityResponse, OrbitalInfoResponse) (`backend/modules/globe_3d/schemas.py`)
- Globe3DService: CZML generation via shared orbital/czml.py, orbit propagation via propagator.py, ground track, visibility check, orbital info extraction, saved views CRUD with set_default logic, tracked objects CRUD with duplicate prevention, tracked CZML generation (`backend/modules/globe_3d/service.py`)
- API router: 15 endpoints under `/api/v1/modules/globe-3d/` -- POST /czml, GET /ground-track/{norad_id}, POST /visibility, GET /orbital-info/{norad_id}, views CRUD (GET/POST/GET/PUT/DELETE), tracked CRUD (GET/POST/PUT/DELETE), POST /tracked/czml (`backend/modules/globe_3d/router.py`)
- Module registration: Globe3DModule (PREMIUM tier, v0.11.0) registered in app factory (`backend/modules/globe_3d/__init__.py`, `backend/main.py`)
- 104 new unit tests (schema: 12, models: 14, schemas: 30, service: 22, router: 26)

## [0.10.0] - 2026-02-14

### Added

- Launch Risk module: first PREMIUM module for satellite launch risk assessment and collision analysis (`backend/modules/launch_risk/`)
- ORM model: `RiskAssessment` (lr_risk_assessments) with UUID PK, FK to users with CASCADE, 5 JSON columns (risk_factors, high_risk_objects, recommendations, optimal_windows, density_analysis), indexes on user_id and (launch_site, target_orbit) (`backend/modules/launch_risk/models.py`)
- Alembic migration for launch risk table (`backend/migrations/versions/003_launch_risk_tables.py`)
- Pydantic schemas: 10 schemas -- RiskAssessmentRequest, RiskFactorsSchema, HighRiskObjectSchema, RiskAssessmentResponse, LaunchSiteSchema/TargetOrbitSchema with list responses, OrbitalDataResponse, DataSourcesStatusResponse (`backend/modules/launch_risk/schemas.py`)
- Launch site and orbit config: 10 launch sites (Cape Canaveral, Kourou, Vandenberg, Baikonur, Jiuquan, Tanegashima, Sriharikota, Plesetsk, Mahia Peninsula, Starbase Boca Chica), 6 target orbit regimes (LEO 400km, LEO 550km Starlink, SSO 600km, MEO 20000km, GTO, GEO) (`backend/modules/launch_risk/config.py`)
- RiskService: 5-factor risk model (debris_density 0-25, collision_probability 0-30, conjunction_events 0-20, orbital_congestion 0-15, temporal 0-10), log-scale collision probability scoring aligned with NASA CARA thresholds, exponential trajectory model, vectorized NumPy distance calculations, orbital density analysis, recommendation generation, optimal launch window computation, DB persistence (`backend/modules/launch_risk/service.py`)
- Formula definitions: 15 FormulaDefinition entries prefixed `launch_risk.*` with NASA CARA source attribution for collision probability correction (`backend/modules/launch_risk/formulas.py`)
- API router: 11 endpoints under `/api/v1/modules/launch-risk/` -- sites list/detail, orbits list/detail, TLE categories/by-category, SpaceTrack status/objects, orbital-data, data-sources/status, POST /assess (PREMIUM only) (`backend/modules/launch_risk/router.py`)
- Module registration: LaunchRiskModule (PREMIUM tier, v0.10.0) registered in app factory (`backend/modules/launch_risk/__init__.py`, `backend/main.py`)
- 140 new unit tests (schema: 8, models: 9, schemas: 16, config: 9, service: 43, formulas: 14, router: 41)

## [0.9.0] - 2026-02-14

### Added

- Discovery Engine module: automated POI detection and classification (`backend/modules/discovery_engine/`)
- ORM models: `DiscoveryRule` (de_discovery_rules), `POI` (de_pois), `ExternalPOI` (de_external_pois), `POIExternalMatch` (de_poi_external_matches) with UUID PKs, FK cascades, unique constraints, composite indexes (`backend/modules/discovery_engine/models.py`)
- Alembic migration for discovery engine tables (`backend/migrations/versions/002_discovery_engine_tables.py`)
- Pydantic schemas: 2 enums (POIStatus, RulePriority), 8 request + 8 response schemas with field validation (ra 0-360, dec -90/90, score 0-100, operator regex) (`backend/modules/discovery_engine/schemas.py`)
- RulesService: stateless rule evaluation with 6 preset rules (white_dwarf_hunt, red_outliers, photometric_mismatch, missing_crossmatch, high_proper_motion, color_outliers), source enrichment (_pm_total, _photometric_sigma, _color_outlier), 9 operators, POI scoring (priority+sigma+rarity+freshness), DataFrame batch evaluation (`backend/modules/discovery_engine/rules_service.py`)
- POIService: async SQLAlchemy CRUD for POIs (create/batch/get/list/update/delete), discovery rules DB (save/list/toggle/delete with preset protection), external POI management and match linking, filtering (status/score/pagination), stats (`backend/modules/discovery_engine/poi_service.py`)
- DiscoveryMatcher: external catalog matching integration bridging POIs to SIMBAD/VSX via shared CatalogMatcher (`backend/modules/discovery_engine/matcher_integration.py`)
- Formula definitions: 6 FormulaDefinition dataclasses with coefficients for preset rule thresholds (`backend/modules/discovery_engine/formulas.py`)
- API router: 12 endpoints under `/api/v1/modules/discovery-engine/` (rules CRUD+toggle, scan with target resolution, POIs CRUD+batch+status+interpret, stats) (`backend/modules/discovery_engine/router.py`)
- Module registration: DiscoveryEngineModule (FREE tier, v0.9.0) registered in app factory (`backend/modules/discovery_engine/__init__.py`, `backend/main.py`)
- 213 new unit tests (schema: 16, models: 21, schemas: 35, rules_service: 63, poi_service: 33, matcher: 9, formulas: 7, router: 29)

## [0.8.0] - 2026-02-14

### Added

- Cosmic Queries module: first business module connecting VizierSource, RedisCache, and LLMClient (`backend/modules/cosmic_queries/`)
- ORM models: `QueryHistory` (cq_query_history) and `SavedQuery` (cq_saved_queries) with UUID PKs, FK to users, JSON params (`backend/modules/cosmic_queries/models.py`)
- Alembic migration for cosmic queries tables (`backend/migrations/versions/001_cosmic_queries_tables.py`)
- Pydantic schemas: 6 request + 8 response schemas with field validation (ra, dec, radius, sigma ranges) (`backend/modules/cosmic_queries/schemas.py`)
- CatalogService: catalog listing, object resolution, single/multi-catalog queries, crossmatch, LLM status/interpretation, query history persistence (`backend/modules/cosmic_queries/service.py`)
- AnomalyService: stateless anomaly detection with corrected Gaia EDR3 photometric formulas (Table 5.6 Gaia/SDSS, Table 5.7 Gaia/2MASS), astrometric vectorized detection, color range checks, missing crossmatch detection (`backend/modules/cosmic_queries/anomaly_service.py`)
- Formula definitions: 5 FormulaDefinition dataclasses with EDR3 coefficients, severity thresholds, score weights, color range limits (`backend/modules/cosmic_queries/formulas.py`)
- API router: 13 endpoints under `/api/v1/modules/cosmic-queries/` (catalogs, resolve, query, multi, crossmatch, anomalies, interpret, llm/status, history, favorite, saved-queries CRUD) (`backend/modules/cosmic_queries/router.py`)
- Module registration: CosmicQueriesModule (FREE tier, v0.8.0) registered in app factory (`backend/modules/cosmic_queries/__init__.py`, `backend/main.py`)
- 143 new unit tests (schema: 9, models: 12, schemas: 25, service: 35, anomaly_service: 26, formulas: 14, router: 22)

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
- Documentation structure (`Aetharis-Vault/` with ADRs, guide, D2 diagrams)
- ADR-001: Architecture modulaire
- ADR-002: Stack technique
- Guide chapter 1: Presentation produit
- D2 diagram: Architecture globale
