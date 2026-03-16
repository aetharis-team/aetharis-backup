# Bug Hunting Audit -- 2026-03-16

## Resume executif

Pipeline complet (11 hunters, --no-browser). 67 findings bruts -> 53 dedupliques -> 50 confirmes (3 refuted).

| Metrique | Valeur |
|----------|--------|
| Mode | Pipeline complet (--no-browser) |
| Hunters | 11/12 (browser skipped) |
| Raw findings | 67 |
| After dedup | 53 |
| After skeptic | 27 CONFIRMED, 2 UNCERTAIN, 2 REFUTED |
| After reconciliation | 9 STRONG CONFIRMED, 40 CONFIRMED, 3 REFUTED |
| Non-refuted | 50 |

### Par severite

| Severite | Count |
|----------|-------|
| HAUT (Action Required) | 5 |
| MOYEN (Recommended) | 30 |
| BAS (Minor) | 15 |

---

## Action Required (HAUT)

### F-260 [correctness] EXT-NO-TIMEOUT
- **File** : backend/shared/llm/client.py
- **Description** : `_timeout` stored at L33 but never passed to `model.respond()` (L86); event loop blocks indefinitely if LM Studio hangs
- **Evidence** : L33 `self._timeout=timeout`; L86 `await model.respond(chat, config=config)` — config has no timeout field
- **Suggested fix** : `asyncio.wait_for(model.respond(chat, config=config), timeout=self._timeout)`
- **Final-Verdict** : STRONG CONFIRMED

### F-261 [correctness] LOGIC-DIV-ZERO
- **File** : backend/modules/launch_risk/service.py
- **Description** : `orbital_congestion_scale.divisor` coefficient overridable to 0 via FormulaProvider; L316 `total_objects/oc_div` raises unhandled ZeroDivisionError
- **Evidence** : L313 `oc_div=_fc(...,"divisor",10)`; L316 `min(total_objects/oc_div, oc_max)` — no zero guard
- **Suggested fix** : `oc_div = max(oc_div, 1)` before L316
- **Final-Verdict** : STRONG CONFIRMED

### F-262 [correctness] LOGIC-DIV-ZERO
- **File** : backend/modules/launch_risk/service.py
- **Description** : `collision_prob_scale_log.floor` overridable to 0 or negative; `math.log10(clamped_prob)` raises ValueError when `collision_prob=0`
- **Evidence** : L301 `cp_floor=_fc(...,"floor",1e-10)`; L304 `math.log10(clamped_prob)`
- **Suggested fix** : `cp_floor = max(cp_floor, 1e-20)`
- **Final-Verdict** : STRONG CONFIRMED

### F-266 [owasp] CVE-2026-32597
- **File** : pyproject.toml / requirements-ci.txt
- **Description** : PyJWT 2.11.0 accepts tokens with unknown `crit` header extensions violating RFC 7515 §4.1.11 (CVSS 7.5 HIGH); CI lock file pins vulnerable version at line 83
- **Evidence** : `pip-audit: pyjwt 2.11.0 → CVE-2026-32597, fix_versions=["2.12.0"]`; `requirements-ci.txt:83 PyJWT==2.11.0`
- **Suggested fix** : Upgrade `pyjwt>=2.12.0` in pyproject.toml; regenerate requirements-ci.txt
- **Final-Verdict** : CONFIRMED

### F-267 [owasp] A04-RATE-LIMIT-BYPASS
- **File** : backend/core/middleware.py
- **Description** : `_get_client_ip()` trusts `X-Forwarded-For` unconditionally; attacker spoofs IP to bypass rate limits on /auth/login (5/min), /auth/register (3/min), GDPR endpoints (3/min)
- **Evidence** : L210-214 `forwarded.split(",")[0].strip()` — no proxy whitelist; all IP-keyed rate limits bypassable
- **Suggested fix** : Add `TRUSTED_PROXIES` CIDR setting; only honour header when direct peer IP is in list
- **Final-Verdict** : STRONG CONFIRMED

---

## Recommended (MOYEN)

### F-263 [correctness] ASYNC-RACE
- **File** : backend/core/usage.py
- **Description** : `increment()` performs INCR+EXPIRE as separate awaits; connection drop between them leaves Redis key with no TTL (unbounded memory growth)
- **Suggested fix** : `async with self._redis.pipeline(transaction=True) as pipe: pipe.incr(k); pipe.expire(k, ttl); await pipe.execute()`
- **Final-Verdict** : STRONG CONFIRMED

