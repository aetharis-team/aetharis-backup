# Bug Hunting Audit Summary v1

> Consolidated from 10 audit reports (2026-02-15 to 2026-02-18, pipelines 1-8)
> Generated: 2026-02-23

## Overview

- Total unique findings: 50 (from F-001 to F-100, excluding INFO-only entries)
- By severity: 1 critical, 13 high, 18 medium, 18 low
- Source files consolidated:
  1. `bug-hunting-2026-02-15.md` (initial manual audit, pre-pipeline)
  2. `bug-hunting-2026-02-15-pipeline.md` (pipeline 1, first automated scan)
  3. `bug-hunting-2026-02-15-deep.md` (pipeline 2, deep security scan)
  4. `bug-hunting-2026-02-15-sequential-layers.md` (sequential layers approach, 6 couches)
  5. `bug-hunting-2026-02-16.md` (pipeline 3, browser audit)
  6. `bug-hunting-2026-02-16-pipeline-4.md` (pipeline 4, authenticated browser audit)
  7. `bug-hunting-2026-02-16-pipeline-5.md` (pipeline 5, static scan only)
  8. `bug-hunting-2026-02-16-pipeline-6.md` (pipeline 6, full pipeline + browser)
  9. `bug-hunting-2026-02-16-pipeline-7.md` (pipeline 7, regression verification)
  10. `bug-hunting-2026-02-18-pipeline-8.md` (pipeline 8, batch bugfix branch)

Resolution status sourced from `docs/findings-backlog.md` (last updated 2026-02-19).

---

## Findings by Severity

### Critical

| ID | Summary | Source File | File(s) Affected | Status |
|----|---------|-------------|-----------------|--------|
| F-086 | `scan_region` treats DataFrame as dict (`.get()` instead of `.to_dict()`) | pipeline-8 | `discovery_engine/router.py` | RESOLVED (2026-02-18) |

### High

| ID | Summary | Source File | File(s) Affected | Status |
|----|---------|-------------|-----------------|--------|
| SEC-1 / (pre-F) | JWT tokens stored in localStorage (XSS risk) | 2026-02-15.md | `frontend/src/store/auth.ts:120-124` | RESOLVED -- see note [1] |
| SEC-2 / (pre-F) | Rate limiting in-memory (no Redis, resets on restart, no auth-specific limit) | 2026-02-15.md | `backend/core/middleware.py:167-185` | RESOLVED -- pipeline-5 confirms rate limit 5/min on login/register |
| WARN-4.1 / (pre-F) | PATCH missing from CORS `allow_methods` (blocks `/auth/profile` + `/admin/users/{id}/role`) | sequential-layers.md | `backend/core/middleware.py:201` | RESOLVED -- pipeline-6/7 show PATCH present |
| F-009 | API key `expires_at` never checked at auth | 2026-02-15-deep.md | `backend/core/deps.py:96-107` | RESOLVED (2026-02-15) |
| F-010 | Admin audit logging absent (role change, cache clear, GDPR purge) | 2026-02-15-deep.md | `backend/api/v1/admin.py` | RESOLVED (2026-02-15) |
| F-024 | Regression: `test_empty_objects` returns "low" instead of "unknown" | 2026-02-16.md | `backend/modules/launch_risk/service.py:115` | RESOLVED (2026-02-16) |
| F-025 | `aladin-lite` missing from `package.json`, 6 frontend tests failing | 2026-02-16.md | `frontend/package.json` | RESOLVED (2026-02-16) |
| F-026 | Globe 3D crash: resium Viewer `recentlyCreatedOwnerStacks` TypeError | 2026-02-16.md | `frontend/src/modules/globe-3d/` | RESOLVED (2026-02-16) -- downgrade resium 1.18.3 |
| F-087 | Secret key has no `min_length` validator in production | pipeline-8 | `backend/core/config.py` | RESOLVED (2026-02-18) |
| F-088 | `cookie_secure=False` not blocked in production | pipeline-8 | `backend/core/config.py` | RESOLVED (2026-02-18) |
| F-089 | Usage counter daily INCR leaks on monthly INCR failure (no rollback) | pipeline-8 | `backend/core/usage.py` | RESOLVED (2026-02-18) -- fixes GitHub #61 |
| F-117 | ESLint 9.39.2 CVE chain (minimatch + ajv ReDoS) | findings-backlog (pipeline-9) | `frontend/package.json` | OPEN |
| F-118 | jsdom 25 -> 28 (3 major versions behind) | findings-backlog (pipeline-9) | `frontend/package.json` | OPEN |

