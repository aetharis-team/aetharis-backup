# Matrice de Couverture Fonctionnelle
> Mise a jour par /bug-pipeline. Reset avec /hunting-bugs --reset-coverage

## Progression
- Backend : 0/83 endpoints testes
- Frontend : 10/10 pages testees
- Total : 10/93 (11%)

## Frontend Pages
| Route | Page | Static | Live | Bugs | Last Test |
|-------|------|--------|------|------|-----------|
| /login | Login | - | 2026-02-16 | 1 | 2026-02-16 |
| /register | Register | - | 2026-02-16 | 0 | 2026-02-16 |
| /privacy | Privacy | - | 2026-02-16 | 1 | 2026-02-16 |
| /terms | Terms | - | 2026-02-16 | 1 | 2026-02-16 |
| /modules/cosmic-queries | Cosmic Queries | - | 2026-02-16 | 2 (CQ-2,CQ-4) | 2026-03-07 |
| /modules/discovery-engine | Discovery Engine | - | 2026-02-16 | 1 (DE-2) | 2026-03-07 |
| /modules/launch-risk | Launch Risk | - | 2026-02-16 | 3 (LR-1,LR-3,LR-4) | 2026-03-07 |
| /modules/globe-3d | Globe 3D | - | 2026-02-16 | 0 | 2026-02-16 |
| /settings | Settings | - | 2026-02-16 | 0 | 2026-02-16 |
| /admin | Admin | - | 2026-02-16 | 1 (ADM-2) | 2026-03-07 |

## Backend Endpoints -- Auth (9)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /api/v1/auth/register | POST | - | 0 | - |
| /api/v1/auth/login | POST | - | 0 | - |
| /api/v1/auth/refresh | POST | - | 1 (F-119) | 2026-02-19 |
| /api/v1/auth/logout | POST | - | 0 | - |
| /api/v1/auth/me | GET | - | 0 | - |
| /api/v1/auth/export | GET | - | 0 | - |
| /api/v1/auth/delete-account | POST | - | 0 | - |
| /api/v1/auth/cancel-deletion | POST | - | 0 | - |
| /api/v1/auth/profile | PATCH | - | 0 | - |

## Backend Endpoints -- Admin (11)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /api/v1/admin/users | GET | - | 0 | - |
| /api/v1/admin/users/{user_id}/role | PATCH | - | 0 | - |
| /api/v1/admin/usage/{user_id} | GET | - | 1 (ADM-2) | 2026-03-07 |
| /api/v1/admin/pipeline/status | GET | - | 0 | - |
| /api/v1/admin/pipeline/history | GET | - | 0 | - |
| /api/v1/admin/pipeline/trigger/{job_id} | POST | - | 1 (F-096) | 2026-02-18 |
| /api/v1/admin/health/sources | GET | - | 0 | - |
| /api/v1/admin/cache/stats | GET | - | 0 | - |
| /api/v1/admin/cache/clear/{source} | POST | - | 0 | - |
| /api/v1/admin/gdpr/pending-deletions | GET | - | 0 | - |
| /api/v1/admin/gdpr/purge/{user_id} | POST | - | 1 (F-096) | 2026-02-18 |

## Backend Endpoints -- Formulas (10)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /api/v1/formulas | GET | - | 0 | - |
| /api/v1/formulas/by-key/{formula_key}/versions | GET | - | 0 | - |
| /api/v1/formulas/by-key/{formula_key}/preview | POST | - | 2 (F-091,F-121) | 2026-02-19 |
| /api/v1/formulas/by-key/{formula_key}/revert | POST | - | 0 | - |
| /api/v1/formulas/by-key/{formula_key} | PUT | - | 0 | - |
| /api/v1/formulas/by-key/{formula_key} | GET | - | 0 | - |
| /api/v1/formulas/my-overrides | GET | - | 0 | - |
| /api/v1/formulas/by-key/{formula_key}/my-override | GET | - | 0 | - |
| /api/v1/formulas/by-key/{formula_key}/my-override | PUT | - | 0 | - |
| /api/v1/formulas/by-key/{formula_key}/my-override | DELETE | - | 0 | - |

