# Aetharis Codebase Map

> Generated 2026-03-18 by Mercator AI. 486 source files across backend, frontend, scripts, and CI.

## Project Overview

**Aetharis** is a modular space operations platform for orbital analysis, anomaly detection, launch risk assessment, and 3D satellite visualization. Stack: FastAPI (Python 3.12) + React/TypeScript + PostgreSQL/PostGIS + Redis.

```
aetharis/
  backend/           Python backend (FastAPI + SQLAlchemy async + Alembic)
    api/v1/          Cross-cutting REST endpoints (auth, admin, formulas, status, debug)
    core/            Framework layer (config, DB, auth, middleware, module system)
    modules/         4 domain modules (cosmic_queries, discovery_engine, launch_risk, globe_3d)
    shared/          Shared services (data sources, catalogs, formulas, LLM, orbital, cache)
    migrations/      Alembic migrations (000-011)
    tests/           pytest + Factory Boy, mirrors source structure
  frontend/          React 19 + TypeScript + Vite + Tailwind v4
    src/core/        Auth, layout, admin, settings, i18n, legal
    src/modules/     4 module UIs mirroring backend modules
    src/shared/      Design system components, hooks, types, utils
    src/store/       Zustand stores (auth, modules)
    src/api/         API client, formula hooks
  scripts/           Debug tools, CI scripts, data generation
  .github/           CI workflows + issue templates
  docs/              Audit reports, findings backlog, plans
```

---

## Architecture

### Request Flow

```
Client -> CORS -> SlowAPI rate limit -> SecurityHeaders -> TierEnforcement
  -> RequestLogging -> RequestId -> Route handler -> Response
```

- **TierEnforcement**: stateless JWT decode (no DB), checks module tier vs role, atomic Redis quota check (Lua script). Catches all exceptions in token decode path (not just PyJWTError) to prevent crashes.
- **Route-level auth**: `get_current_user()` does full DB lookup; supports both Bearer JWT and X-API-Key
- **Correlation ID**: set by `RequestIdMiddleware` into ContextVar, injected into all logs and error responses. Sanitizes incoming `X-Request-ID` (strips control chars, caps at 64 chars).
- **IP resolution**: `_get_client_ip()` only trusts X-Forwarded-For when peer IP is in `trusted_proxies` CIDRs
- **Security headers**: CSP permits `blob:` for Cesium/Aladin workers, `wasm-unsafe-eval` for WebAssembly, explicit allowlist for CDS Aladin servers and OSM tiles

### Module System

Modules implement `BaseModule` (ABC) with a `ModuleManifest` (name, tier, version). Statically registered in `main.py`. Mounted at `/api/v1/modules/{kebab-name}/`. The registry is queried by `TierEnforcementMiddleware` for tier checks.

| Module | Tier | Version | Domain |
|--------|------|---------|--------|
| cosmic_queries | FREE | 0.8.0 | Astronomical catalog queries, crossmatch, anomaly detection |
| discovery_engine | FREE | 0.9.0 | Automated POI discovery via configurable rules |
| launch_risk | PREMIUM | 0.10.0 | 5-factor launch risk assessment with SGP4 propagation |
| globe_3d | PREMIUM | 0.11.0 | 3D satellite visualization (CesiumJS + CZML) |

### Startup Sequence

```
create_app():
  1. setup_logging()
  2. FastAPI(lifespan=lifespan)
  3. UsageTracker (Redis)
  4. install_middleware(registry, usage_tracker)
  5. install_exception_handlers()
  6. Mount static routers (auth, admin, formulas, status, debug)
  7. registry.mount_routes()

lifespan():
  8. Engine + session_maker
  9. seed_formulas() (idempotent, best-effort)
  10. LLM client connect (best-effort)
  11. Celestrak TLE cache warmup (best-effort, all categories)
  12. PipelineScheduler.start() (enabled by default)
```

---

## Backend: Core (`backend/core/`)