### Medium

| ID | Summary | Source File | File(s) Affected | Status |
|----|---------|-------------|-----------------|--------|
| SEC-3 / (pre-F) | Email enumeration via 409 on `/auth/register` | 2026-02-15.md | `backend/api/v1/auth.py` | RESOLVED -- pipeline-7 confirms generic message |
| SEC-4 / (pre-F) | CSP uses `unsafe-inline` for `script-src` | 2026-02-15.md | `backend/core/middleware.py:78-85` | OPEN (no dedicated F-ID assigned in backlog) |
| F-011 | No request body size limit (DoS vector) | 2026-02-15-deep.md | `backend/core/middleware.py`, `backend/gunicorn.conf.py` | RESOLVED (2026-02-15) |
| F-012 | JWT access token TTL 30 min, no revocation/blacklist after logout | 2026-02-15-deep.md | `backend/core/security.py`, `backend/core/deps.py` | RESOLVED (2026-02-15) -- TTL reduced to 15min |
| F-013 | LLM prompt input accepts free `dict[str, Any]` without validation/escaping | 2026-02-15-deep.md | `backend/shared/llm/agents.py:135`, `cosmic_queries/schemas.py:55` | RESOLVED (2026-02-15) |
| BUG-1 / (pre-F) | Auth error state persists when navigating login -> register | 2026-02-15.md | `frontend/src/store/auth.ts` | RESOLVED -- confirmed clean in pipeline-3/4 |
| BUG-2 / (pre-F) | Negative NORAD ID accepted (missing `ge=1` Pydantic validator) | 2026-02-15.md | Globe 3D TrackedObjectForm / Pydantic schema | RESOLVED -- pipeline-7 regression check passed |
| F-090 | `/debug/client-errors` endpoint has no authentication | pipeline-8 | `backend/api/v1/debug.py` | RESOLVED (2026-02-18) |
| F-091 | Formula preview exposes internal exception details in error message | pipeline-8 | `backend/api/v1/formulas.py` | RESOLVED (2026-02-18) |
| F-092 | TLE/SpaceTrack endpoints expose internal exceptions in `detail` | pipeline-8 | `backend/modules/launch_risk/router.py` | RESOLVED (2026-02-18) |
| F-093 | Gaia query exposes internal exceptions in `detail` | pipeline-8 | `backend/modules/discovery_engine/router.py` | RESOLVED (2026-02-18) |
| F-094 | `log_level` defaults to DEBUG in production | pipeline-8 | `backend/core/config.py` | RESOLVED (2026-02-18) |
| F-095 | Middleware uses bare `except Exception` (fail-open on JWT) | pipeline-8 | `backend/core/middleware.py` | RESOLVED (2026-02-18) -- changed to `except PyJWTError` |
| F-096 | Admin endpoints return `str(exc)` exposing internal details | pipeline-8 | `backend/api/v1/admin.py` | RESOLVED (2026-02-18) |
| F-097 | CORS defaults include `localhost:3000` (residual) | pipeline-8 | `backend/core/config.py` | RESOLVED (2026-02-18) |
| F-098 | RA wrap-around missing in `find_nearby_external` (RA < 0 or RA > 360) | pipeline-8 | `backend/modules/discovery_engine/poi_service.py` | RESOLVED (2026-02-18) |
| F-099 | Midnight wrap missing in temporal factor calculation | pipeline-8 | `backend/modules/launch_risk/service.py` | RESOLVED (2026-02-18) |
| F-100 | Collision probability default 0.001 exceeds NASA threshold | pipeline-8 | `backend/modules/launch_risk/service.py` | RESOLVED (2026-02-18) -- changed to 1e-8 |
| F-110 | Uncommitted local modifications to `docker-compose.yml` + `vite.config.ts` | findings-backlog (pipeline-9) | `docker-compose.yml`, `frontend/vite.config.ts` | OPEN |
| F-112 | Tests use SQLite instead of PostgreSQL | findings-backlog (pipeline-9) | `backend/tests/conftest.py`, `pyproject.toml` | OPEN |
| F-027 | 6 sidebar navigation buttons missing `aria-label` (WCAG) | 2026-02-16.md | `frontend/src/core/layout/Sidebar.tsx` | RESOLVED (2026-02-16) |
| F-028 | Password toggle button missing `aria-label` on Login + Register | 2026-02-16.md | `frontend/src/core/auth/Login.tsx`, `Register.tsx` | RESOLVED (2026-02-16) |
| F-029 | Empty label for AD field in Discovery Engine | 2026-02-16.md | `frontend/src/modules/discovery-engine/` | RESOLVED (2026-02-16) |
| F-034 | Zod/react-hook-form validation messages in English on French UI | pipeline-6 | `frontend/src` (Login, Register) | RESOLVED (2026-02-16) |
| F-035 | `GET /formulas/my-overrides` returns 500 (missing Alembic migration 009) | pipeline-6 | `backend/` | RESOLVED (2026-02-16) |