### F-264 [correctness] LOGIC-MISSING-CHECK
- **File** : backend/shared/formula_engine.py
- **Description** : `pow(base, exp)` bypasses `_EXPONENT_RE` regex; 2s timeout catches DoS but cannot kill zombie thread (CPU/memory consumed until completion)
- **Suggested fix** : Override `interp.symtable["pow"]` with bounded wrapper: `lambda b,e: pow(b, min(e, MAX_EXPONENT_VALUE))`
- **Final-Verdict** : CONFIRMED

### F-265 [correctness] EDGE-EMPTY-COLLECTION
- **File** : backend/modules/cosmic_queries/router.py (+ 4 others)
- **Description** : Pagination `offset` has `ge=0` but no upper bound; `offset=999999999` causes PostgreSQL to skip millions of rows (query-level DoS)
- **Suggested fix** : Add `le=10000` (or site-appropriate cap) to all offset Query/Field parameters
- **Final-Verdict** : STRONG CONFIRMED

### F-268 [endpoint] RESPONSE-MODEL-MISSING
- **File** : backend/modules/launch_risk/router.py
- **Description** : `GET /assessments` returns `dict[str, Any]` with no response_model; future internal fields can leak unfiltered
- **Suggested fix** : Define `AssessmentListResponse` Pydantic schema; attach as `response_model`
- **Final-Verdict** : STRONG CONFIRMED

### F-269 [endpoint] RESPONSE-MODEL-MISSING
- **File** : backend/modules/launch_risk/router.py
- **Description** : `GET /assessments/{id}` returns raw dict containing `risk_factors`, `high_risk_objects`, `density_analysis` with no response_model
- **Suggested fix** : Define `AssessmentDetailResponse` Pydantic schema covering only intended public fields
- **Final-Verdict** : CONFIRMED

### F-270 [db] N+1-SERVICE
- **File** : backend/modules/discovery_engine/service.py
- **Description** : `_persist_pois` executes SELECT per POI via `_ensure_rule_in_db` with no inter-iteration caching; N POIs → N queries
- **Suggested fix** : Cache rule lookups in `dict` keyed by `rule_name` before loop, or bulk-fetch all needed rules once
- **Final-Verdict** : CONFIRMED

### F-272 [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/api/v1/status.py
- **Description** : L65: `lms_client.llm.list_loaded()` suppression lacks justification comment
- **Suggested fix** : Add: `# lmstudio SDK has no type stubs; attr-defined suppressed`
- **Final-Verdict** : CONFIRMED

### F-273 [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/core/config.py
- **Description** : L97: `@computed_field` decorator suppression lacks justification
- **Suggested fix** : Add: `# Pydantic v2 @computed_field incompatible with mypy prop-decorator check`
- **Final-Verdict** : CONFIRMED

### F-274 [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/core/config.py
- **Description** : L102: second `@computed_field` suppression lacks justification
- **Suggested fix** : Add: `# Pydantic v2 @computed_field incompatible with mypy prop-decorator check`
- **Final-Verdict** : CONFIRMED

### F-275 [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/modules/launch_risk/router.py
- **Description** : L393: `get_orbit_details` assignment suppression lacks justification
- **Suggested fix** : Add: `# get_orbit_details return type is broader than OrbitDetails assignment target`
- **Final-Verdict** : CONFIRMED

### F-276 [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/shared/external_catalogs/simbad.py
- **Description** : L147,149: `table.columns` / table iteration attr-defined suppressions lack justification
- **Suggested fix** : Add: `# astropy Table has no type stubs; runtime attribute access required`
- **Final-Verdict** : CONFIRMED

### F-277 [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/shared/external_catalogs/simbad.py
- **Description** : L160-186: 8 index/operator suppressions on `row`/`columns` objects lack justification
- **Suggested fix** : Add: `# SIMBAD Table row:object requires runtime index access; no typed API available`
- **Final-Verdict** : CONFIRMED

### F-278 [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/shared/external_catalogs/vsx.py
- **Description** : L134,137,139-160: 7 suppressions in `_parse_table`/`_parse_row` lack justification
- **Suggested fix** : Add: `# VSX astropy Table API untyped; runtime access patterns required`
- **Final-Verdict** : CONFIRMED

### F-279 [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/shared/formula_repository.py
- **Description** : L115-116: sentinel pattern assignment suppressions lack justification
- **Suggested fix** : None = _SENTINEL  # type: ignore[assignment]`
- **Final-Verdict** : HIGH

