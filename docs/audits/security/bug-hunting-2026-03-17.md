# Bug Hunting Audit Report -- 2026-03-17

## Run Summary

| Metric | Value |
|--------|-------|
| Mode | Pipeline complet (--no-browser) |
| Hunters | 11/12 (browser skipped) |
| Raw findings | 61 |
| After dedup | 48 |
| Confirmed | 44 |
| Refuted | 4 |
| Strong confirmed | 4 |

## Severity Distribution (confirmed)

| Severity | Count |
|----------|-------|
| HAUT | 5 |
| MOYEN | 19 |
| BAS | 20 |

## HAUT Findings (5)

### F-316 -- TIER-BYPASS-APIKEY [STRONG CONFIRMED]
- **File:** `backend/core/middleware.py`
- **Hunter:** endpoint
- **Description:** X-API-Key auth bypasses TierEnforcementMiddleware entirely; premium tier enforcement and quotas skipped

### F-323 -- API-CONTRACT-MISMATCH [STRONG CONFIRMED]
- **File:** `frontend/src/modules/launch-risk/types.ts`
- **Hunter:** typesafety
- **Description:** HighRiskObject TS type missing `object_alt_km` and `trajectory_alt_km` from backend HighRiskObjectSchema

### F-351 -- REACT-HOOKS-STATIC [STRONG CONFIRMED]
- **File:** `frontend/src/modules/cosmic-queries/components/CoordinateInput.tsx`
- **Hunter:** frontend
- **Description:** RadiusDisplay defined inside useMemo then called as JSX; component is recreated (new reference) on every parent render