### Low

| ID | Summary | Source File | File(s) Affected | Status |
|----|---------|-------------|-----------------|--------|
| SEC-5 / (pre-F) | CORS `cors_origins` has no validation rejecting `*` in production | 2026-02-15.md | `backend/core/config.py` | RESOLVED -- pipeline-3/5 confirm wildcard rejected in prod |
| BUG-3 / (pre-F) | ESLint v9 installed with legacy `.eslintrc.cjs` config format (lint non-functional) | 2026-02-15.md | `frontend/.eslintrc.cjs` | RESOLVED -- pipeline-5/7 show eslint operational |
| CVE-2024-23342 | ecdsa timing side-channel via `python-jose` (no upstream fix) | 2026-02-15.md / sequential-layers.md | `requirements.txt` (transitive: python-jose -> ecdsa) | RESOLVED -- python-jose replaced by PyJWT (F-022) |
| GHSA-67mh-4wv8-2f99 | esbuild dev server CVE (vitest -> vite -> esbuild chain, dev-only) | sequential-layers.md | `frontend/package.json` | RESOLVED (2026-02-16) -- vitest 4 + vite 7 upgrade (F-022) |
| CVE-2025-8869 | pip path traversal via tar/symlink (pip < 25.3) | sequential-layers.md | `pip` | RESOLVED -- pip upgraded |
| CVE-2026-1703 | pip wheel installation path traversal (pip < 26.0) | sequential-layers.md | `pip` | RESOLVED -- pip upgraded |
| WARN-4.2 / (pre-F) | Debug router always mounted in production (endpoint returns 404 but path is detectable) | sequential-layers.md | `backend/main.py:83` | RESOLVED -- pipeline-3 confirms debug disabled in prod |
| F-001 | Blind `Exception` assertion in `test_config.py` (should be `ValueError`) | pipeline-1 | `backend/tests/unit/core/test_config.py:157` | RESOLVED (2026-02-15) |
| F-014 | `console.warn` in `apiInterceptor.ts` without DEV guard | 2026-02-15-deep.md | `frontend/src/shared/utils/apiInterceptor.ts:35` | RESOLVED (2026-02-15) |
| F-016 | `POST /debug/client-errors` returned 503 under rate limiting | findings-backlog | `backend/api/v1/debug.py` | RESOLVED (2026-02-16) -- GitHub #22 CLOSED |
| F-030 | 4 formula override endpoints missing from `coverage-matrix.md` | 2026-02-16.md | `docs/coverage-matrix.md` | RESOLVED (2026-02-16) |
| F-031 | GDPR legal pages have unfilled placeholders (sub-processors, DPO) | 2026-02-16.md | `frontend/src/core/legal/` | RESOLVED (2026-02-16) |
| F-032 | "Invalid credentials" message displayed in English on French UI | pipeline-4 | `backend/api/v1/auth.py`, `frontend/src/core/auth/Login.tsx` | RESOLVED (2026-02-16) |
| F-033 | Dead config field `access_token_expire_minutes` (never read, actual TTL defined elsewhere) | pipeline-4 | `backend/core/config.py:25` | RESOLVED (2026-02-16) |
| F-036 | `/privacy` and `/terms` pages have no back link to `/login` | pipeline-6 | `frontend/src/core/legal/` | RESOLVED (2026-02-16) |
| F-023 | React 19 migration blocked by resium incompatibility | pipeline-3/4/5 | `frontend/package.json` | OPEN -- GitHub #9 |
| F-130 | 5 POST routes missing `response_model` | findings-backlog (pipeline-9) | `backend/api/`, `backend/modules/` | OPEN |
| F-131 | 5 `.map()` calls using array index as React `key` | findings-backlog (pipeline-9) | `frontend/src/modules/` | OPEN |