| File | Purpose | Key Exports |
|------|---------|-------------|
| `config.py` | Pydantic Settings v2, env-based config | `Settings`, `get_settings` |
| `database.py` | Async SQLAlchemy engine factory | `Base`, `create_async_engine_from_url` |
| `security.py` | Stateless bcrypt/JWT/API-key utils | `hash_password`, `verify_password`, `create_access_token`, `decode_token` |
| `middleware.py` | All middleware + `install_middleware` | `RequestIdMiddleware`, `TierEnforcementMiddleware`, `SecurityHeadersMiddleware`, `RateLimitDep` |
| `models.py` | User/ApiKey/UserSettings ORM | `User`, `UserRole`, `ApiKey`, `UserSettings` |
| `schemas.py` | Auth request/response Pydantic models | `RegisterRequest`, `LoginRequest`, `LoginResponse`, `UserResponse` |
| `base_module.py` | Module ABC and manifest | `BaseModule`, `ModuleManifest`, `ModuleTier` |
| `module_registry.py` | Dict-based module registry | `ModuleRegistry` |
| `deps.py` | FastAPI dependencies (DB, cache, auth) | `get_db`, `get_cache`, `get_current_user`, `require_role` |
| `exceptions.py` | Domain exceptions + global handlers | `AetharisError`, `NotFoundError`, `install_exception_handlers` |
| `correlation.py` | ContextVar for request correlation IDs | `correlation_id_var`, `CorrelationIdFilter` |
| `health.py` | DB/Redis health probes | `HealthService` |
| `logging_config.py` | JSON (prod) / pretty (dev) logging | `setup_logging`, `JSONFormatter` |
| `cookies.py` | httpOnly refresh token cookie mgmt | `set_refresh_cookie`, `clear_refresh_cookie` |
| `gdpr_service.py` | GDPR export, soft-delete, purge | `GDPRService` |
| `pipeline_models.py` | Pipeline audit trail ORM | `PipelineRun`, `PipelineStatus` |
| `quotas.py` | Static tier quotas + path resolution | `TIER_QUOTAS`, `get_quota`, `resolve_module_from_path` |
| `scheduler.py` | APScheduler jobs (TLE, VizieR, GDPR purge) | `PipelineScheduler` |
| `usage.py` | Atomic Redis quota tracking (Lua script) | `UsageTracker` |

### Scheduler Jobs

| Job | Interval | Source |
|-----|----------|--------|
| `refresh_tle` | `tle_refresh_interval_hours` (default 6h) | Celestrak all categories |
| `refresh_vizier` | `vizier_refresh_interval_hours` (default 168h/7d) | All 9 CATALOGS |
| `purge_deleted_users` | 24h | Users past 48h grace period |

---

## Backend: API (`backend/api/v1/`)

### Auth (`/auth`)

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/auth/register` | public | Create account (SEC-3: no email enumeration) |
| POST | `/auth/login` | public | Authenticate, issue tokens (lockout after 5 failures) |
| POST | `/auth/refresh` | cookie | Rotate refresh token (JTI blacklist) |
| POST | `/auth/logout` | bearer | Blacklist refresh JTI, clear cookie |
| GET | `/auth/me` | bearer | Current user profile |
| GET | `/auth/export` | bearer | GDPR full data export |
| POST | `/auth/delete-account` | bearer | Soft deletion (48h grace) |
| POST | `/auth/cancel-deletion` | bearer* | Cancel pending deletion (*allows inactive) |
| PATCH | `/auth/profile` | bearer | Update newsletter preference |

### Admin (`/admin`)

All routes require `role=admin`.

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/admin/users` | Paginated user list with role filter |
| PATCH | `/admin/users/{id}/role` | Change role (self-demotion blocked) |
| GET | `/admin/usage/{user_id}` | Per-user usage stats |
| GET/POST | `/admin/pipeline/*` | Pipeline status, history, manual trigger |
| GET | `/admin/health/sources` | External data source health |
| GET/POST | `/admin/cache/*` | Cache stats, invalidation |
| GET/POST | `/admin/gdpr/*` | Pending deletions, force purge |

