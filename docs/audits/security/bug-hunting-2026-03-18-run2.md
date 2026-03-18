# Bug Hunting Audit Report -- 2026-03-18 (Run 2)
> Pipeline complet --no-browser | 11 hunters | Run ID: 20260318-134912
> Previous run today: 2026-03-18 (56 raw, 39 deduped, 36 confirmed, 4 refuted, 2 fixed)

## Executive Summary

- Raw findings: 66 (11 hunters)
- After aggregation: 44 (31 new F-390..F-420, 11 KNOWN, 2 RESOLVED-DUPLICATE)
- Skeptic: 29 CONFIRMED, 1 REFUTED
- Referee: 12 independent findings (9 corroborated hunters)
- Final: 8 STRONG CONFIRMED, 35 CONFIRMED, 1 REFUTED
- Regressions: 0 (0.5 check clean)
- Deadcode: CLEAN (ruff F401/F841: 0, vulture: 0, knip: 0)

## Severity Breakdown

| Severity | Count | Action |
|----------|-------|--------|
| HAUT | 1 | RESOLVED-DUPLICATE:F-312 regression (formula_engine ** bypass) |
| MOYEN | 21 | 19 new + 2 known |
| BAS | 21 | 11 new + 9 known + 1 resolved-dup (REFUTED) |
| INFO | 1 | F-397 user_id exposure (low impact) |

## Action Required (HAUT)

### [RESOLVED-DUPLICATE:F-312] -- STRONG CONFIRMED
- **File**: backend/shared/formula_engine.py
- **Issue**: `**` operator bypasses `_bounded_pow`; `ThreadPoolExecutor.__exit__` blocks event loop on timeout
- **Referee**: R-001 corroborates
- **Risk**: Runaway `x**(y**z)` blocks async event loop indefinitely

## New Findings (MOYEN) -- Top Priority

### F-390 -- Globe3D object_type filter broken (STRONG CONFIRMED)
- All Celestrak satellites hardcoded as PAYLOAD; DEBRIS/ROCKET BODY filtering returns empty

### F-391 -- No circuit breaker on external services (STRONG CONFIRMED)
- SpaceTrack/Celestrak/VizieR: each failed request pays full retry+timeout (up to 180s)

### F-392 -- refresh_token_expire_days config dead (STRONG CONFIRMED)
- Refresh token TTL always 7 days regardless of config setting

### F-398 -- Missing composite index lr_risk_assessments (CONFIRMED)
- ORDER BY created_at DESC requires explicit Sort after user_id index scan

### F-399..F-411 -- Complexity findings (12 findings, all CONFIRMED)
- CC >= 11 on 12 functions + 4 files > 400 lines
- Hotspots: middleware.py CC=16, globe_3d/service.py CC=16, anomaly_service.py CC=15

### F-418-F-419 -- React Refresh warnings (CONFIRMED)
- Non-component exports in CesiumGlobe.tsx and test-utils.tsx

## REFUTED

### [RESOLVED-DUPLICATE:F-159] -- console.debug guard
- Skeptic verified: `import.meta.env.DEV` guard IS present at L60-69
- False positive: hunter didn't detect Vite env API pattern

## Comparison with Previous Run (today)

| Metric | Run 1 | Run 2 | Delta |
|--------|-------|-------|-------|
| Raw findings | 56 | 66 | +10 |
| After dedup | 39 | 44 | +5 |
| Confirmed | 36 | 43 | +7 |
| Refuted | 4 | 1 | -3 |
| HAUT | 2 | 1 | -1 (2 fixed) |
| MOYEN | ? | 21 | - |
| New F-IDs | F-358..F-389 | F-390..F-420 | +31 new |