---

## Notes

[1] SEC-1 (localStorage tokens): The initial audit flagged this as HIGH. Subsequent pipeline scans (pipeline-7 REACT-005 check: "0") confirm that by pipeline 7, localStorage token storage was no longer detected. The initial report also noted the documentation referenced httpOnly cookies while the implementation used localStorage. This was resolved as part of the auth refactor work but does not have a dedicated F-ID in the backlog.

---

## Open Findings Summary (as of 2026-02-23)

Findings still open, sourced from `docs/findings-backlog.md`:

| ID | Severity | Summary | GitHub Issue |
|----|----------|---------|-------------|
| F-023 | LOW | React 19 migration blocked by resium | #9 |
| F-110 | MEDIUM | Uncommitted local modifications (docker-compose + vite.config) | #93 |
| F-112 | MEDIUM | Tests use SQLite instead of PostgreSQL | #95 |
| F-117 | HIGH | ESLint 9.39.2 CVE chain (minimatch + ajv ReDoS) | - |
| F-118 | HIGH | jsdom 25 -> 28 (3 major versions behind) | - |
| F-130 | LOW | 5 POST routes missing response_model | - |
| F-131 | LOW | 5 `.map()` calls with index as React key | - |
| F-132 | LOW | 8 minor frontend dependency updates pending | - |
| F-133 | LOW | Patch/minor backend dependency updates pending | - |
| F-101 | LOW | Dead code: TokenResponse legacy schema | #87 |
| F-102 | LOW | Dead code: ApiKeyCreate + ApiKeyResponse schemas | #87 |
| F-103 | LOW | Dead code: UsageTracker.check_quota() | #88 |
| F-104 | LOW | Dead code: ModuleRegistry.list_modules() | #88 |
| F-105 | LOW | Dead code: formula engine Phase 4 stubs | #89 |
| F-106 | LOW | Dead code: FORMULAS dicts (test-only) | #89 |
| F-107 | LOW | Dead code: FormulaPreview component | #90 |
| F-108 | LOW | Inconsistent import: FormulaDefinition | #91 |
| F-109 | LOW | Filesystem vestiges: node_modules, egg-info, dist, .gitkeep | #92 |
| F-111 | LOW | 10 audit bug-hunting files to consolidate (this file) | #94 |
| F-113 | LOW | findings-backlog.md header desynchronized | #96 |
| SEC-4 | MEDIUM | CSP uses `unsafe-inline` for `script-src` | - |

---

## Pipeline History

### Pipeline 1 -- 2026-02-15 (`bug-hunting-2026-02-15-pipeline.md`)
First automated pipeline run (`/bug-pipeline`). Scope: backend + frontend static analysis. Found 8 findings (F-001 to F-008), all low severity code quality issues (test assertions, unused imports, ruff warnings). All resolved 2026-02-15.