### F-280 [arch] LAYER-LOGIC-IN-ROUTER
- **File** : backend/modules/launch_risk/router.py
- **Description** : 3 endpoints (list/get/delete assessments) execute raw SQLAlchemy queries in router, bypassing `RiskService` entirely
- **Suggested fix** : Move to `RiskService.list_assessments()`, `.get_assessment()`, `.delete_assessment()`
- **Final-Verdict** : STRONG CONFIRMED

### F-281 [arch] LAYER-LOGIC-IN-ROUTER
- **File** : backend/modules/launch_risk/router.py
- **Description** : 4 data-source endpoints instantiate `SpaceTrackClient`/call `fetch_tle()` directly in router
- **Suggested fix** : Add `RiskService.get_spacetrack_status/objects/tle()`
- **Final-Verdict** : STRONG CONFIRMED

### F-282 [arch] LAYER-LOGIC-IN-ROUTER
- **File** : backend/modules/cosmic_queries/router.py
- **Description** : `detect_anomalies` instantiates `FormulaProvider`+`AnomalyService` in router, creating a second service-construction path
- **Suggested fix** : Add `CatalogService.detect_anomalies()`; route through `_build_service()`
- **Final-Verdict** : CONFIRMED

### F-283 [arch] COUPLING-HIGH-11
- **File** : backend/modules/launch_risk/router.py
- **Description** : 11 distinct imports (9 top-level + 2 late `sqlalchemy`/`launch_risk.models` hidden in function bodies)
- **Suggested fix** : Resolves automatically via F-280+F-281 service extraction
- **Final-Verdict** : CONFIRMED

### F-285 [complexity] FUNC-TOO-LONG-107
- **File** : backend/modules/launch_risk/service.py
- **Description** : `generate_recommendations()` at 107 lines with 7 sequential recommendation dicts and repeated if/threshold checks
- **Suggested fix** : Extract `_check_debris_recommendation()`, `_check_collision_recommendation()`, etc.
- **Final-Verdict** : CONFIRMED

### F-286 [complexity] FILE-TOO-LONG-756
- **File** : backend/shared/data_sources/vizier.py
- **Description** : 6 similar async query methods (~50 lines each) across 756-line file
- **Suggested fix** : Extract shared `_query_catalog()` helper; deduplicate parallel catalog definitions
- **Final-Verdict** : CONFIRMED

### F-287 [complexity] FUNC-TOO-LONG-102
- **File** : backend/modules/discovery_engine/rules_service.py
- **Description** : `get_preset_rules()` at 102 lines of sequential hardcoded rule definitions
- **Suggested fix** : Move rule definitions to YAML/JSON or use rule factory pattern
- **Final-Verdict** : CONFIRMED

### F-288 [complexity] FUNC-TOO-LONG-65
- **File** : backend/modules/launch_risk/service.py
- **Description** : `calculate_collision_probability()` at 65 lines combining Keplerian conjunction + hypergeometric scoring
- **Suggested fix** : Extract `_calculate_keplerian_conjunction()`
- **Final-Verdict** : CONFIRMED

### F-289 [complexity] FUNC-TOO-LONG-88
- **File** : backend/modules/globe_3d/service.py
- **Description** : `generate_czml()` at 88 lines orchestrating satellite tracking, ground track, and position batching
- **Suggested fix** : Extract `_generate_ground_track()`
- **Final-Verdict** : CONFIRMED

### F-290 [complexity] FILE-TOO-LONG-330
- **File** : frontend/src/modules/cosmic-queries/components/pdf/ReportDocument.tsx
- **Description** : React PDF component at 330 lines with complex nested structure
- **Suggested fix** : Break into `<ReportHeader />`, `<ReportSections />`, `<ReportFooter />`
- **Final-Verdict** : CONFIRMED

### F-291 [complexity] FILE-TOO-LONG-312
- **File** : frontend/src/modules/cosmic-queries/tabs/SearchTab.tsx
- **Description** : Search tab at 312 lines mixing query input + result display + pagination (mixed concerns)
- **Suggested fix** : Extract `<SearchForm />`, `<ResultsTable />`, `<PaginationControls />`
- **Final-Verdict** : CONFIRMED

### F-295 [deadcode] DEP-UNUSED
- **File** : frontend/package.json
- **Description** : `@visx/shape` never imported anywhere in `src/`
- **Suggested fix** : Remove from `dependencies`
- **Final-Verdict** : CONFIRMED

### F-296 [deadcode] DEP-UNUSED
- **File** : frontend/package.json
- **Description** : `@visx/xychart` never imported anywhere in `src/`
- **Suggested fix** : Remove from `dependencies`
- **Final-Verdict** : CONFIRMED

