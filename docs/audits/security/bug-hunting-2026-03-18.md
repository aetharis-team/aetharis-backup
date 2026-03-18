# Bug Hunting Audit Report -- 2026-03-18

## Executive Summary

Full pipeline scan (--no-browser) on Aetharis v1.0.0. 11 hunters dispatched,
56 raw findings aggregated to 39 deduplicated. Skeptic confirmed 36, refuted 4.
Referee cross-validated. 2 HAUT findings fixed (F-358, F-389). 34 new findings
added to backlog with GitHub issues.

## Pipeline Configuration

- Mode: full (--no-browser)
- Branch: main (83288e9)
- Hunters: dep, owasp, deadcode, endpoint, frontend, correctness, typesafety, complexity, arch, db, testquality
- Skipped: browser (--no-browser)

## Scan Results

| Stage | Count |
|-------|-------|
| Raw findings (hunters) | 56 |
| After dedup (aggregator) | 39 |
| After skeptic | CONFIRMED: 36, REFUTED: 2, UNCERTAIN: 2 |
| After referee | Additional findings cross-validated |
| Final-Verdict | STRONG CONFIRMED: 16, CONFIRMED: 20, REFUTED: 4 |

## Findings by Severity

| Severity | Count | Fixed | Backlog |
|----------|-------|-------|---------|
| HAUT | 2 | 2 | 0 |
| MOYEN | 15 | 0 | 15 |
| BAS | 17 | 0 | 17 |
| INFO | 2 | 0 | 2 |
| REFUTED | 4 | -- | -- |

## Findings by Hunter

| Hunter | Raw | Deduped | Confirmed |
|--------|-----|---------|-----------|
| dep | 5 | 3 | 3 |
| owasp | 5 | 4 | 4 |
| deadcode | 3 | 1 | 1 |
| endpoint | 8 | 7 | 7 |
| frontend | 5 | 3 | 3 |
| correctness | 7 | 6 | 6 |
| typesafety | 7 | 3 | 3 |
| complexity | 0 | 0 | 0 |
| arch | 7 | 7 | 7 |
| db | 6 | 2 | 2 |
| testquality | 3 | 3 | 2 |

## Fixes Applied

| F-ID | Severity | Description | Fix | Tests |
|------|----------|-------------|-----|-------|
| F-358 | HAUT | SpaceTrackClient sans async with -- fuite TCP | async with wrapper | test_spacetrack_objects_closes_client |
| F-389 | HAUT | CesiumGlobe entity mutation dans useEffect | Extract updateEntityVisibility() | test_regression_F389_update_entity_visibility |

## Refuted Findings

| F-ID | Hunter | Reason |
|------|--------|--------|
| F-349 | testquality | Mock:assert ratio 8.0 -- not re-detected, stale |
| F-388 | deadcode | extract_response_content in __all__ -- external usage possible |
| F-390 | frontend | SkyViewPanel.test unused var -- test file, not production |
| F-391 | frontend | test-utils fast refresh export -- test utility, not production |

## Comparison with Previous Run (2026-03-17)

| Metric | Previous | Current | Delta |
|--------|----------|---------|-------|
| Raw findings | 61 | 56 | -5 |
| Deduped | 48 | 39 | -9 |
| Confirmed | 44 | 36 | -8 |
| Refuted | 4 | 4 | 0 |
| Fixed | 10 | 2 | -8 |
| Regressions | 0 | 0 | 0 |

## GitHub Issues Created

36 issues created (#188-#223) covering all confirmed findings.