### Formulas (`/formulas`)

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/formulas` | user | List formulas (filter by module/category) |
| GET | `/formulas/by-key/{key}` | user | Get single formula |
| GET | `/formulas/by-key/{key}/versions` | user | Version history |
| POST | `/formulas/by-key/{key}/preview` | user | Evaluate with variables |
| PUT | `/formulas/by-key/{key}` | admin | Update formula (validates expression) |
| POST | `/formulas/by-key/{key}/revert` | admin | Revert to specific version |
| GET/PUT/DELETE | `/formulas/by-key/{key}/my-override` | user | Per-user parameter overrides |

### Other

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/status/summary` | user | Simplified system health for non-admins |
| POST | `/debug/client-errors` | user | Frontend error logging (dev only) |

---

## Backend: Domain Modules (`backend/modules/`)

### cosmic_queries

Queries professional astronomical catalogs (Gaia, 2MASS, SDSS, AllWISE, PanSTARRS, GALEX, APASS, Hipparcos) via VizieR. Crossmatch across catalogs, statistical anomaly detection, LLM-powered interpretation.

**Models**: `QueryHistory`, `SavedQuery` (tables `cq_*`)

**Key endpoints**: `GET /query/{catalog}`, `GET /crossmatch`, `POST /anomalies`, `POST /anomalies/interpret`, `POST /query/interpret` (NL->ADQL via LLM)

**Services**: `CatalogService` (VizieR queries, crossmatch, history cap with archival)

**Shared deps**: VizierSource, AnomalyService, FormulaProvider, LLMClient, RedisCache

### discovery_engine

Automated astronomical object discovery. Scans sky regions, runs anomaly detection, evaluates configurable rules, persists Points of Interest (POIs). External catalog matching (SIMBAD, VSX).

**Models**: `DiscoveryRule`, `POI`, `ExternalPOI`, `POIExternalMatch` (tables `de_*`)

**Key endpoints**: `POST /scan` (full pipeline: Gaia query -> anomalies -> rules -> persist), `GET /pois`, `POST /pois/batch` (cross-module from cosmic_queries), `POST /pois/{id}/interpret`

**Architecture** (4-service split):

| File | Role | Key Exports |
|------|------|-------------|
| `service.py` | Orchestration (scan pipeline, batch create, interpret) | `DiscoveryService` |
| `poi_service.py` | POI + ExternalPOI CRUD, match linking | `POIService` |
| `rule_repository.py` | Rule CRUD (SQLAlchemy) | `RuleRepository` |
| `rules_service.py` | In-memory rule management, scoring, 6 preset rules | `RulesService`, `RuleCondition`, `POIResult`, `compute_poi_score` |
| `rule_evaluator.py` | Stateless condition evaluation engine | `RuleEvaluator` |
| `matcher_integration.py` | External catalog matching (SIMBAD, VSX) | `DiscoveryMatcher` |

**Dependency flow**:
```
router -> RuleRepository (rules CRUD), POIService (POI read/update/delete),
          DiscoveryService (scan, batch, interpret)
            -> POIService + RuleRepository + RulesService(RuleEvaluator)
            -> AnomalyService + FormulaProvider + VizierSource + LLMClient
```

**6 preset rules**: `preset_wd` (white dwarfs), `preset_red` (red giants), `preset_phot` (photometric outliers), `preset_miss` (missing data), `preset_hpm` (high proper motion), `preset_color` (color outliers)

### launch_risk

5-factor risk assessment for satellite launches. Fetches live TLE data, SGP4 propagation, collision probability, optimal launch windows.

**Models**: `RiskAssessment` (table `lr_*`)

