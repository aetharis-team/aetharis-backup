# Aetharis Codebase Map

> Generated 2026-03-21 by Mercator AI. 512 source files across backend, frontend, scripts, and CI.

## Project Overview

**Aetharis** is a modular space operations platform for orbital analysis, anomaly detection, launch risk assessment, and 3D satellite visualization. Stack: FastAPI (Python 3.12) + React/TypeScript + PostgreSQL + Redis.

```
aetharis/
  backend/           Python backend (FastAPI + SQLAlchemy async + Alembic)
    api/v1/          Cross-cutting REST endpoints (auth, admin, formulas, status, debug)
    core/            Framework layer (config, DB, auth, middleware, module system)
    modules/         4 domain modules (cosmic_queries, discovery_engine, launch_risk, globe_3d)
    shared/          Shared services (data sources, catalogs, formulas, LLM, orbital, cache)
    migrations/      Alembic migrations (000-012)
    tests/           pytest + Factory Boy, mirrors source structure (1708 tests)
  frontend/          React 19 + TypeScript + Vite + Tailwind v4
    src/core/        Auth, layout, admin, settings, i18n, legal
    src/modules/     5 module UIs (4 domain + formulas admin)
    src/features/    Cross-cutting features (formulas)
    src/shared/      Design system components, hooks, types, utils
    src/store/       Zustand stores (auth, modules)
    src/api/         API client, generated types, type bridge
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
| cosmic_queries | FREE | 0.8.0 | Astronomical catalog queries, crossmatch, anomaly detection, SED |
| discovery_engine | FREE | 0.9.0 | Automated POI discovery via configurable rules |
| launch_risk | PREMIUM | 0.10.0 | 5-factor launch risk assessment with SGP4 propagation |
| globe_3d | PREMIUM | 0.11.0 | 3D satellite visualization (CesiumJS + CZML), ground tracks |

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
  11. Satellite cache warmup (best-effort, SpaceTrack comprehensive + Celestrak per-category)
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
| `exceptions.py` | Domain exceptions + global handlers | `AetharisError`, `NotFoundError`, `ConflictError`, `install_exception_handlers` |
| `correlation.py` | ContextVar for request correlation IDs | `correlation_id_var`, `CorrelationIdFilter` |
| `health.py` | DB/Redis health probes | `HealthService` |
| `logging_config.py` | JSON (prod) / pretty (dev) logging | `setup_logging`, `JSONFormatter` |
| `cookies.py` | httpOnly refresh token cookie mgmt | `set_refresh_cookie`, `clear_refresh_cookie` |
| `gdpr_service.py` | GDPR export, soft-delete, purge | `GDPRService` |
| `pipeline_models.py` | Pipeline audit trail ORM | `PipelineRun`, `PipelineStatus` |
| `quotas.py` | Static tier quotas + path resolution | `TIER_QUOTAS`, `get_quota`, `resolve_module_from_path` |
| `scheduler.py` | APScheduler jobs (satellites, VizieR, GDPR purge) | `PipelineScheduler` |
| `usage.py` | Atomic Redis quota tracking (Lua script) | `UsageTracker` |

### Config: SpaceTrack Settings

`config.py` includes `spacetrack_user`, `spacetrack_password`, `spacetrack_base_url`, and computed `is_spacetrack_configured`. These unlock SpaceTrack integration across the platform.

### Scheduler Jobs

| Job | Interval | Source |
|-----|----------|--------|
| `refresh_satellites` | `satellite_refresh_interval_hours` (default 6h) | SpaceTrack comprehensive + Celestrak per-category |
| `refresh_vizier` | `vizier_refresh_interval_hours` (default 168h/7d) | All 9 CATALOGS |
| `purge_deleted_users` | 24h | Users past 48h grace period (auto GDPR compliance) |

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
| GET | `/admin/health/sources` | External data source health (Celestrak, SpaceTrack, VizieR) |
| GET/POST | `/admin/cache/*` | Cache stats, invalidation (sources: celestrak, spacetrack, vizier) |
| GET | `/admin/gdpr/pending-deletions` | List users with pending GDPR deletion |
| POST | `/admin/gdpr/purge/{user_id}` | Force-purge a user immediately |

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

Queries professional astronomical catalogs (Gaia, 2MASS, SDSS, AllWISE, PanSTARRS, GALEX, APASS, Hipparcos) via VizieR. Crossmatch across catalogs, statistical anomaly detection, LLM-powered interpretation, SED computation.

**Models**: `QueryHistory`, `SavedQuery` (tables `cq_*`)

**Key endpoints**: `GET /query/{catalog}`, `GET /crossmatch`, `POST /anomalies`, `POST /anomalies/interpret`, `POST /query/interpret` (NL->ADQL via LLM), `POST /sed` (Spectral Energy Distribution)

**SED endpoint**: stateless compute -- converts magnitude inputs to flux (Jy) using zero-point table covering 18 photometric bands (Gaia G/BP/RP, 2MASS JHK, SDSS ugriz, WISE W1-W4, GALEX FUV/NUV, APASS B/V, Hipparcos Vmag). Optional `teff` parameter adds scaled Planck blackbody curve.

**Services**: `CatalogService` (VizieR queries, crossmatch, history cap with archival), `compute_sed()` (stateless)

**Shared deps**: VizierSource, AnomalyService, FormulaProvider, LLMClient, RedisCache

### discovery_engine

Automated astronomical object discovery. Scans sky regions, runs anomaly detection, evaluates configurable rules, persists Points of Interest (POIs). External catalog matching (SIMBAD, VSX).

**Models**: `DiscoveryRule`, `POI`, `ExternalPOI`, `POIExternalMatch` (tables `de_*`)

**Key endpoints**: `POST /scan` (full pipeline: Gaia query -> anomalies -> rules -> persist), `GET /pois`, `GET /pois/{id}`, `POST /pois/batch` (up to 100, cross-module from cosmic_queries), `DELETE /pois/{id}`, `POST /pois/{id}/interpret`

**Architecture** (6-file split):

| File | Role | Key Exports |
|------|------|-------------|
| `service.py` | Orchestration (scan pipeline, batch create, interpret) | `DiscoveryService` |
| `poi_service.py` | POI + ExternalPOI CRUD, batch create, match linking, stats | `POIService` |
| `rule_repository.py` | Rule CRUD (SQLAlchemy) | `RuleRepository` |
| `rule_crud_service.py` | Business logic for rule mutations (ownership, preset auth) | `RuleCRUDService` |
| `rules_service.py` | In-memory rule management, scoring, 6 preset rules | `RulesService`, `compute_poi_score` |
| `rule_types.py` | Shared dataclasses (breaks import cycle) | `DiscoveryRule`, `RuleCondition`, `POIResult` |
| `rule_evaluator.py` | Stateless condition evaluation engine | `RuleEvaluator` |
| `matcher_integration.py` | External catalog matching (SIMBAD, VSX) | `DiscoveryMatcher` |

**Dependency flow**:
```
router -> RuleCRUDService (rule mutations), RuleRepository (rules CRUD),
          POIService (POI read/create/delete),
          DiscoveryService (scan, batch, interpret)
            -> POIService + RuleRepository + RulesService(RuleEvaluator)
            -> AnomalyService + FormulaProvider + VizierSource + LLMClient
```

**6 preset rules**: `preset_wd` (white dwarfs), `preset_red` (red giants), `preset_phot` (photometric outliers), `preset_miss` (missing data), `preset_hpm` (high proper motion), `preset_color` (color outliers)

### launch_risk

5-factor risk assessment for satellite launches. Fetches live orbital data (Celestrak + SpaceTrack), SGP4 propagation, collision probability, optimal launch windows.

**Models**: `RiskAssessment` (table `lr_*`)

**Key endpoints**: `POST /assess` (full 5-factor analysis, supports `source` param), `GET /sites` (10 sites), `GET /orbits` (6 regimes), `GET /tle/{category}`, `GET /tle/categories`, `GET /spacetrack/status`, `GET /spacetrack/objects`, `GET /orbital-data`, `GET /data-sources/status`, `GET /assessments` (paginated history), `GET /assessments/{id}` (detail), `DELETE /assessments/{id}`

**5 risk factors**: debris_density (25pts), collision_probability (30pts, NASA CARA log-scale), conjunction_events (20pts), orbital_congestion (15pts), temporal (10pts)

**Architecture** (4-file split):

| File | Role | Key Exports |
|------|------|-------------|
| `service.py` | Thin facade, CRUD, normalization of legacy data | `RiskService` |
| `risk_calculator.py` | Pure stateless math (no I/O, no DB), returns typed Pydantic schemas | `RiskFactors`, `assess_launch_risk`, `calculate_risk_factors`, `generate_optimal_windows` |
| `orbital_data.py` | I/O layer: satellite fetch via unified fetcher, SpaceTrack, SGP4 | `OrbitalDataService` |
| `config.py` | Static data: 10 launch sites, 6 orbit regimes | `LAUNCH_SITES`, `TARGET_ORBITS`, `get_site_details`, `get_orbit_details` |

**Typed schemas** (replaced dict[str, Any]): `DensityAnalysisSchema`, `OptimalWindowSchema`, `CelestrakStatusSchema`, `SpaceTrackStatusSchema`, `RecommendationSchema` (with i18n `key` + `urgency` + `type`), `HighRiskObjectSchema`, `AssessmentHistoryItem`, `AssessmentDetailResponse`

**Dependency flow**:
```
router -> config (sites/orbits), RiskService (facade)
            -> risk_calculator (pure math, leaf node)
            -> OrbitalDataService -> fetch_satellites() (unified fetcher)
            -> FormulaProvider, RedisCache
```

### globe_3d

3D satellite visualization for CesiumJS. CZML generation, ground tracks, visibility checks, orbital element reporting.

**Models**: `SavedView`, `TrackedObject` (tables `g3d_*`)

**Key endpoints**: `POST /czml` (CZML packets by NORAD IDs or category), `GET /ground-track/{norad_id}` (lat/lon/alt/time points), `POST /visibility`, `GET /orbital-info/{norad_id}`. All endpoints accept `source` parameter (`celestrak`, `spacetrack`, `combined`).

**Services**: `Globe3DService` (CZML generation, SGP4 propagation, Lagrange interpolation, ground track computation)

**Shared deps**: fetch_satellites (unified fetcher), SpaceTrackClient (direct for NORAD lookups), orbital propagator/calculations/CZML, RedisCache

---

## Backend: Shared Services (`backend/shared/`)

### Data Sources

| File | External API | Purpose |
|------|-------------|---------|
| `data_sources/celestrak.py` | CelesTrak GP API | OMM-based satellite fetch, per-category locking, 6h cache, stale fallback, validates `_OMM_REQUIRED_FIELDS` (16 fields) |
| `data_sources/spacetrack.py` | Space-Track.org | Async OMM client, circuit breaker (3 failures, 60s cooldown), 2-retry with backoff, batch NORAD lookups (200/batch), comprehensive catalog (6h Redis cache) |
| `data_sources/satellite_fetcher.py` | -- | Unified entry point: `fetch_satellites(cache, category, source)` with Celestrak-first/SpaceTrack-fallback, deduplication by NORAD ID |
| `data_sources/vizier.py` | VizieR TAP + SIMBAD | Query engine with Redis caching, stale fallback, mock data mode |
| `data_sources/vizier_catalogs.py` | -- | Declarative catalog configs: 9 catalogs (`CATALOGS`, `CATALOG_CONFIGS`, `CATALOG_INFO` as typed `CatalogInfoSchema`) |
| `data_sources/health.py` | all three | Reachability probes (Celestrak, SpaceTrack, VizieR), 5min cache |

### Satellite Data Model (OMM)

All satellite data uses OMM (Orbital Mean Elements Message) format instead of legacy TLE 2-line strings. The `Satellite` dataclass stores an `omm` dict with 16+ fields (`MEAN_MOTION`, `ECCENTRICITY`, `INCLINATION`, `RA_OF_ASC_NODE`, `ARG_OF_PERICENTER`, `MEAN_ANOMALY`, `BSTAR`, `EPOCH`, etc.). `SpaceObject` extends this with `object_type`, `country`, `launch_date`, `rcs_size`.

`satellite_fetcher.fetch_satellites()` is the single abstraction point. Source routing:
- `"celestrak"` (default): Celestrak first, SpaceTrack per-category fallback if Celestrak returns 0 or errors
- `"spacetrack"`: SpaceTrack comprehensive catalog only
- `"combined"`: both sources merged, deduplicated by NORAD ID (Celestrak priority)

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
| `formula_seed.py` | 27 canonical formulas (5 cosmic_queries + 15 launch_risk + 7 discovery_engine) |

### LLM Integration

| File | Purpose |
|------|---------|
| `llm/client.py` | LM Studio async client, 3-retry, chain-of-thought stripping, async `get_status()` with real health probe |
| `llm/agents.py` | 4 agents: NL->ADQL, result synthesis, anomaly interpretation, intent parsing |
| `llm/prompts.py` | System prompts (Gaia DR3 schema, French output, strict formats) |

### Orbital Mechanics

| File | Purpose |
|------|---------|
| `orbital/calculations.py` | OMM parameter extraction (altitude, period, orbit classification) |
| `orbital/propagator.py` | SGP4 propagation (thread executor), TEME->geodetic, visibility check, ground track (`get_ground_track`) |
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
| fetch_satellites (unified) | | | x | x |
| SpaceTrackClient (direct) | | | x | x |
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

React 19, TypeScript (strict), Vite, Tailwind v4, Zustand, TanStack Query v5, i18next, Motion, Zod, Axios, Lucide icons, CesiumJS (Resium), Aladin Lite v3, KaTeX, @visx, @react-pdf/renderer, html2canvas, sonner, openapi-typescript.

### Type System: OpenAPI-Generated Types

Frontend types are generated from the backend OpenAPI schema:

1. `npm run openapi:export` -- fetches `/openapi.json` from the backend into `frontend/openapi.json`
2. `npm run generate:types` -- runs `openapi-typescript` to produce `src/api/types.generated.ts` (~6600 lines, 102 schemas, 78 paths)
3. `src/api/types.ts` -- stable bridge layer re-exporting human-friendly aliases from `components["schemas"][...]`

All frontend modules import from `@/api/types` (the bridge), never from `types.generated` directly. Module-level `types.ts` files contain only UI-local types (e.g., `TabId`). `@/shared/types/api.ts` is a deprecated empty shim.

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
  /modules/formulas                       AdminRoute > FormulasPage
  /settings                               SettingsPage
  /settings/overrides                     OverridesPage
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

Button (4 variants), Card (hoverable, spectralColor), Modal (focus trap, scroll lock), Tabs (ARIA, keyboard nav), Table (generic Column<T>[]), Badge, Select, Pagination, FormulaDisplay (KaTeX, via @/features/formulas), FormulaParameterPanel (per-user overrides, via @/features/formulas), ParameterSlider (via @/features/formulas), TierBadge, LanguageSelector, CookieBanner, ErrorBoundary, LoadingSpinner.

### Cross-Cutting Features

#### Formulas (`src/features/formulas/`)

First cross-cutting feature folder, shared between modules, admin, and settings.

| File | Purpose |
|------|---------|
| `types.ts` | Formula type definitions (manual, not generated) |
| `api.ts` | API functions: `fetchModuleFormulas`, `fetchAllFormulas`, `fetchFormula`, overrides CRUD, versions, preview |
| `hooks.ts` | TanStack Query hooks: `formulaKeys`, `useModuleFormulas`, `useUserOverrides`, `useUpdateOverride`, `useDeleteOverride`, `useFormula`, `useAllFormulas`, `useFormulaVersions`, `useUpdateFormula`, `useRevertFormula`, `usePreviewFormula` |
| `components/FormulaDisplay.tsx` | KaTeX LaTeX renderer (inline/block) |
| `components/FormulaParameterPanel.tsx` | Per-module parameter slider UI with save/reset |
| `components/ParameterSlider.tsx` | Single slider row with label, range, value, unit, reset |

### Module Pages

All follow the same pattern: title + Tabs + conditional tab panels. Each has co-located `api.ts` with TanStack Query hooks, `types.ts` (UI-only types), and optional `keys.ts` (query key factory).

| Module | Tabs | Key Components |
|--------|------|----------------|
| cosmic-queries | search, results, anomalies, history, diagram, options | AladinViewer, HRDiagram (@visx), SEDChart (@visx, log-log), SkyViewPanel (resizable, lazy Aladin), NLQueryInput, CoordinateInput, PDFExportButton |
| discovery-engine | scan, pois, rules, stats, options | ScanForm, RuleForm, POICard, POIDetailModal (with delete), StatusBadge |
| globe-3d | globe, tracked, views | CesiumGlobe (Resium, WebGL hardened, ground track overlay), CategorySelector, OrbitalInfoPanel (with ground track controls), TrackedObjectForm |
| launch-risk | config, results, windows, history, options | SiteSelector, OrbitSelector, RiskScoreDisplay, RiskFactorsCard, RecommendationCard, HighRiskObjectsTable, DensityAnalysisCard, data source status |
| formulas (admin) | manage, preview, versions | ManageTab (CRUD + version history + revert), PreviewTab (interactive evaluator), VersionsTab (timeline) |

### Module API Hooks

| Module | Hook | Endpoint | Purpose |
|--------|------|----------|---------|
| cosmic-queries | `useSED()` | POST `/cosmic-queries/sed` | Compute SED with optional blackbody |
| cosmic-queries | `useDeleteSavedQuery()` | DELETE `/cosmic-queries/saved-queries/{id}` | Delete a saved query |
| discovery-engine | `usePOI(id)` | GET `/discovery-engine/pois/{id}` | Fetch single POI |
| discovery-engine | `useDeletePOI()` | DELETE `/discovery-engine/pois/{id}` | Delete a POI |
| discovery-engine | `useBatchCreatePOIs()` | POST `/discovery-engine/pois/batch` | Batch import POIs |
| globe-3d | `useGroundTrack(noradId, ...)` | GET `/globe-3d/ground-track/{noradId}` | Predicted ground track points |
| launch-risk | `useAssessmentHistory()` | GET `/launch-risk/assessments` | Past assessment list |
| launch-risk | `useAssessmentDetail(id)` | GET `/launch-risk/assessments/{id}` | Full assessment detail |
| launch-risk | `useDeleteAssessment()` | DELETE `/launch-risk/assessments/{id}` | Delete from history |
| launch-risk | `useDataSources()` | GET `/launch-risk/data-sources/status` | Celestrak/SpaceTrack status |
| admin | `useGdprPendingDeletions()` | GET `/admin/gdpr/pending-deletions` | Pending GDPR deletions |
| admin | `usePurgeUser()` | POST `/admin/gdpr/purge/{userId}` | Hard-delete user |

### Astronomy Utilities (`cosmic-queries`)

| File | Purpose |
|------|---------|
| `utils/astronomyUtils.ts` | `computeAbsoluteMag`, `colourIndex`, `magToFlux` (17 bands, Jansky conversion), `ZERO_POINTS` table |
| `components/SEDChart.tsx` | Log-log SED visualization with @visx, band-colored points, error bars, optional blackbody overlay |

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

### CesiumGlobe (globe-3d)

5 stability features applied to CesiumGlobe:
1. **visibilitychange listener**: pauses clock when tab hidden, resumes + requestRender on restore
2. **WebGL context release**: manually calls `WEBGL_lose_context.loseContext()` on unmount
3. **`full={false}`**: prevents Resium fullscreen layout takeover
4. **`requestRenderMode`**: renders on demand only (`maximumRenderTimeChange=Infinity`)
5. **Ground track overlay**: surface track (CYAN, clamped) and 3D altitude track (YELLOW), driven by `GroundTrackSettings` props

Falls back to OSM tiles when no Cesium Ion token is configured.

### Settings Page

Four sections: Profile (newsletter opt-in), Formula Overrides (/settings/overrides -- per-user parameter customization), Data Export (JSON download), Account Deletion (requires typing "DELETE" to confirm, 48h grace period with cancel option).

### Admin Page

Tabs: Users (with GDPR pending-deletions table and purge action), Formulas (summary list with link to full editor), Pipeline, Cache, Health.

---

## Infrastructure

### Database

PostgreSQL 16. 13 Alembic migrations (000-012):
- 000: Core tables (users, api_keys, user_settings)
- 001-004: Per-module tables (cq_, de_, lr_, g3d_)
- 005: Formula tables (shared_formulas, shared_formula_versions)
- 006: pipeline_run
- 007: GDPR fields
- 008: Query history archival
- 009: User formula overrides
- 010: POI rule FK cascade + preset partial unique index (`uq_de_rule_preset_name WHERE user_id IS NULL`)
- 011: External POIs RA/Dec index
- 012: Risk assessments user+created_at index

### Docker

- Dev: postgres + redis only (app runs locally)
- Prod: postgres + redis + backend (gunicorn 4 workers) + frontend (nginx)

### CI/CD

| Workflow | Trigger | Gates |
|----------|---------|-------|
| backend-ci | push/PR to main (backend/**) | ruff lint+format, mypy strict, type-ignore baseline <=40, noqa+pragma baseline <=32, phantom tests <=3, pytest (no coverage gate), 15min timeout |
| frontend-ci | push/PR to main (frontend/**) | vitest + coverage, tsc build, ts-expect-error baseline = 0, Node 24 |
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
| `scripts/generate-hr-reference.py` | Generate HR diagram background data from Hipparcos (outputs to `frontend/src/modules/cosmic-queries/data/`) |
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
LLMClient <----interpretation--------+     fetch_satellites()
                                           (unified fetcher)
                                         /        \
                                  Celestrak    SpaceTrack
                                         \        /
                                           globe_3d
                                                |
                                       SGP4 propagator -> CZML -> CesiumJS
                                                |
                                       get_ground_track -> surface/3D track overlay
```

The only explicit cross-module data flow is `cosmic_queries -> discovery_engine` via the batch POI endpoint. All other interactions go through shared services. All satellite consumers route through `fetch_satellites()` which handles source selection and fallback.

---

## Key Design Decisions

1. **Stateless tier enforcement**: JWT decoded at middleware layer (no DB hit); Redis quota check via atomic Lua script
2. **Formula system**: 27 seed formulas with 4-level resolution (user override -> DB -> seed -> default), sandboxed `asteval` evaluation with 2s timeout, inf/NaN guard, exponent cap 1000
3. **Stale cache fallback**: Redis cache uses 2x physical TTL; stale data served on external API failures
4. **SGP4 in thread executor**: CPU-bound orbit propagation offloaded from event loop
5. **GDPR lifecycle**: soft-delete with 48h grace period, automated daily scheduled purge + admin force-purge, full data export across all modules
6. **No email enumeration**: registration always returns 201 (SEC-3 pattern)
7. **Zero TS suppression policy**: frontend CI fails on any `@ts-expect-error` in production code
8. **Main-guard workflow**: GitHub issue auto-creation on CI failure (branch protection substitute for GitHub Free)
9. **Module service layering**: domain modules follow a consistent 3-4 file split -- pure calculation/evaluation (leaf), I/O/data access, orchestration service, thin router. Authorization logic extracted into dedicated service classes (e.g., `RuleCRUDService`).
10. **OMM data model**: all satellite data uses OMM (Orbital Mean Elements Message) format, not legacy TLE 2-line strings. 16 required fields validated at parse time. SpaceTrack objects with invalid checksums or non-positive NORAD IDs rejected.
11. **Unified satellite fetcher**: `fetch_satellites()` abstracts Celestrak and SpaceTrack behind a single interface with `source` parameter (`celestrak`, `spacetrack`, `combined`) and automatic fallback
12. **Trusted proxy validation**: X-Forwarded-For only trusted when peer IP matches `trusted_proxies` CIDRs
13. **PDF export lazy loading**: `@react-pdf/renderer` and `html2canvas` dynamically imported at click time to avoid bundle impact
14. **OpenAPI-generated types**: single source of truth for frontend API types, generated from backend schema via `openapi-typescript`. Stable bridge layer (`api/types.ts`) insulates consumers from generated file changes.
15. **Typed Pydantic schemas**: API contract uses Pydantic models (not `dict[str, Any]`) for density analysis, optimal windows, recommendations, high-risk objects. Enables correct OpenAPI spec generation and contract stability.
16. **Feature folder pattern**: cross-cutting features (formulas) live in `src/features/` with re-export shims in `src/shared/components/` for backward compatibility
17. **SpaceTrack circuit breaker**: opens after 3 consecutive failures, 60s cooldown, auto-recovery on success. Prevents cascade failures when Space-Track.org is down.
