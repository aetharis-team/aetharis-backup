# Findings Backlog
> Mis a jour par /bug-pipeline. Last scan: 2026-03-18 run2 (full pipeline --no-browser -- 66 raw, 44 deduped, 43 confirmed, 1 refuted, 81 fixed). Previous: 2026-03-18 run1 (full --no-browser -- 56 raw, 39 deduped, 36 confirmed, 4 refuted, 2 fixed). Last-Scan-Commit: fix/bug-pipeline-2026-03-18-run2

## Open
| ID | Severity | Source | Summary | File | GitHub Issue | Added | Status |
|----|----------|--------|---------|------|-------------|-------|--------|
| F-023 | BAS | dep | React 19 migration (bloque par resium) | frontend/package.json | #3 | 2026-02-15 | defer |
| F-333 | MOYEN | complexity | rules_service.py 517 lines monolithic | backend/modules/discovery_engine/rules_service.py | - | 2026-03-17 | backlog-refactor |
| F-334 | MOYEN | complexity | poi_service.py 474 lines | backend/modules/discovery_engine/poi_service.py | - | 2026-03-17 | backlog-refactor |
| F-348 | BAS | testquality | Test sans assertion explicite | backend/tests/unit/modules/discovery_engine/test_models.py | #221 | 2026-03-17 | backlog |
| F-358 | HAUT | correctness | SpaceTrackClient sans async with -- fuite TCP | backend/modules/launch_risk/orbital_data.py | #188 | 2026-03-18 | fixed |
| F-361 | MOYEN | correctness | Erreurs fetch categories celestrak loguees DEBUG | backend/shared/data_sources/celestrak.py | #192 | 2026-03-18 | backlog |
| F-365 | BAS | owasp | Log injection client error newlines | backend/api/v1/debug.py | #207 | 2026-03-18 | backlog |
| F-376 | BAS | db | find_nearby_external sans index user_id | backend/modules/discovery_engine/poi_service.py | #215 | 2026-03-18 | backlog |
| F-378 | MOYEN | typesafety | TargetOrbit TS manque requires_equatorial | frontend/src/modules/launch-risk/types.ts | #198 | 2026-03-18 | backlog |
| F-389 | HAUT | frontend | CesiumGlobe entity mutation dans useEffect | frontend/src/modules/globe-3d/components/CesiumGlobe.tsx | #189 | 2026-03-18 | fixed |
| F-396 | BAS | endpoint | FormulaVersionResponse changed_by leaks admin UUID to any user | backend/api/v1/formula_schemas.py | - | 2026-03-18 | backlog |
| F-397 | INFO | endpoint | UserFormulaOverrideResponse user_id redundant | backend/modules/formulas/schemas.py | #461 | 2026-03-18 | fixed |
| F-412 | BAS | complexity | formula_seed.py 574 lines -- inline formula defs | backend/shared/formula_seed.py | - | 2026-03-18 | backlog-refactor |
| F-419 | MOYEN | frontend | test-utils.tsx non-component export breaks HMR | frontend/src/test/test-utils.tsx | - | 2026-03-18 | backlog |
| F-420 | BAS | frontend | ESLint not enforced in CI/CD pipeline | frontend | - | 2026-03-18 | backlog |