**Key endpoints**: `POST /assess` (full 5-factor analysis), `GET /sites` (10 sites), `GET /orbits` (6 regimes), `GET /tle/{category}`, `GET /spacetrack/*`, `GET /assessments`, `DELETE /assessments/{id}`

**5 risk factors**: debris_density (25pts), collision_probability (30pts, NASA CARA log-scale), conjunction_events (20pts), orbital_congestion (15pts), temporal (10pts)

**Architecture** (4-file split):

| File | Role | Key Exports |
|------|------|-------------|
| `service.py` | Thin facade, CRUD, formula loading | `RiskService` |
| `risk_calculator.py` | Pure stateless math (no I/O, no DB) | `RiskFactors`, `assess_launch_risk`, `calculate_risk_factors`, `generate_optimal_windows` |
| `orbital_data.py` | I/O layer: SGP4 propagation, TLE fetch, SpaceTrack | `OrbitalDataService` |
| `config.py` | Static data: 10 launch sites, 6 orbit regimes | `LAUNCH_SITES`, `TARGET_ORBITS`, `get_site_details`, `get_orbit_details` |

**Dependency flow**:
```
router -> config (sites/orbits), RiskService (facade)
            -> risk_calculator (pure math, leaf node)
            -> OrbitalDataService (Celestrak, SpaceTrack, SGP4)
            -> FormulaProvider, RedisCache
```

### globe_3d

3D satellite visualization for CesiumJS. CZML generation, ground tracks, visibility checks, orbital element reporting.

**Models**: `SavedView`, `TrackedObject` (tables `g3d_*`)

**Key endpoints**: `POST /czml` (CZML packets by NORAD IDs or category), `GET /ground-track/{norad_id}`, `POST /visibility`, `GET /orbital-info/{norad_id}`

**Services**: `Globe3DService` (CZML generation, SGP4 propagation, Lagrange interpolation)

**Shared deps**: Celestrak, orbital propagator/calculations/CZML, RedisCache

---

## Backend: Shared Services (`backend/shared/`)

### Data Sources

| File | External API | Purpose |
|------|-------------|---------|
| `data_sources/celestrak.py` | CelesTrak GP API | TLE fetch, per-category locking, 6h cache, stale fallback |
| `data_sources/spacetrack.py` | Space-Track.org | Authenticated TLE + debris/rocket body data, TLE checksum validation, session cookies |
| `data_sources/vizier.py` | VizieR TAP + SIMBAD | Query engine with Redis caching, stale fallback, mock data mode |
| `data_sources/vizier_catalogs.py` | -- | Declarative catalog configs: 9 catalogs (CATALOGS, CATALOG_CONFIGS, CATALOG_INFO) |
| `data_sources/health.py` | all three | Reachability probes, 5min cache |

### External Catalogs

| File | Purpose |
|------|---------|
| `external_catalogs/base.py` | ABC + `ExternalMatch` dataclass |
| `external_catalogs/simbad.py` | SIMBAD adapter (general objects) |
| `external_catalogs/vsx.py` | VSX adapter (variable stars via VizieR) |
| `external_catalogs/matcher.py` | Multi-catalog matcher, Haversine separation, confidence scoring |

### Formula Engine

| File | Purpose |
|------|---------|
| `formula_engine.py` | Sandboxed `asteval` evaluator (500 char, 2s timeout, no imports, inf/NaN guard, exponent cap 1000) |
| `formula_models.py` | ORM: `shared_formulas`, `shared_formula_versions`, `shared_user_formula_overrides` |
| `formula_repository.py` | Full CRUD + versioning + seed upsert |
| `formula_provider.py` | 4-level coefficient resolver: user override -> DB global -> seed -> default |
| `formula_seed.py` | 26 canonical formulas (5 cosmic_queries + 14 launch_risk + 7 discovery_engine) |

### LLM Integration

| File | Purpose |
|------|---------|
| `llm/client.py` | LM Studio async client, 3-retry, chain-of-thought stripping |
| `llm/agents.py` | 4 agents: NL->ADQL, result synthesis, anomaly interpretation, intent parsing |
| `llm/prompts.py` | System prompts (Gaia DR3 schema, French output, strict formats) |