### F-297 [deadcode] DEP-UNUSED
- **File** : frontend/package.json
- **Description** : `d3-scale-chromatic` never imported in `src/` (used only as peer dep)
- **Suggested fix** : Remove from `dependencies`
- **Final-Verdict** : CONFIRMED

### F-308 [frontend] ERROR-LOGGING
- **File** : frontend/src/modules/cosmic-queries/components/PDFExportButton.tsx
- **Description** : `console.error` called with PDF export failure in production code; bypasses `errorReporter` service tracking
- **Suggested fix** : Replace with `errorReporter.report(err)` for consistent prod visibility
- **Final-Verdict** : CONFIRMED

### [RESOLVED-DUPLICATE:F-241] [typesafety] PY-TYPE-IGNORE-NOJUST
- **File** : backend/shared/llm/client.py
- **Description** : L268: `json.loads` assignment suppression lacks justification; L258 (identical pattern) has comment — F-241 may have partially fixed this file
- **Suggested fix** : Add: `# json.loads returns Any, narrowed by caller` (matching L258 style)
- **Final-Verdict** : CONFIRMED

---

## Minor (BAS)

| ID | Classe | File | Rule | Description |
|----|--------|------|------|-------------|
| F-271 | db | backend/shared/formula_seed.py | SEED-DRIFT | Header comment claims "26 shared formulas / launch_risk (14 formulas)" but seed  |
| F-284 | arch | frontend/src/modules/cosmic-queries/hooks/useHRReferenceData.ts | FE-DIRECT-FETCH | Direct `fetch()` call to static asset bypasses the `api/` abstraction layer esta |
| F-292 | complexity | backend/modules/discovery_engine/rules_service.py | FUNC-TOO-LONG-73 | `_evaluate_condition()` at 73 lines with sequential if/elif chain for condition  |
| F-294 | complexity | frontend/src/modules/cosmic-queries/components/SkyViewPanel.tsx | FILE-TOO-LONG-270 | SkyViewPanel at 270 lines combining D3 visualization + Aladin interaction + stat |
| F-298 | deadcode | frontend/package.json | DEP-UNUSED | `@types/d3-scale-chromatic` unused (follows parent `d3-scale-chromatic` removal) |
| F-299 | deadcode | frontend/package.json | DEP-UNUSED | `dependency-cruiser` devDependency not used in codebase |
| F-300 | deadcode | frontend/src/api/formulas.ts | KNIP-EXPORT | `previewFormula` exported with 0 call sites in entire codebase |
| F-301 | deadcode | frontend/src/test/test-utils.tsx | KNIP-EXPORT | `createTestQueryClient` exported but not imported by any test file |
| F-302 | deadcode | frontend/src/api/hooks/useAdminFormulas.ts | KNIP-EXPORT | `adminFormulaKeys` exported with 0 usage |
| F-303 | testquality | backend/tests/unit/modules/discovery_engine/test_models.py | TEST-PHANTOM | `test_different_users_same_name_ok`: no explicit assertion (implicit no-raise);  |
| F-304 | testquality | backend/tests/unit/shared/test_llm_agents.py | TEST-PHANTOM | `test_includes_extra_fields`: calls `interpret_anomaly` but captures nothing and |
| F-305 | testquality | backend/tests/unit/shared/test_spacetrack.py | TEST-PHANTOM | `test_close_no_client`: verifies `close()` with `_client=None` doesn't crash but |
| F-306 | testquality | backend/tests/unit/modules/globe_3d/test_router.py | TEST-MOCK-HEAVY | Mock:assert ratio 4.5:1 (128 mocks : 28 asserts); `test_create_view` uses 10 moc |
| F-309 | frontend | frontend/src/modules/cosmic-queries/components/SkyViewPanel.tsx | ERROR-SILENT-CATCH | Silent catch for localStorage operations at L31, L38 — no logging or documented  |
| [RESOLVED-DUPLICATE:F-185] | arch | backend/modules/discovery_engine/router.py | LAYER-LOGIC-IN-ROUTER | `db.rollback()` called directly in router bulk POI creation loop at L320 — F-185 |

---

## Refuted (3)

- **F-293** [complexity] `generate_optimal_windows()` at 60 lines (asyncio orchestration via `asyncio.gat
- **F-307** [testquality] Mock:assert ratio 21.5:1 (43:2); high ratio but semantically justified for lifes
- **F-310** [frontend] Silent catch for Aladin version compatibility at L124, L132 (commented but no gr