### Pipeline 2 -- 2026-02-15 (`bug-hunting-2026-02-15-deep.md`)
Deep security scan (`/bug-pipeline` with OWASP focus + frontend). 6 new findings (F-009 to F-014). Notable: API key expiry not enforced (F-009), admin audit logging absent (F-010), no request body size limit (F-011), JWT TTL too long (F-012), LLM prompt unvalidated (F-013). All resolved 2026-02-15.

### Sequential Layers Audit -- 2026-02-15 (`bug-hunting-2026-02-15-sequential-layers.md`)
Manual layered audit (6 layers: deps, OWASP, code quality, endpoint mapping, frontend, live browser). Identified the critical frontend API routing bug (prefix `/modules/` missing across 4 module api.ts files, all requests returning 404). Also identified CORS PATCH method missing, CVE-2024-23342 (ecdsa), pip CVEs. The routing bug was resolved; CORS was resolved in subsequent pipeline.

### Initial Manual Audit -- 2026-02-15 (`bug-hunting-2026-02-15.md`)
Pre-pipeline manual audit by Opus 4.6. Broad coverage: OWASP, functional bugs, CVEs, dependencies, code quality. Established the SEC-1 through SEC-5 and BUG-1 through BUG-3 taxonomy. Score: 8.5/10. 80 findings total (mostly low-severity dependency updates and code quality). Key high-severity findings: localStorage token storage, in-memory rate limiting.

### Pipeline 3 -- 2026-02-16 (`bug-hunting-2026-02-16.md`)
Full pipeline with frontend + browser audit (10 pages). 8 new findings (F-024 to F-031). Critical finding: Globe 3D crash (F-026, resium TypeError). Accessibility findings (F-027, F-028, F-029). GDPR placeholder text (F-031). All resolved 2026-02-16 except F-026 which carried to pipeline 4.

### Pipeline 4 -- 2026-02-16 (`bug-hunting-2026-02-16-pipeline-4.md`)
Authenticated browser audit (admin credentials). 2 new findings: `access_token_expire_minutes` dead config (F-033) and "Invalid credentials" i18n gap (F-032). Confirmed F-026 (Globe 3D crash) still open. All resolved 2026-02-16.

### Pipeline 5 -- 2026-02-16 (`bug-hunting-2026-02-16-pipeline-5.md`)
Static scan only (no browser). No new findings -- all OWASP categories clean, 0 CVE, 0 dead code. Confirmed rate limiting at 5/min login and 3/min register. INFO-only output.

### Pipeline 6 -- 2026-02-16 (`bug-hunting-2026-02-16-pipeline-6.md`)
Full pipeline + browser audit. 3 new findings: i18n validation messages in English (F-034), `/formulas/my-overrides` returning 500 due to missing Alembic migration (F-035), legal pages missing back link (F-036). All resolved 2026-02-16.

### Pipeline 7 -- 2026-02-16 (`bug-hunting-2026-02-16-pipeline-7.md`)
Post-fix regression verification run (Docker restart with fresh images). 0 new findings. Verified 36 previously resolved findings across 32 OWASP rules, 17 FastAPI rules, 16 React/TS rules. Codebase confirmed clean. 1 finding open: F-023 (React 19 migration).

### Pipeline 8 -- 2026-02-18 (`bug-hunting-2026-02-18-pipeline-8.md`)
Large batch scan on branch `fix/bugfix-batch-issues-45-78`. 6 hunters, 39 raw findings, 38 after dedup. 15 selected for immediate fix (CRITICAL + HIGH + MEDIUM). Key fixes: DataFrame/dict type mismatch (F-086, CRITICAL), production config validators (F-087, F-088), usage counter race condition (F-089), information disclosure via exception leakage (F-091 to F-093, F-096), logic/correctness bugs in launch_risk and discovery_engine (F-098, F-099, F-100). 23 LOW findings (F-101 to F-123) deferred. 1471 tests passing after fixes. Directly resolved GitHub issue #61.