## Backend Endpoints -- Cosmic Queries (13)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /api/v1/modules/cosmic-queries/catalogs | GET | - | 0 | - |
| /api/v1/modules/cosmic-queries/resolve/{name} | GET | - | 0 | - |
| /api/v1/modules/cosmic-queries/query/multi | GET | - | 1 (CQ-4) | 2026-03-07 |
| /api/v1/modules/cosmic-queries/query/{catalog_name} | GET | - | 1 (CQ-4) | 2026-03-07 |
| /api/v1/modules/cosmic-queries/crossmatch | GET | - | 1 (CQ-4) | 2026-03-07 |
| /api/v1/modules/cosmic-queries/anomalies | POST | - | 0 | - |
| /api/v1/modules/cosmic-queries/anomalies/interpret | POST | - | 0 | - |
| /api/v1/modules/cosmic-queries/llm/status | GET | - | 0 | - |
| /api/v1/modules/cosmic-queries/history | GET | - | 0 | - |
| /api/v1/modules/cosmic-queries/history/{entry_id}/favorite | POST | - | 0 | - |
| /api/v1/modules/cosmic-queries/saved-queries | GET | - | 0 | - |
| /api/v1/modules/cosmic-queries/saved-queries | POST | - | 0 | - |
| /api/v1/modules/cosmic-queries/saved-queries/{query_id} | DELETE | - | 0 | - |

## Backend Endpoints -- Discovery Engine (12)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /api/v1/modules/discovery-engine/rules | GET | - | 0 | - |
| /api/v1/modules/discovery-engine/rules | POST | - | 0 | - |
| /api/v1/modules/discovery-engine/rules/{rule_id}/toggle | POST | - | 0 | - |
| /api/v1/modules/discovery-engine/rules/{rule_id} | DELETE | - | 0 | - |
| /api/v1/modules/discovery-engine/scan | POST | - | 1 (F-086) | 2026-02-18 |
| /api/v1/modules/discovery-engine/pois | GET | - | 0 | - |
| /api/v1/modules/discovery-engine/pois/{poi_id} | GET | - | 0 | - |
| /api/v1/modules/discovery-engine/pois/batch | POST | - | 0 | - |
| /api/v1/modules/discovery-engine/pois/{poi_id}/status | POST | - | 0 | - |
| /api/v1/modules/discovery-engine/pois/{poi_id}/interpret | POST | - | 0 | - |
| /api/v1/modules/discovery-engine/pois/{poi_id} | DELETE | - | 0 | - |
| /api/v1/modules/discovery-engine/stats | GET | - | 1 (DE-2) | 2026-03-07 |

## Backend Endpoints -- Globe 3D (14)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /api/v1/modules/globe-3d/czml | POST | - | 2 (F-116,F-123) | 2026-02-19 |
| /api/v1/modules/globe-3d/ground-track/{norad_id} | GET | - | 0 | - |
| /api/v1/modules/globe-3d/visibility | POST | - | 0 | - |
| /api/v1/modules/globe-3d/orbital-info/{norad_id} | GET | - | 0 | - |
| /api/v1/modules/globe-3d/views | GET | - | 0 | - |
| /api/v1/modules/globe-3d/views | POST | - | 0 | - |
| /api/v1/modules/globe-3d/views/{view_id} | GET | - | 0 | - |
| /api/v1/modules/globe-3d/views/{view_id} | PUT | - | 0 | - |
| /api/v1/modules/globe-3d/views/{view_id} | DELETE | - | 0 | - |
| /api/v1/modules/globe-3d/tracked | GET | - | 0 | - |
| /api/v1/modules/globe-3d/tracked | POST | - | 0 | - |
| /api/v1/modules/globe-3d/tracked/{tracked_id} | PUT | - | 0 | - |
| /api/v1/modules/globe-3d/tracked/{tracked_id} | DELETE | - | 0 | - |
| /api/v1/modules/globe-3d/tracked/czml | POST | - | 0 | - |

## Backend Endpoints -- Launch Risk (11)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /api/v1/modules/launch-risk/sites | GET | - | 0 | - |
| /api/v1/modules/launch-risk/sites/{name} | GET | - | 0 | - |
| /api/v1/modules/launch-risk/orbits | GET | - | 0 | - |
| /api/v1/modules/launch-risk/orbits/{name} | GET | - | 0 | - |
| /api/v1/modules/launch-risk/tle/categories | GET | - | 0 | - |
| /api/v1/modules/launch-risk/tle/{category} | GET | - | 0 | - |
| /api/v1/modules/launch-risk/spacetrack/status | GET | - | 0 | - |
| /api/v1/modules/launch-risk/spacetrack/objects | GET | - | 0 | - |
| /api/v1/modules/launch-risk/orbital-data | GET | - | 0 | - |
| /api/v1/modules/launch-risk/data-sources/status | GET | - | 0 | - |
| /api/v1/modules/launch-risk/assess | POST | - | 5 (F-099,F-100,LR-1,LR-3,LR-4) | 2026-03-07 |

## Backend Endpoints -- Health (2)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /health/live | GET | - | 0 | - |
| /health/ready | GET | - | 0 | - |

## Backend Endpoints -- Debug (1)
| Route | Method | Tested | Bugs | Last Test |
|-------|--------|--------|------|-----------|
| /api/v1/debug/client-errors | POST | - | 1 (F-090) | 2026-02-18 |