### F-354 -- REACT-HOOKS-PRESERVE-MEMOIZATION + REACT-HOOKS-EXHAUSTIVE-DEPS [STRONG CONFIRMED]
- **File:** `frontend/src/modules/cosmic-queries/tabs/AnomaliesTab.tsx`
- **Hunter:** frontend
- **Description:** [MERGED FRONTEND-004+005] `handleDetect` useCallback missing `onAnomalyResult` dep — React Compiler detects mismatch (l.

### F-357 -- REACT-HOOKS-IMMUTABILITY [CONFIRMED]
- **File:** `frontend/src/modules/globe-3d/components/CesiumGlobe.tsx`
- **Hunter:** frontend
- **Description:** Direct mutation of Cesium viewer entity properties inside useEffect (`entity.path.show = {...}`)

## MOYEN Findings (19)

| F-ID | File | Rule | Hunter |
|------|------|------|--------|
| F-310 | `backend/modules/discovery_engine/router.py` | EXCEPT-TOO-BROAD | correctness |
| F-311 | `backend/shared/data_sources/spacetrack.py` | EXT-NO-TIMEOUT | correctness |
| F-312 | `backend/shared/formula_engine.py` | LOGIC-DIV-ZERO | correctness |
| F-321 | `backend/` | PY-TYPE-IGNORE-BASELINE-EXCEEDED | typesafety |
| F-324 | `backend/modules/launch_risk/router.py` | LAYER-LOGIC-IN-ROUTER | arch |
| F-325 | `backend/modules/launch_risk/router.py` | LAYER-LOGIC-IN-ROUTER | arch |
| F-326 | `backend/modules/launch_risk/router.py` | LAYER-LOGIC-IN-ROUTER | arch |
| F-327 | `backend/modules/discovery_engine/router.py` | LAYER-LOGIC-IN-ROUTER | arch |
| F-328 | `backend/modules/discovery_engine/router.py` | LAYER-LOGIC-IN-ROUTER | arch |
| F-329 | `backend/modules/launch_risk/service.py` | COUPLING-HIGH-12 | arch |
| F-331 | `backend/modules/launch_risk/service.py` | FILE-TOO-LONG-879 | complexity |
| F-332 | `backend/shared/data_sources/vizier.py` | FILE-TOO-LONG-701 | complexity |
| F-333 | `backend/modules/discovery_engine/rules_service.py` | FILE-TOO-LONG-517 | complexity |
| F-334 | `backend/modules/discovery_engine/poi_service.py` | FILE-TOO-LONG-474 | complexity |
| F-335 | `backend/shared/data_sources/vizier.py` | FUNC-TOO-LONG-53 | complexity |
| F-336 | `backend/modules/launch_risk/service.py` | FUNC-TOO-LONG-63 | complexity |
| F-337 | `backend/modules/launch_risk/service.py` | FUNC-TOO-LONG-61 | complexity |
| F-352 | `frontend/src/modules/cosmic-queries/components/CrossmatchOptions.tsx` | REACT-REFRESH-EXPORTS | frontend |
| F-356 | `frontend/src/modules/cosmic-queries/tabs/ResultsTab.tsx` | REACT-HOOKS-EXHAUSTIVE-DEPS | frontend |

## BAS Findings (20)

| F-ID | File | Rule | Hunter |
|------|------|------|--------|
| F-313 | `backend/modules/cosmic_queries/service.py` | EDGE-EMPTY-COLLECTION | correctness |
| F-314 | `backend/modules/globe_3d/service.py` | EXCEPT-TOO-BROAD | correctness |
| F-315 | `backend/api/v1/auth.py` | A07-TIMING | owasp |
| F-318 | `backend/api/v1/auth.py` | RATE-LIMIT-MISSING | endpoint |
| F-319 | `backend/api/v1/admin.py` | VALIDATE-MISSING | endpoint |
| F-320 | `backend/modules/cosmic_queries/router.py` | VALIDATE-MISSING | endpoint |
| F-322 | `frontend/src/modules/globe-3d/components/CesiumGlobe.tsx:96` | TS-AS-UNKNOWN | typesafety |
| F-330 | `pyproject.toml` | PINNING-pyproject.toml | dep |
| F-338 | `backend/modules/launch_risk/service.py` | FUNC-TOO-LONG-55 | complexity |
| F-339 | `backend/shared/data_sources/vizier.py` | FUNC-TOO-LONG-53 | complexity |
| F-340 | `backend/modules/launch_risk/service.py` | NESTING-DEEP-4 | complexity |
| F-343 | `frontend/src/core/layout/useSystemStatus.ts` | DEAD-EXPORT-systemStatusKeys | deadcode |
| F-344 | `frontend/src/modules/discovery-engine/api.ts` | DEAD-EXPORT-usePOI | deadcode |
| F-345 | `frontend/src/modules/discovery-engine/api.ts` | DEAD-EXPORT-useDeletePOI | deadcode |
| F-346 | `frontend/src/shared/components/index.ts` | DEAD-EXPORT-ParameterSlider | deadcode |
| F-347 | `frontend/src/modules/cosmic-queries/hooks/useAladinViewer.ts` | DEAD-TYPE-AladinStatus | deadcode |
| F-348 | `backend/tests/unit/modules/discovery_engine/test_models.py` | TEST-PHANTOM | testquality |
| F-349 | `backend/tests/unit/modules/discovery_engine/test_discovery_service.py` | TEST-MOCK-HEAVY | testquality |
| F-350 | `backend/tests/unit/core/test_lifespan.py` | TEST-MOCK-HEAVY | testquality |
| F-355 | `frontend/src/modules/cosmic-queries/tabs/DiagramTab.tsx` | REACT-REFRESH-EXPORTS | frontend |

## Refuted (4)

- **F-317** (endpoint): `assessment_id: str` lacks UUID format validation; all other resource IDs use `u
- **F-341** (deadcode): `waitFor` re-export at line 85 unused; tests import directly from @testing-libra
- **F-342** (deadcode): `within` re-export at line 85 unused
- **F-353** (frontend): Unused variable `user` in test file — [DOWNGRADED HAUT→BAS: test file, no runtim