### Orbital Mechanics

| File | Purpose |
|------|---------|
| `orbital/calculations.py` | TLE parameter extraction (altitude, period, orbit classification) |
| `orbital/propagator.py` | SGP4 propagation (thread executor), TEME->geodetic, visibility check |
| `orbital/czml.py` | CZML packet generation for CesiumJS (Lagrange interpolation, color by type) |

### Other

| File | Purpose |
|------|---------|
| `cache.py` | Redis abstraction: logical TTL envelope (2x physical), stale fallback, stats |
| `anomaly_service.py` | Cross-catalog anomaly detection (photometric/astrometric/color/missing), composite scoring |

### Shared Service Usage Matrix

| Service | cosmic_queries | discovery_engine | launch_risk | globe_3d |
|---------|:---:|:---:|:---:|:---:|
| RedisCache | x | x | x | x |
| VizierSource | x | x | | |
| Celestrak | | | x | x |
| SpaceTrack | | | x | |
| AnomalyService | x | x | | |
| FormulaProvider | x | x | x | |
| LLMClient | x | x | | |
| CatalogMatcher | | x | | |
| Orbital propagator | | | x | x |
| Orbital calculations | | | x | x |
| CZML generator | | | | x |

---

## Frontend (`frontend/src/`)

### Tech Stack

React 19, TypeScript (strict), Vite, Tailwind v4, Zustand, TanStack Query v5, i18next, Motion, Zod, Axios, Lucide icons, CesiumJS (Resium), Aladin Lite v3, KaTeX, @visx, @react-pdf/renderer, html2canvas, sonner.

### Routing

```
/login, /register                          Public
/privacy, /terms                           Public (lazy)
/ (ProtectedRoute > Shell)
  /                                        HomePage
  /modules/cosmic-queries                  CosmicQueriesPage
  /modules/discovery-engine               DiscoveryEnginePage
  /modules/launch-risk                    PremiumRoute > LaunchRiskPage
  /modules/globe-3d                       PremiumRoute > Globe3DPage
  /settings                               SettingsPage
  /admin                                  AdminRoute > AdminPage
```

All module pages are code-split (`React.lazy`) and wrapped in `ErrorBoundary`.

### State Management

| Concern | Solution |
|---------|----------|
| Auth / session | Zustand `useAuthStore` (in-memory token, computed `isAdmin`/`isPremium`) |
| Module definitions | Zustand `useModuleStore` (static defs, syncs premium on login) |
| Server data | TanStack Query (per-module key factories, staleTime 30s) |
| Form / UI state | Local `useState` |
| Persistence | localStorage for sky-view size, cookie consent, language |

### API Client

- Axios, `baseURL = VITE_API_BASE_URL || "/api/v1"`, `withCredentials: true`
- Request interceptor: injects `Bearer` from Zustand
- Response interceptor: 401 -> queues requests -> `POST /auth/refresh` -> replays
- Timing interceptor: logs `[API] METHOD url STATUS duration [correlationId]`

### Error Reporter

- `initErrorReporter()` installs global `window.error` + `window.unhandledrejection` listeners
- Always logs to `console.error`; in dev mode POSTs to `/debug/client-errors` with auth token
- `report(err)` for manual catch handling (used by PDF export)

### Design System (Tailwind Custom Tokens)

- Backgrounds: `void` (darkest), `obsidian` (cards), `slate` (elevated), `graphite` (borders)
- Text: `text-primary`, `text-secondary`, `text-tertiary`
- Accents: `stellar` (primary), `signal` (secondary), `emission` (success), `flare` (danger), `caution` (warning), `frost` (muted interactive)
- Fonts: `font-display` (headings), `font-data` (monospace)

### Shared Components