## Resolved
|----|---------|-----------|-------------|----------|
| F-324 | assess_risk builds orbit_details inline in router | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-325 | tle_by_category calls fetch_tle directly | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-326 | spacetrack endpoints instantiate client in router | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-327 | batch_create_pois business logic in router | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-328 | get_stats inline aggregation in handler | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-329 | 12 imports in launch_risk/service.py | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-331 | 879 lines, 21+ methods monolithic RiskService | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-332 | vizier.py 701 lines, 11 near-identical wrappers | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-335 | _cached_query 3-4 nesting levels | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-336 | _check_threshold_recommendations 4 if-blocks | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-337 | generate_optimal_windows 3-4 nesting | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-313 | LIKE wildcards unescaped in user search | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-314 | Silent except in CZML altitude filter | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-315 | Login timing side-channel | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-318 | cancel-deletion missing rate limit | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-319 | job_id sans validation format | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-320 | Path params sans max_length | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-330 | 23/24 deps sans upper bound | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-338 | get_assessment 2 normalization blocks similaires | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-339 | crossmatch_catalogs 3-level nesting | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-340 | generate_trajectory_points 4-level nesting | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-343 | useSystemStatus.ts export non utilise | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-344 | usePOI export mort | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-345 | useDeletePOI export mort | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-346 | ParameterSlider barrel export inutilise | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-347 | AladinStatus type jamais importe | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-349 | Mock:assert ratio 8.0 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-350 | Mock:assert ratio 21.5 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-355 | DiagramTab non-component export | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-322 | as unknown sans justification | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-359 | launch_datetime.hour timezone user vs seuils UTC | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-360 | Redis lifespan jamais ferme -- fuite pool | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-362 | Cache VizieR toujours ra=0.0 dec=0.0 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-363 | except Exception return None sans logging | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-364 | secret_key default staging WARNING sans raise | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-366 | Rate limiting in-memory staging multi-worker | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-367 | Email PII logue en clair doublon register | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-368 | GET /query/multi catalogs sans validation | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-369 | 3 endpoints LLM sans rate limit dedie | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-370 | GET /pois status non contraint POIStatus | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-371 | GET /history limit sans ge=1 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-372 | assessment_id sans validation format | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-373 | ScanRequest.target sans max_length | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-374 | health/ready expose details env non-prod | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-375 | Index partiel migration 010 absent tests DB | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-377 | type: ignore sans justification llm/client.py | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-379 | toggle_rule logique metier dans router | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-380 | orbital_data calculs inline dans router | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-381 | Dependance circulaire rule_evaluator <-> rules_service | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-382 | useHRReferenceData fetch() direct asset statique | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-383 | RiskService import 3 fonctions privees | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-384 | types-cffi stubs incompatibles cffi 2.0.0 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-385 | python-multipart inutilise | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-386 | PyJWT + fakeredis desynchronises CI/venv | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-387 | _detect_repetition jamais appelee | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-390 | Globe3D object_type filter broken -- all satellites hardcode | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-391 | No circuit breaker on SpaceTrack/Celestrak/VizieR -- full re | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-392 | refresh_token_expire_days config dead -- TTL always 7 days | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-393 | Default database_url plaintext credentials sans production v | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-394 | Successful login no audit log -- blind spot monitoring | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-395 | cookie_secure validator only fires for production -- staging | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-398 | Missing composite index lr_risk_assessments (user_id, create | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-399 | TierEnforcementMiddleware.dispatch CC=16 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-400 | Globe3DService.generate_czml CC=16 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-401 | AnomalyService.analyze_crossmatch_data CC=15 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-402 | LLMClient.chat_completion CC=14 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-403 | SimbadCatalogSource.query_region CC=14 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-404 | calculate_collision_probability CC=14 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-405 | RuleEvaluator._eval_comparison CC=13 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-406 | SimbadCatalogSource._parse_row CC=12 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-407 | calculate_orbital_density CC=12 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-408 | SpaceTrackClient.fetch_comprehensive_catalog CC=11 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-409 | VSXCatalogSource._parse_table CC=11 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-410 | lifespan context manager CC=11 | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-411 | risk_calculator.py 614 lines -- split opportunity | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-413 | globe_3d/service.py 456 lines -- 4 logical domains | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-414 | anomaly_service.py 433 lines | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-415 | cosmic_queries/service.py 431 lines | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-416 | ReportAnalysisPage i18n hardcoded English strings | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-417 | ReportDataPage i18n hardcoded English strings | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-418 | CesiumGlobe.tsx non-component export breaks HMR | bug-pipeline 2026-03-18 | - | 2026-03-18 |
| F-358 | SpaceTrackClient sans async with -- fuite TCP | bug-pipeline 2026-03-18 | test:test_spacetrack_objects_closes_client | 2026-03-18 |
| F-389 | CesiumGlobe entity mutation dans useEffect | bug-pipeline 2026-03-18 | test:test_regression_F389_update_entity_visibility | 2026-03-18 |
| F-316 | X-API-Key bypasses TierEnforcementMiddleware | bug-pipeline 2026-03-17 | test_regression_F316_* (5 tests) | 2026-03-17 |
| F-323 | HighRiskObject TS type missing backend fields | bug-pipeline 2026-03-17 | tsc build | 2026-03-17 |
| F-351 | RadiusDisplay useMemo recreated each render | bug-pipeline 2026-03-17 | vitest | 2026-03-17 |
| F-354 | AnomaliesTab handleDetect stale closure | bug-pipeline 2026-03-17 | test_regression_F354_* | 2026-03-17 |
| F-310 | LLM client factory silently swallows exceptions | bug-pipeline 2026-03-17 | test_regression_F310_* | 2026-03-17 |
| F-311 | SpaceTrack fetch_all_objects 540s sequential | bug-pipeline 2026-03-17 | - | 2026-03-17 |
| F-312 | Formula engine variable exponent bypass | bug-pipeline 2026-03-17 | - | 2026-03-17 |
| F-352 | CrossmatchOptions constants break fast refresh | bug-pipeline 2026-03-17 | vitest | 2026-03-17 |
| F-356 | ResultsTab ?? [] unstable array reference | bug-pipeline 2026-03-17 | vitest | 2026-03-17 |
| F-357 | CesiumGlobe entity mutation via as never | bug-pipeline 2026-03-17 | vitest | 2026-03-17 |
| F-268 | Return typed AssessmentHistoryResponse instead of raw dict | refactoring 2026-03-16 | - | 2026-03-16 |
| F-269 | Return typed AssessmentDetailResponse instead of raw dict | refactoring 2026-03-16 | - | 2026-03-16 |
| F-282 | Extract _build_anomaly_service factory in cosmic_queries router | refactoring 2026-03-16 | - | 2026-03-16 |
| F-284 | By design: fetch() correct for static assets, apiClient adds /api/v1/ prefix | won't fix 2026-03-16 | - | 2026-03-16 |
| F-290 | Split ReportDocument into reportStyles + ReportDataPage + ReportAnalysisPage | refactoring 2026-03-16 | - | 2026-03-16 |
| F-291 | Extract CrossmatchOptions component from SearchTab | refactoring 2026-03-16 | - | 2026-03-16 |
| F-292 | Split _evaluate_condition into _eval_null_check/_eval_comparison/_eval_equality/_eval_range | refactoring 2026-03-16 | - | 2026-03-16 |
| F-294 | Extract usePanelResize hook from SkyViewPanel | refactoring 2026-03-16 | - | 2026-03-16 |
| F-306 | Mock fixtures in conftest + enriched assertions, mock:assert ratio reduced | refactoring 2026-03-16 | - | 2026-03-16 |
| F-260 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-261 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-262 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-266 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-267 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-263 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-264 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-265 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-270 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-272 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-273 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-274 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-275 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-276 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-277 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-278 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-279 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-280 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-281 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-283 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-285 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-286 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-287 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-288 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-289 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-295 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-296 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-297 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-308 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-271 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-298 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-299 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-300 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-301 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-302 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-303 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-304 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-305 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-309 | (fixed by bug-pipeline) | bug-pipeline 2026-03-16 | - | 2026-03-16 |
| F-253 | interpret_poi LLM orchestration in router | DiscoveryService.interpret_poi() | - | 2026-03-15 |
| F-199 | Pas de service.py standard (discovery_engine) | service.py cree avec DiscoveryService | - | 2026-03-15 |
| F-255 | Router coupling launch_risk (12 imports, inline SGP4) | Orbital logic moved to RiskService | - | 2026-03-15 |
| F-191 | Router calculs orbitaux inline | RiskService.get_satellite_position() | - | 2026-03-15 |
| F-192 | 12 imports distincts router launch_risk | sgp4/orbital imports moved to service | - | 2026-03-15 |
| F-190 | Router SQLAlchemy direct cosmic_queries | 7 CRUD methods added to CatalogService | - | 2026-03-15 |
| F-189 | Account lockout manquant | Per-account Redis lockout (5 attempts, 15min TTL) | - | 2026-03-15 |
| F-139 | UniqueConstraint NULL preset rules | ALREADY_FIXED: migration 010 partial index | - | 2026-03-15 |
| F-140 | Cache cannot store None value | _MISSING sentinel in get_or_set | - | 2026-03-15 |
| F-231 | [DISPUTED] anomaly silent swallow warnings | exc_info=True for debuggability (design intentional) | - | 2026-03-15 |
| F-132 | 8 updates mineures frontend | npm update (20 packages) | - | 2026-03-15 |
| F-133 | Updates patch/minor backend | requirements-ci.txt regenerated | - | 2026-03-15 |
| F-159 | console.debug DEV guard | ALREADY_FIXED: guards already present | - | 2026-03-15 |
| ISSUE-92 | Missing QA test accounts (inactive, pending deletion) | scripts/seed-qa.py idempotent (5 comptes) + credentials chrome-qa | #92 | 2026-03-14 |
| ISSUE-88 | No redirect when already authenticated on /login | checkSession() au mount Login.tsx + return null pendant isInitializing | #88 | 2026-03-14 |
| ISSUE-109 | Tags regles non implementes | Tag input Enter/comma dans RuleForm, backend deja OK | #109 | 2026-03-14 |
| ISSUE-108 | Stats sans compteurs dedies | New/Reviewed/High-priority cards + backend high_priority | #108 | 2026-03-14 |
| ISSUE-107 | Regles sans expand/collapse | Local expanded state dans RuleCard | #107 | 2026-03-14 |
| ISSUE-106 | Modal details POI absente | POIDetailModal (anomalies, JSON, LLM, matches) | #106 | 2026-03-14 |
| ISSUE-105 | Tri des POIs absent | order_by/descending expose dans router + sort UI | #105 | 2026-03-14 |
| ISSUE-104 | Edition regles absente | PUT /rules/{id} + RuleForm initialValues + edit modal | #104 | 2026-03-14 |
| ISSUE-86 | POI Interpret non affiche | useInterpretPOI cache invalidation (queryKey pois) | #86 | 2026-03-14 |
| ISSUE-84/85/87 | Scan API 500 | Numpy sanitization + evaluate_dataframe guard + anomaly degradation | #84,#85,#87 | 2026-03-14 |
| ISSUE-103 | Donnees inutilisees (result_summary, LLM provider/model) | result_summary wired to save_query_history + LLM status display | #103 | 2026-03-14 |
| ISSUE-102 | Metadata catalogues fetchees non affichees | CatalogSelector renders bands, wavelength, coverage | #102 | 2026-03-14 |
| ISSUE-101 | Historique queries incomplet | Search, pagination, delete, rename + 2 backend endpoints | #101 | 2026-03-14 |
| ISSUE-100 | Aladin viewer appauvri | 5 surveys, 5 projections, coordinate grid toggle | #100 | 2026-03-14 |
| ISSUE-99 | Rayon recherche input au lieu de slider | Log-scale slider + unit display (arcsec/arcmin/deg) | #99 | 2026-03-14 |
| ISSUE-97 | Panel details source absent | SourceDetailPanel sidebar (coords, magnitudes, anomalies) | #97 | 2026-03-14 |
| ISSUE-95 | Reglages detection anomalies absents | Sigma slider (2-5) + 4 type toggles, backend already parametric | #95 | 2026-03-14 |
| ISSUE-94 | Selecteur limite sources absent | Slider 10-10000 replaces hardcoded 500 | #94 | 2026-03-14 |
| ISSUE-123 | object_count + WebGL messages non geres | object_count surfaced in UI + WebGL i18n | #123 | 2026-03-14 |
| ISSUE-122 | Filtres rapides via categories | Quick filter buttons ISS/GPS/Weather | #122 | 2026-03-14 |
| ISSUE-121 | Filtrage type objet (categorie vs type generique) | Object type filter Payload/Debris/Rocket Body + backend | #121 | 2026-03-14 |
| ISSUE-120 | Stats objets (total, par type) | Object count display from CZML response | #120 | 2026-03-14 |
| ISSUE-119 | Options affichage (orbites, labels, legende) | Show orbits/labels toggles + reset view | #119 | 2026-03-14 |
| ISSUE-118 | Recherche texte (nom/NORAD ID) | Search input with name/NORAD ID | #118 | 2026-03-14 |
| ISSUE-117 | Filtrage altitude (min/max) | Altitude presets LEO/MEO/GEO + backend filter | #117 | 2026-03-14 |
| ISSUE-116 | Limite max objets configurable | Max objects slider 100-5000 + backend truncation | #116 | 2026-03-14 |
| ISSUE-115 | Selection source donnees (Space-Track/Celestrak) | Data source selector UI (Celestrak default) | #115 | 2026-03-14 |
| ISSUE-91 | No error feedback on Load Category/Tracked failure | onError handlers + inline alert | #91 | 2026-03-14 |
| ISSUE-90 | Cesium entities not selectable for QA | Dev mode window.__cesiumViewer helper | #90 | 2026-03-14 |
| ISSUE-89 | Camera position not captured after interaction | rAF polling for viewer init in useEffect | #89 | 2026-03-14 |
| ISSUE-127 | Erreurs silencieuses Aladin + errorReporter | console.warn sur catch Aladin catalogs + errorReporter send | #127 | 2026-03-14 |
| ISSUE-126 | Panel status systeme reserve admin | GET /api/v1/status/summary public + StatusIndicator TopBar | #126 | 2026-03-14 |
| ISSUE-125 | Lien documentation API absent | BookOpen link sidebar (dev only) + i18n | #125 | 2026-03-14 |
| ISSUE-124 | Home page / landing page absente | HomePage 4 cartes modules + route / + nav Home | #124 | 2026-03-14 |
| ISSUE-81 | CesiumGlobe canvas covers viewport (missing relative) | `relative` class on container div | #81 | 2026-03-14 |
| ISSUE-70 | crypto.randomUUID crash on HTTP contexts | Polyfill generateId() via crypto.getRandomValues | #70 | 2026-03-14 |
| ISSUE-79 | Vizier health check timeout too low (10s, responds ~13s) | VIZIER_TIMEOUT=20s constant | #79 | 2026-03-14 |
| ISSUE-78 | SpaceTrack credentials missing in .env | Config .env rempli (pas de code change) | #78 | 2026-03-14 |
| ISSUE-69 | Scan HTTP 500 sans feedback UI | isError + alert inline ScanTab | #69 | 2026-03-14 |
| ISSUE-77 | Interpretation fails silently (success:false ignored) | onSuccess callback AnomaliesTab + POIsTab | #77 | 2026-03-14 |
| ISSUE-68 | Admin selects sans aria-label WCAG | aria-label sur role filter + per-row select | #68 | 2026-03-14 |
| F-229 | LLM client crash si LMS indisponible au startup | try/except guard dans lifespan | - | 2026-03-14 |
| F-230 | save_assessment() crash casse la reponse risk assessment | try/except guard, result toujours retourne | - | 2026-03-14 |
| F-232 | parse_tle_epoch datetime naive vs aware mix | UTC tzinfo dans constructeur datetime | - | 2026-03-14 |
| F-235 | BatchPOICreate.pois sans max_length (DoS) | max_length=100 | - | 2026-03-14 |
| F-254 | _datetime_to_jd/_teme_to_geodetic API privee utilisee cross-module | Renomme en API publique | - | 2026-03-14 |
| F-188 | RateLimitDep utilise IP TCP directe (bypass via proxy) | _get_client_ip X-Forwarded-For/X-Real-IP | - | 2026-03-14 |
| F-173 | Exponent regex incomplete (negatifs, parentheses) | Regex etendue `\(?(-?\d+)\)?` | - | 2026-03-14 |
| F-228 | in_memory_fallback_enabled=True en production | Conditionnel app_env != production | - | 2026-03-14 |
| F-234 | _flight_locks race sur premier acces | Pre-populated depuis _CATEGORY_MAP | - | 2026-03-14 |
| F-236 | /auth/delete-account sans rate limit | RateLimitDep 3/minute | - | 2026-03-14 |
| F-237 | /auth/export sans rate limit | RateLimitDep 3/minute | - | 2026-03-14 |
| F-227 | Swagger/ReDoc accessibles en production | docs_url=None, redoc_url=None si production | - | 2026-03-14 |
| F-238 | /health/ready expose details composants (DB/Redis) | Status-only en production | - | 2026-03-14 |
| F-233 | save_query_history race condition (count sans lock) | SELECT FOR UPDATE sur rows actives | - | 2026-03-14 |
| F-183 | Import cross-module discovery_engine -> cosmic_queries | anomaly_service deplace dans shared/ | - | 2026-03-14 |
| F-251 | anomaly_service.py orphelin dans cosmic_queries | Re-export shim backward-compat | - | 2026-03-14 |
| F-239 | type:ignore sans justification (correlation.py) | Commentaires justificatifs | - | 2026-03-14 |
| F-240 | type:ignore sans justification (usage.py, cache.py) | Commentaires justificatifs | - | 2026-03-14 |
| F-241 | type:ignore sans justification (middleware.py, llm/client.py) | Commentaires justificatifs | - | 2026-03-14 |
| F-226 | npm audit flatted CVE | npm audit fix | - | 2026-03-14 |
| ISSUE-42b | WCAG AA contrast text-text-tertiary | Token #484f58 -> #8c96a0 (ratio >= 4.5:1) | #42 | 2026-03-14 |
| F-258 | Checkbox newsletter settings sans aria-label | aria-label="Subscribe to newsletter" | - | 2026-03-14 |
| F-259 | Checkbox discovery-engine sans aria-label | aria-label="Enable rule" | - | 2026-03-14 |
| F-200 | Inline style rotation SkyViewPanel | Tailwind rotate-90/rotate-0 | - | 2026-03-14 |
| F-256 | Hardcoded English strings CesiumGlobe | TODO:i18n comments | - | 2026-03-14 |
| F-181 | await db.rollback() dans generic except scan_region | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-185 | await db.rollback() dans generic except batch_create_pois | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-186 | IDOR check: verif ownership rule_id avant creation POI | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-187 | Warning logger si secret_key default en env non-dev | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-193 | Regeneration requirements-ci.txt depuis venv (9 stales suppr | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-194 | min_length=12 password (NIST SP800-63B) | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-195 | Audit log login_failed avec email | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-196 | Sanitisation X-Request-ID (control chars + max 64) | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-197 | Field(max_length) sur ClientError (message, stack, url, type | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-198 | Allowlist sources valides pour cache clear | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-201 | openai supprime de requirements-ci.txt | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-202 | passlib+types-passlib supprimes de requirements-ci.txt | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-203 | types-PyJWT supprime de requirements-ci.txt | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-204 | types-cryptography+pyasn1+rsa+distro+jiter supprimes | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-220 | Dead type LoginRequest supprime de api.ts | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-221 | Dead type RegisterRequest supprime de api.ts | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-222 | Dead type ApiError supprime de api.ts | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-223 | Dead type SkyViewState supprime de cosmic-queries/types.ts | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-225 | Dead type BatchPOIItem supprime de discovery-engine/types.ts | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-182 | Deja corrige: ServiceUnavailableError quand VizieR down + pa | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-184 | Deja corrige: ThreadPoolExecutor + timeout dans validate_exp | Pipeline fix 2026-03-13 | - | 2026-03-13 |
| F-180 | scan_region error leak dans detail HTTP | Message statique "Invalid scan data" + logger.warning | - | 2026-03-10 |
| F-179 | LLM exception leak dans interpret_poi | Message generique "Interpretation failed" + logger.warning | - | 2026-03-10 |
| F-178 | Preset toggle bypass (non-admin peut toggler presets globaux) | Guard admin role pour regles preset (user_id=None) | - | 2026-03-10 |
| F-177 | consent=true default dans register() auth.ts | Parametre consent obligatoire (TypeScript + runtime) | - | 2026-03-10 |
| F-176 | Bcrypt truncation + no max_length password schemas | Field(max_length=72) sur RegisterRequest et LoginRequest | - | 2026-03-10 |
| F-175 | Info leak str(exc) dans revert_formula | Message statique "Target version not found" | - | 2026-03-10 |
| F-174 | dict[str, Any] injection FormulaPreviewRequest.variables | Restreint a dict[str, float \| int] | - | 2026-03-10 |
| F-173 | DoS exposant 2**9999999 formula_engine | Exponent guard (max 1000) + ThreadPoolExecutor timeout (2s) | - | 2026-03-10 |
| F-172 | React crash sur 422 - objet Pydantic rendu en JSX | extractErrorMessage() normalise detail Array en string | #64 | 2026-03-10 |
| F-171 | /login admin retourne 422 au lieu de 401 | LoginRequest.email str (pas EmailStr) -- lookup seulement | #65 | 2026-03-10 |
| F-118 | jsdom 25->28 (3 majors en retard) | jsdom 28.1.0, vitest 4 peer dep satisfait, 474 tests ok | - | 2026-03-10 |
| F-112 | Tests SQLite au lieu de PostgreSQL | testcontainers PG + NullPool + truncate-at-setup + FK fixtures + remove anyio marks. 1508 tests passing | #11 | 2026-03-10 |
| F-106 | Dead code : FORMULAS dicts test-only | FORMULAS dicts supprimes, tests migres vers SEED_FORMULAS | #6 | 2026-03-10 |
| F-117 | ESLint 9.39.2 CVE chain (minimatch+ajv ReDoS) | FAUX POSITIF -- npm audit 0 vuln, CVEs patchees dans 3.1.5/6.14.0 | - | 2026-03-10 |
| F-113 | Header findings-backlog.md desynchronise | Header corrige | #12 | 2026-03-10 |
| F-111 | 10 fichiers audit bug-hunting a consolider | bug-hunting-summary-v1.md cree | #10 | 2026-03-10 |
| F-110 | Modifs locales non commitees docker-compose + vite.config | git status clean, aucune modif locale | - | 2026-03-10 |
| F-109 | Vestiges disque : egg-info, dist, .gitkeep | egg-info et dist supprimes | #9 | 2026-03-10 |
| F-108 | Import inconsistant FormulaDefinition | Import corrige | #8 | 2026-03-10 |
| F-107 | Dead code : composant FormulaPreview | FormulaPreview.tsx supprime | #7 | 2026-03-10 |
| F-105 | Dead code : stubs formula engine Phase 4 | ParameterSpec/EnrichedFormulaDefinition/evaluate_formula supprimes | #6 | 2026-03-10 |
| F-104 | Dead code : ModuleRegistry.list_modules() | Methode supprimee | #5 | 2026-03-10 |
| F-103 | Dead code : UsageTracker.check_quota() | Methode supprimee | #5 | 2026-03-10 |
| F-102 | Dead code : ApiKeyCreate + ApiKeyResponse | Schemas supprimes | #4 | 2026-03-10 |
| F-101 | Dead code : TokenResponse legacy | Schema supprime | #4 | 2026-03-10 |
| ISSUE-17 | consented_at/role/is_active ORM mismatch | Mapped[datetime\|None] + server_default | #17 | 2026-03-09 |
| ISSUE-18 | FK rule_id sans ondelete CASCADE | ondelete=CASCADE + migration 010 + lazy=select | #18 | 2026-03-09 |
| ISSUE-19 | Session dirty apres IntegrityError + race _ensure_rule_in_db | rollback + optimistic insert fallback SELECT | #19 | 2026-03-09 |
| ISSUE-20 | Savepoint batch IntegrityError-only + index ra/dec manquant | except SQLAlchemyError + migration 011 | #20 | 2026-03-09 |
| ISSUE-21 | Formula.versions lazy=select (MissingGreenlet async) | lazy=selectin sur Formula.versions | #21 | 2026-03-09 |
| ISSUE-22 | Export GDPR incomplet (UserFormulaOverride manquant) | UserFormulaOverride dans export_user_data() | #22 | 2026-03-09 |
| ISSUE-23 | pool_pre_ping manquant + pool size hardcode | pool_pre_ping=True + pool_recycle + Settings | #23 | 2026-03-09 |
| ISSUE-24 | Race Globe3D + pagination manquante + scheduler | IntegrityError guard + limit/offset + async with | #24 | 2026-03-09 |
| ISSUE-25 | Discovery Engine scan 500 | Guard ValueError/TypeError -> HTTPException 422 | #25 | 2026-03-09 |
| ISSUE-26 | CesiumWidget crash WebGL boucle infinie | isWebGLAvailable() guard + fallback statique | #26 | 2026-03-09 |
| ISSUE-27 | auth/refresh 401 boucle SPA | sessionHandler.onExpired() -> redirect /login | #27 | 2026-03-09 |
| ISSUE-28 | Logs console dupliques (intercepteurs accumules) | setupDone flag dans initApiInterceptor | #28 | 2026-03-09 |
| ISSUE-29 | Error reporter 401 (fetch sans auth) | apiClient.post au lieu de fetch() | #29 | 2026-03-09 |
| ISSUE-32 | AladinViewer echec silencieux si WebGL2 absent | Detection WebGL2 + fallback message | #32 | 2026-03-09 |
| ISSUE-34 | SpaceTrack HTTP 401 interprete comme defaillant | Guard credentials vides -> statut non_configure | #34 | 2026-03-09 |
| ISSUE-35 | Bouton Interpreter inactif sans feedback | title tooltip si LLM indisponible | #35 | 2026-03-09 |
| ISSUE-37 | Badge "unknown" brut dans DensityAnalysisCard | Guard + masquer badge si unknown/null | #37 | 2026-03-09 |
| ISSUE-41 | AladinViewer crash aladin.off is not a function | aladin.on(event, null) + types corriges | #41 | 2026-03-09 |
| ISSUE-42 | WCAG AA contrast failures RulesTab/RuleCard | text-text-tertiary -> text-text-secondary | #42 | 2026-03-09 |
| ISSUE-43 | Settings profil non editable, pas de bouton save | Bouton sauvegarder newsletter + note read-only | #43 | 2026-03-09 |
| CQ-2 | [HAUT] Taux anomalie 200% (double multiplication) | Remove * 100 in AnomaliesTab (backend already returns %) | #30 | 2026-03-07 |
| CQ-4 | [HAUT] Historique vide apres recherche | Add save_query_history() calls in 3 query endpoints | #31 | 2026-03-07 |
| LR-3 | [HAUT] Densite orbitale tout a zero | data_available flag + unavailable UI state + router warning | #33 | 2026-03-07 |
| LR-1 | [BAS] Notation scientifique brute pour proba collision | round(...,8) backend + "< 0.001%" frontend format | #36 | 2026-03-07 |
| LR-4 | [BAS] Labels fenetres contradictoires | Remove contradictory risk_level badge, keep recommendation | #38 | 2026-03-07 |
| DE-2 | [BAS] Stats/regles inconsistants (0 vs 2 predefinies) | Add total + enabled fields to stats rules dict | #39 | 2026-03-07 |
| ADM-2 | [BAS] Usage tracking tout a zero | Wire UsageTracker to TierEnforcementMiddleware in create_app | #40 | 2026-03-07 |
| F-143 | [HAUT] Usage tracking key mismatch email vs UUID | user_id claim JWT + UUID keys middleware | - | 2026-03-07 |
| F-144 | [HAUT] check_satellite_visibility SGP4 error guard | Guard error dict in propagation result | - | 2026-03-07 |
| F-155 | [HAUT] rollup path traversal (GHSA-mw96-cpmx-2vgc) | npm audit fix rollup 4.59.0 | - | 2026-03-07 |
| F-167 | [HAUT] Redis decr rollback non protege | Atomic Lua script replaces incr-check-rollback | - | 2026-03-07 |
| F-145 | [MOYEN] check_and_increment non atomique race condition | Atomic Lua script replaces incr-check-rollback | - | 2026-03-07 |
| F-146 | [MOYEN] Scheduler commit masque exception originale | try/except around error-status commit | - | 2026-03-07 |
| F-147 | [MOYEN] scan_region POI IntegrityError sans rollback | db.rollback() after IntegrityError | - | 2026-03-07 |
| F-156 | [MOYEN] DOMPurify XSS bypass (GHSA-v2wj-7wpq-c8vv) | npm audit fix dompurify 3.3.2 | - | 2026-03-07 |
| F-157 | [MOYEN] pip CVE-2025-8869 symlink extraction | pip upgrade 26.0.1 | - | 2026-03-07 |
| F-158 | [MOYEN] pip CVE-2026-1703 path traversal wheels | pip upgrade 26.0.1 | - | 2026-03-07 |
| F-160 | [MOYEN] eslint-disable exhaustive-deps Aladin | useRef captures replace eslint-disable | - | 2026-03-07 |
| F-168 | [MOYEN] Logout sans JTI blacklist refresh token | Logout blacklists JTI in Redis + test | - | 2026-03-07 |
| F-169 | [MOYEN] GDPR purge email/UUID mismatch Art.17 | _cleanup_redis accepts email param, scans both patterns | - | 2026-03-07 |
| F-148 | [BAS] GET /auth/export sans response_model | Added response_model to route | - | 2026-03-07 |
| F-149 | [BAS] GET /sites/{name} sans response_model | Added response_model to route | - | 2026-03-07 |
| F-150 | [BAS] GET /orbits/{name} sans response_model | Added response_model to route | - | 2026-03-07 |
| F-151 | [BAS] GET /tle/categories sans response_model | Added response_model to route | - | 2026-03-07 |
| F-152 | [BAS] GET /tle/{category} sans response_model | Added response_model to route | - | 2026-03-07 |
| F-153 | [BAS] GET /spacetrack/status sans response_model | Added response_model to route | - | 2026-03-07 |
| F-154 | [BAS] GET /spacetrack/objects sans response_model | Added response_model to route | - | 2026-03-07 |
| F-161 | [BAS] Index i comme React key AnomaliesTab | Stable key anomaly.id or type-idx | - | 2026-03-07 |
| F-162 | [BAS] Index i comme React key RuleCard | Stable key condition-field-op-idx | - | 2026-03-07 |
| F-163 | [BAS] Index i comme React key WindowsTab | Stable key window.id or name-idx | - | 2026-03-07 |
| F-164 | [BAS] Index i comme React key ResultsTab warnings | Stable key warning-msg-idx | - | 2026-03-07 |
| F-165 | [BAS] Index i comme React key ResultsTab recommendations | Stable key rec-msg-idx | - | 2026-03-07 |
| F-166 | [BAS] import * dans test UsersTab | Named imports | - | 2026-03-07 |
| F-170 | [BAS] Acces cache._redis prive | raw_get/raw_setex public methods on RedisCache | - | 2026-03-07 |
| F-134 | [CRITIQUE] Race condition purge_user / cancel_deletion | Guard deletion_requested_at is None + test | - | 2026-03-07 |
| F-135 | [HAUT] Division by zero rms=0 via formula override | Guard if rms == 0: return None (2 sites) | - | 2026-03-07 |
| F-100 | [MOYEN] Collision prob sentinel 0.001 [REGRESSION] | Restore 1e-8 + update tests | - | 2026-03-07 |
| F-136 | [MOYEN] Empty conditions rule match-all | raise NotFoundError si preset absent | - | 2026-03-07 |
| F-137 | [MOYEN] batch_create_pois swallow exceptions | logger.error avec exc_info | - | 2026-03-07 |
| F-138 | [MOYEN] scan_region catch-all debug | except IntegrityError specifique | - | 2026-03-07 |
| F-141 | [BAS] SpaceTrack URL hardcoded | URL dans Settings, lue dans __init__ | - | 2026-03-07 |
| F-142 | [BAS] Celestrak URL hardcoded | URL dans Settings, lue a l'appel | - | 2026-03-07 |
| F-130 | [BAS] 5 POST routes sans response_model | response_model Pydantic sur 5 routes | - | 2026-03-07 |
| F-131 | [BAS] index as React key RuleForm | _id UUID stable + strip avant submit | - | 2026-03-07 |
| F-001 | Blind `Exception` assertion dans test_config | Remplace par `ValueError` | - | 2026-02-15 |
| F-002 | Import `uuid` inutilise | Supprime import | - | 2026-02-15 |
| F-003 | Variable de boucle `i` non utilisee | Renomme en `_` | - | 2026-02-15 |
| F-004 | Regex metachar dans `match=` | Raw string `r"..."` + `ValueError` | - | 2026-02-15 |
| F-005 | Retour booleen simplifiable | Inline condition SIM103 | - | 2026-02-15 |
| F-006 | Imports TYPE_CHECKING | noqa TC002/TC003 (runtime deps) | - | 2026-02-15 |
| F-007 | Imports non tries | ruff --fix I001 | - | 2026-02-15 |
| F-008 | Import tardif section RGPD | noqa E402 | - | 2026-02-15 |
| F-009 | API key `expires_at` non verifie | Ajout filtre `expires_at` dans `_resolve_api_key` | - | 2026-02-15 |
| F-010 | Audit logging admin absent | Ajout `logger.info("AUDIT: ...")` sur 3 actions admin | - | 2026-02-15 |
| F-011 | Limite taille request body absente | `limit_request_body` gunicorn + `max_length` Pydantic | - | 2026-02-15 |
| F-012 | JWT TTL trop long (30min) | Reduit `DEFAULT_ACCESS_EXPIRE` a 15min | - | 2026-02-15 |
| F-013 | LLM prompt input non sanitise | `html_escape` + limite 20 items sur dict details | - | 2026-02-15 |
| F-014 | `console.warn` sans garde DEV | Ajoute `import.meta.env.DEV` guard | - | 2026-02-15 |
| F-016 | POST /debug/client-errors retourne 503 | Ajout `swallow_errors=True` + `in_memory_fallback_enabled=True` sur SlowAPI Limiter | #22 [CLOSED] | 2026-02-16 |
| F-017 | Probabilite de succes 7450% | Ajout clamp `max(min(val, 100.0), 0.0)` apres calcul | #19 [CLOSED] | 2026-02-16 |
| F-018 | Resultats crossmatch perdus apres completion | Separe searchResults / crossmatchResults dans le state | #18 | 2026-02-16 |
| F-019 | React setState pendant render | Wrap state updates dans useEffect (SearchTab + NameResolver) | #17 [CLOSED] | 2026-02-16 |
| F-020 | Bouton Rechercher disabled pour RA=0, Dec=0 | Ajout flag `coordsTouched` au lieu de tester valeurs zero | #16 [CLOSED] | 2026-02-16 |
| F-021 | Densite orbitale "unknown" + labels non traduits | `"unknown"` -> `"low"` + i18n WindowsTab (EN/FR) | #20 [CLOSED] | 2026-02-16 |
| F-015 | Globe 3D crash (resium/React incompatibilite) | Downgrade resium 1.19.3 -> 1.18.4 (pin exact) | #21 [CLOSED] | 2026-02-16 |
| F-022 | CVE esbuild vitest/vite (dev-only) | Upgrade vitest 4 + vite 7 + react-router 7 (0 CVE) | #10 [CLOSED] | 2026-02-16 |
| F-024 | Regression F-021 : test_empty_objects echoue (low vs unknown) | Restore "unknown" dans le bloc `if not objects` | - | 2026-02-16 |
| F-025 | aladin-lite manquant dans package.json (6 tests frontend KO) | npm install aladin-lite@^3.6.5 | - | 2026-02-16 |
| F-027 | 6 boutons sidebar sans aria-label (a11y WCAG) | Ajout aria-label sur 4 modules + settings + admin | - | 2026-02-16 |
| F-028 | Bouton toggle mot de passe sans aria-label (Login + Register) | Ajout aria-label dynamique show/hide password (i18n EN/FR) | - | 2026-02-16 |
| F-029 | Label vide pour champ AD dans Discovery Engine | Ajout aria-label fallback sur inputs RA/Dec | - | 2026-02-16 |
| F-030 | 4 endpoints formulas (override) manquants dans coverage-matrix | Ajout des 4 routes dans coverage-matrix.md | - | 2026-02-16 |
| F-032 | i18n message "Invalid credentials" en anglais sur /login | Ajout traductions erreurs auth (EN/FR) + mapping i18n dans Login.tsx | - | 2026-02-16 |
| F-033 | Dead config access_token_expire_minutes | Suppression champ inutilise de Settings + tests | - | 2026-02-16 |
| F-026 | Globe 3D crash resium recentlyCreatedOwnerStacks | Downgrade resium 1.18.4 -> 1.18.3 (build React 18, purge cache Vite) | - | 2026-02-16 |
| F-031 | Placeholders RGPD non remplis (sous-traitants, DPO) | Remplacement crochets par texte professionnel (EN/FR) | - | 2026-02-16 |
| F-034 | Messages validation formulaire en anglais | Cles i18n dans Zod schemas + t() dans Login/Register | - | 2026-02-16 |
| F-035 | GET /formulas/my-overrides retourne 500 | Migration 009 non appliquee, table shared_user_formula_overrides manquante. Applique `alembic upgrade 009` | - | 2026-02-16 |
| F-036 | Pages /privacy et /terms sans lien retour vers /login | Ajout Link "Retour a la connexion" + i18n EN/FR | - | 2026-02-16 |
| F-086 | [CRITIQUE] scan_region traite DataFrame comme dict | `.to_dict(orient="records")` + fix mock test | - | 2026-02-18 |
| F-087 | [HAUT] Secret key sans validation longueur en prod | Ajout min_length=32 dans validate_secret_key | - | 2026-02-18 |
| F-088 | [HAUT] cookie_secure=False non bloque en prod | Ajout validate_cookie_secure model_validator | - | 2026-02-18 |
| F-089 | [HAUT] check_and_increment daily counter leak | Rollback isole daily/monthly avec try/except imbrique | #61 | 2026-02-18 |
| F-090 | [MOYEN] debug/client-errors sans auth | Ajout Depends(get_current_user) + import User | - | 2026-02-18 |
| F-091 | [MOYEN] formulas preview expose exc interne | Message generique + logger.warning | - | 2026-02-18 |
| F-092 | [MOYEN] TLE/SpaceTrack expose exc dans detail | Messages generiques fixes | - | 2026-02-18 |
| F-093 | [MOYEN] Gaia query expose exc dans detail | Message generique + logger.error | - | 2026-02-18 |
| F-094 | [MOYEN] log_level defaut DEBUG | Change defaut en INFO | - | 2026-02-18 |
| F-095 | [MOYEN] middleware except Exception fail-open | except PyJWTError specifique + warning | - | 2026-02-18 |
| F-096 | [MOYEN] admin str(exc) expose details internes | Messages fixes "not found" | - | 2026-02-18 |
| F-097 | [MOYEN] CORS defaut inclut localhost:3000 | Retire localhost:3000, garde :5173 seul | - | 2026-02-18 |
| F-098 | [MOYEN] RA wrap-around manquant find_nearby_external | Ajout or_() pour RA < 0 et RA > 360 | - | 2026-02-18 |
| F-099 | [MOYEN] Midnight wrap facteur temporel | Branche t_start > t_end avec or logic | - | 2026-02-18 |
| F-100 | [MOYEN] Collision prob defaut 0.001 trop eleve | Change en 1e-8 (sous seuil NASA) -- [REGRESSION 2026-03-07] rouvert | - | 2026-02-18 |
| F-114 | [HAUT] vsx.py retourne [] au lieu de None | return None au lieu de return [] | - | 2026-02-19 |
| F-115 | [HAUT] rules_service.py mauvaise cle dict anomaly | anom.get("anomaly_type") | - | 2026-02-19 |
| F-116 | [HAUT] CZML triples -> quads (time offset manquant) | Ajout time_offset dans cartographic array | - | 2026-02-19 |
| F-119 | [MOYEN] Refresh token sans JTI blacklist | JTI + Redis blacklist dans auth.py | - | 2026-02-19 |
| F-120 | [MOYEN] Middleware fail-open sur Exception | Fail-close (500) + except specifique | - | 2026-02-19 |
| F-121 | [MOYEN] expression_override sans admin check | Ajout role check admin | - | 2026-02-19 |
| F-122 | [MOYEN] type(Exception).__name__ mauvais type | type(exc).__name__ | - | 2026-02-19 |
| F-123 | [MOYEN] datetime naive dans czml.py | Garde tzinfo, strftime pour format | - | 2026-02-19 |
| F-124 | [MOYEN] int(hours_ahead) tronque fractions | math.ceil | - | 2026-02-19 |
| F-125 | [MOYEN] CORS credentials+wildcard | Credentials conditionnel | - | 2026-02-19 |
| F-126 | [BAS] Faux positif : typed exceptions, pas bare except | REJECTED - faux positif hunter | - | 2026-02-19 |
| F-127 | [BAS] Stats cache double-count stale fallback | self._misses -= 1 undo | - | 2026-02-19 |
| F-128 | [BAS] JD ignore microsecondes | Ajout microsecond/1e6 | - | 2026-02-19 |
| F-129 | [BAS] URLs hardcodees health (stable, comments) | Comments ajoutees | - | 2026-02-19 |