Button (4 variants), Card (hoverable, spectralColor), Modal (focus trap, scroll lock), Tabs (ARIA, keyboard nav), Table (generic Column<T>[]), Badge, Select, Pagination, FormulaDisplay (KaTeX), FormulaParameterPanel (per-user overrides), ParameterSlider, TierBadge, LanguageSelector, CookieBanner, ErrorBoundary, LoadingSpinner.

### Module Pages

All follow the same pattern: title + Tabs + conditional tab panels. Each has a co-located `api.ts` with TanStack Query hooks and `types.ts`.

| Module | Tabs | Key Components |
|--------|------|----------------|
| cosmic-queries | search, results, anomalies, history, diagram, options | AladinViewer, HRDiagram (@visx), SkyViewPanel (resizable, lazy Aladin), NLQueryInput, CoordinateInput, PDFExportButton |
| discovery-engine | scan, pois, rules, stats, options | ScanForm, RuleForm, POICard, POIDetailModal, StatusBadge |
| globe-3d | globe, tracked, views | CesiumGlobe (Resium, WebGL stability hardened), CategorySelector, OrbitalInfoPanel, TrackedObjectForm |
| launch-risk | config, results, windows, history, options | SiteSelector, OrbitSelector, RiskScoreDisplay, RiskFactorsCard, HighRiskObjectsTable, DensityAnalysisCard |

### PDF Export (cosmic-queries)

Generates downloadable PDF reports from query results. Heavy dependencies (`@react-pdf/renderer`, `html2canvas`) are dynamically imported at click time.

| File | Purpose |
|------|---------|
| `PDFExportButton.tsx` | Trigger button: captures sky view canvas + HR diagram, assembles and downloads PDF |
| `pdf/ReportDocument.tsx` | Root `<Document>` composing 1-2 pages |
| `pdf/ReportDataPage.tsx` | Page 1: metadata grid, sky view image, data table (max 50 rows, Gaia columns) |
| `pdf/ReportAnalysisPage.tsx` | Page 2: HR diagram image, anomaly summary + by-type breakdown + top-5 list |
| `pdf/reportStyles.ts` | Design tokens + StyleSheet matching Aetharis palette |

### SkyViewPanel (cosmic-queries)

Collapsible, resizable panel wrapping `AladinViewer` (lazy-loaded on first open). Survey selector (DSS2/2MASS/AllWISE/SDSS9/Pan-STARRS), projection selector, coordinate grid toggle, anomaly filter, live RA/Dec/FOV status bar.

- `usePanelResize` hook: localStorage persistence, mouse-drag resize (200-600px), double-click reset
- Animated open/close via `motion/react`

### CesiumGlobe WebGL Stability (globe-3d)

4 hardening fixes applied to CesiumGlobe:
1. **visibilitychange listener**: pauses clock when tab hidden, resumes + requestRender on restore
2. **WebGL context release**: manually calls `WEBGL_lose_context.loseContext()` on unmount
3. **`full={false}`**: prevents Resium fullscreen layout takeover
4. **`requestRenderMode`**: renders on demand only (`maximumRenderTimeChange=Infinity`)

Falls back to OSM tiles when no Cesium Ion token is configured.

### Settings Page

Three sections: Profile (newsletter opt-in), Data Export (JSON download), Account Deletion (requires typing "DELETE" to confirm, 48h grace period with cancel option).

---

## Infrastructure

### Database

PostgreSQL 16 + PostGIS. 12 Alembic migrations (000-011):
- 000: Core tables (users, api_keys, user_settings)
- 001-004: Per-module tables (cq_, de_, lr_, g3d_)
- 005: Formula tables (shared_formulas, shared_formula_versions)
- 006: pipeline_run
- 007: GDPR fields
- 008-011: Indexes, FK fixes, archival, user overrides

### Docker

- Dev: postgres + redis only (app runs locally)
- Prod: postgres + redis + backend (gunicorn 4 workers) + frontend (nginx)

### CI/CD

| Workflow | Trigger | Gates |
|----------|---------|-------|
| backend-ci | push/PR to main (backend/**) | ruff lint+format, mypy strict, type-ignore baseline <=40, noqa+pragma baseline <=30, phantom tests <=3, pytest 80% coverage |
| frontend-ci | push/PR to main (frontend/**) | vitest + coverage, tsc build, ts-expect-error baseline = 0 |
| main-guard | CI failure on main | Creates/comments GitHub issue (branch protection substitute) |

### Git Hooks (Husky 9)

- **pre-commit**: ruff check + format (backend), tsc --noEmit (frontend)
- **pre-push**: pytest -x (backend changed files), vitest (frontend changed files)

### Scripts

| Script | Purpose |
|--------|---------|
| `dev.py` | Full-stack launcher (docker, venv, migrations, frontend, services) |
| `scripts/debug/debug-health.sh` | API + Postgres + Redis + Docker health check |
| `scripts/debug/debug-api.sh` | API request with full diagnostics + auto-token save |
| `scripts/debug/debug-db.sh` | PostgreSQL diagnostics (tables, counts, connections, size) |
| `scripts/debug/debug-logs.sh` | Structured log search/filter (JSON + plain text) |
| `scripts/debug/debug-trace.sh` | Trace request by correlation ID |
| `scripts/start-debug.sh` | Uvicorn + debugpy for VS Code |
| `scripts/smoke-test.sh` | Post-deploy sanity check |
| `scripts/seed-qa.py` | Seed 5 QA accounts (user/premium/admin/inactive/pending) |
| `scripts/generate-hr-reference.py` | Generate HR diagram background data from Hipparcos |
| `scripts/check-phantom-tests.py` | Detect assertion-free tests (AST analysis) |
| `scripts/quality-health.sh` | Pre-push quality infrastructure verification |

---

## Cross-Module Data Flow

```
cosmic_queries ----batch POIs----> discovery_engine
                                     |
VizierSource <----catalog queries----+
                                     |
AnomalyService <----detection--------+
FormulaProvider <----coefficients----+-----> launch_risk
                                     |          |
LLMClient <----interpretation--------+     Celestrak/SpaceTrack
                                                |
                                           globe_3d
                                                |
                                       SGP4 propagator -> CZML -> CesiumJS
```

The only explicit cross-module data flow is `cosmic_queries -> discovery_engine` via the batch POI endpoint. All other interactions go through shared services.

---

## Key Design Decisions

1. **Stateless tier enforcement**: JWT decoded at middleware layer (no DB hit); Redis quota check via atomic Lua script
2. **Formula system**: 26 seed formulas with 4-level resolution (user override -> DB -> seed -> default), sandboxed `asteval` evaluation with 2s timeout, inf/NaN guard, exponent cap 1000
3. **Stale cache fallback**: Redis cache uses 2x physical TTL; stale data served on external API failures
4. **SGP4 in thread executor**: CPU-bound orbit propagation offloaded from event loop
5. **GDPR lifecycle**: soft-delete with 48h grace period, daily scheduled purge, full data export across all modules
6. **No email enumeration**: registration always returns 201 (SEC-3 pattern)
7. **Zero TS suppression policy**: frontend CI fails on any `@ts-expect-error` in production code
8. **Main-guard workflow**: GitHub issue auto-creation on CI failure (branch protection substitute for GitHub Free)
9. **Module service layering**: domain modules follow a consistent 3-4 file split -- pure calculation/evaluation (leaf), I/O/data access, orchestration service, thin router
10. **TLE checksum validation**: SpaceTrack objects with invalid TLE checksums or non-positive NORAD IDs are rejected at parse time
11. **Trusted proxy validation**: X-Forwarded-For only trusted when peer IP matches `trusted_proxies` CIDRs
12. **PDF export lazy loading**: `@react-pdf/renderer` and `html2canvas` dynamically imported at click time to avoid bundle impact
