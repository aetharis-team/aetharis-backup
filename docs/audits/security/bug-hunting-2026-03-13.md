# Bug Hunting Audit Report -- 2026-03-13

## Executive Summary

- **Mode**: Pipeline complet (--no-browser)
- **Hunters**: 9/10 (browser skipped -- Chrome MCP non connecte)
- **Raw findings**: 46
- **After dedup**: 45
- **After verification**: STRONG CONFIRMED: 17, CONFIRMED: 25, REFUTED: 3
- **Actionable findings**: 42 (3 refuted excl.)

### Severity Breakdown (actionable)

| Severity | Count |
|----------|-------|
| HAUT | 3 |
| MOYEN | 10 |
| BAS | 29 |

### Key Findings (HAUT)

- **F-181** [correctness] Generic except dans scan POI loop sans rollback -- session corrompue -> data loss
- **F-182** [correctness] VizieR down -> mock data silencieux retourne (seed=42) -- faux POIs/anomalies sans indication
- **F-183** [arch] Import direct cross-module : discovery_engine/router -> cosmic_queries/AnomalyService sans passer par shared/core

### Key Findings (MOYEN)

- **F-184** [correctness] `validate_expression` sans timeout ni thread -- expression crafted bloque l'event loop. Admin-only attenue.
- **F-185** [correctness] Batch POI import : except Exception sans rollback -- session corrompue pour items restants
- **F-186** [endpoint] `/pois/batch` accepte rule_id UUID sans verifier la propriete -- POI attachable a la regle d'un autre user
- **F-187** [owasp] secret_key par defaut sans warning en staging/test -- validator uniquement sur production
- **F-188** [owasp] Rate limit utilise IP TCP directe -- en prod Docker, tous les clients partagent un bucket
- **F-189** [owasp] Aucun lockout par compte -- rate limit IP uniquement (5/min), contournable par rotation IP
- **F-190** [arch] Router execute SQLAlchemy direct (select/add/commit/delete) sans couche service
- **F-191** [arch] Router effectue calculs orbitaux sgp4/propagation en appelant shared/ directement
- **F-192** [arch] 12 imports distincts dans le router (sgp4 + backend.core x2 + backend.modules x3 + backend.shared x5)
- **F-193** [dep] 9 packages desynchronises entre requirements-ci.txt et le venv -- CI peut passer avec versions differentes de prod

## Detailed Findings

### HAUT (Action Required)

#### F-181 -- EXCEPT-TOO-BROAD
- **Severity**: HAUT | **Tier**: Action Required | **Classe**: correctness
- **File**: backend/modules/discovery_engine/router.py:250
- **Description**: Generic except dans scan POI loop sans rollback -- session corrompue -> data loss
- **Evidence**: `except Exception: logger.error(...)` sans rollback vs IntegrityError handler l.248 qui a le rollback
- **Suggested fix**: `await db.rollback()` dans except Exception l.250
- **Skeptic**: CONFIRMED | **Final**: STRONG CONFIRMED

#### F-182 -- EXCEPT-TOO-BROAD
- **Severity**: HAUT | **Tier**: Action Required | **Classe**: correctness
- **File**: backend/shared/data_sources/vizier.py:177-178
- **Description**: VizieR down -> mock data silencieux retourne (seed=42) -- faux POIs/anomalies sans indication
- **Evidence**: `return _generate_mock_data(catalog, ra, dec, limit)` sans flag is_mock
- **Suggested fix**: Lever `ServiceUnavailableError` ou ajouter `is_mock` flag
- **Skeptic**: CONFIRMED | **Final**: STRONG CONFIRMED

#### F-183 -- LAYER-CROSS-MODULE
- **Severity**: HAUT | **Tier**: Action Required | **Classe**: arch
- **File**: backend/modules/discovery_engine/router.py:167
- **Description**: Import direct cross-module : discovery_engine/router -> cosmic_queries/AnomalyService sans passer par shared/core
- **Evidence**: `from backend.modules.cosmic_queries.anomaly_service import AnomalyService` (lazy import scan_region)
- **Suggested fix**: Deplacer AnomalyService dans backend/shared/ ou exposer via core/
- **Skeptic**: CONFIRMED | **Final**: STRONG CONFIRMED

### MOYEN (Recommended)

#### F-184 -- EXT-NO-TIMEOUT
- **Severity**: MOYEN | **Classe**: correctness
- **File**: backend/shared/formula_engine.py:92
- **Description**: `validate_expression` sans timeout ni thread -- expression crafted bloque l'event loop. Admin-only attenue.
- **Suggested fix**: Meme pattern ThreadPoolExecutor + timeout 2s que `evaluate()`
- **Final**: STRONG CONFIRMED

#### F-185 -- EXCEPT-TOO-BROAD
- **Severity**: MOYEN | **Classe**: correctness
- **File**: backend/modules/discovery_engine/router.py:376
- **Description**: Batch POI import : except Exception sans rollback -- session corrompue pour items restants
- **Suggested fix**: `await db.rollback()` dans except Exception l.376
- **Final**: STRONG CONFIRMED

#### F-186 -- IDOR-RULE-REF
- **Severity**: MOYEN | **Classe**: endpoint
- **File**: backend/modules/discovery_engine/router.py:343-380
- **Description**: `/pois/batch` accepte rule_id UUID sans verifier la propriete -- POI attachable a la regle d'un autre user
- **Suggested fix**: Lookup DB : `rule.user_id == user.id` ou preset (user_id is None) ; 404 sinon
- **Final**: STRONG CONFIRMED

#### F-187 -- A02-HARDCODED-SECRET
- **Severity**: MOYEN | **Classe**: owasp
- **File**: backend/core/config.py:25
- **Description**: secret_key par defaut sans warning en staging/test -- validator uniquement sur production
- **Suggested fix**: logger.warning si `app_env != "development"` et cle est la valeur default
- **Final**: STRONG CONFIRMED

#### F-188 -- A04-RATE-LIMIT-PROXY-BYPASS
- **Severity**: MOYEN | **Classe**: owasp
- **File**: backend/core/middleware.py:225
- **Description**: Rate limit utilise IP TCP directe -- en prod Docker, tous les clients partagent un bucket
- **Suggested fix**: ProxyHeadersMiddleware uvicorn (trusted_hosts) ou get_remote_address slowapi
- **Final**: STRONG CONFIRMED

#### F-189 -- A07-NO-ACCOUNT-LOCKOUT
- **Severity**: MOYEN | **Classe**: owasp
- **File**: backend/api/v1/auth.py:93
- **Description**: Aucun lockout par compte -- rate limit IP uniquement (5/min), contournable par rotation IP
- **Suggested fix**: Compteur Redis par email + TTL ; lockout 5 min apres 10 echecs
- **Final**: STRONG CONFIRMED

#### F-190 -- LAYER-LOGIC-IN-ROUTER
- **Severity**: MOYEN | **Classe**: arch
- **File**: backend/modules/cosmic_queries/router.py:269-354
- **Description**: Router execute SQLAlchemy direct (select/add/commit/delete) sans couche service
- **Suggested fix**: Deplacer CRUD QueryHistory/SavedQuery dans cosmic_queries/service.py
- **Final**: STRONG CONFIRMED

#### F-191 -- LAYER-LOGIC-IN-ROUTER
- **Severity**: MOYEN | **Classe**: arch
- **File**: backend/modules/launch_risk/router.py:349-354
- **Description**: Router effectue calculs orbitaux sgp4/propagation en appelant shared/ directement
- **Suggested fix**: Encapsuler dans RiskService ou exposer via shared/orbital/propagator.py
- **Final**: STRONG CONFIRMED

#### F-192 -- COUPLING-HIGH-12
- **Severity**: MOYEN | **Classe**: arch
- **File**: backend/modules/launch_risk/router.py
- **Description**: 12 imports distincts dans le router (sgp4 + backend.core x2 + backend.modules x3 + backend.shared x5)
- **Suggested fix**: Deplacer logique sgp4/orbital dans RiskService (fixe F-191 en meme temps)
- **Final**: STRONG CONFIRMED

#### F-193 -- PINNING-requirements-ci
- **Severity**: MOYEN | **Classe**: dep
- **File**: requirements-ci.txt
- **Description**: 9 packages desynchronises entre requirements-ci.txt et le venv -- CI peut passer avec versions differentes de prod
- **Suggested fix**: `.venv/bin/pip freeze > requirements-ci.txt` + nettoyer stubs stales (F-201/F-204)
- **Final**: CONFIRMED

### BAS (Minor) -- 29 findings

- **F-194** [owasp] `backend/core/schemas.py:13` -- min_length=8 en dessous des recommandations NIST SP800-63B
- **F-195** [owasp] `backend/api/v1/auth.py:93` -- Echecs login sans log audit par email
- **F-196** [owasp] `backend/core/middleware.py:35` -- X-Request-ID fourni client sans sanitisation -- injection multi-ligne en mode de
- **F-197** [endpoint] `backend/api/v1/debug.py` -- message/url/stack/type interpoles sans troncature dans les logs
- **F-198** [endpoint] `backend/api/v1/admin.py` -- source=* dans /cache/clear/{source} efface tout le cache (admin-only)
- **F-199** [arch] `backend/modules/discovery_engine/` -- Pas de service.py standard -- deviation non documentee
- **F-200** [arch] `frontend/src/modules/cosmic-queries/components/SkyViewPanel.tsx:137` -- Inline style rotation evitable avec Tailwind
- **F-201** [dep] `requirements-ci.txt` -- openai==2.21.0 absent du venv et du code
- **F-202** [dep] `requirements-ci.txt` -- passlib==1.7.4 + types-passlib non utilises
- **F-203** [dep] `requirements-ci.txt` -- types-PyJWT==1.7.1 explicitement retire de pyproject.toml
- **F-204** [dep] `requirements-ci.txt` -- 6 entrees stales absentes du venv (types-cryptography, types-pyasn1, pyasn1, rsa
- **F-205** [deadcode] `frontend/src/core/i18n/i18n.ts` -- Unused export 'default' (l.27)
- **F-209** [deadcode] `frontend/src/core/admin/api.ts` -- Unused export 'useClearCache' (l.128)
- **F-210** [deadcode] `frontend/src/modules/discovery-engine/api.ts` -- Unused export 'usePOI' (l.49)
- **F-211** [deadcode] `frontend/src/modules/discovery-engine/api.ts` -- Unused export 'useDeletePOI' (l.141)
- **F-212** [deadcode] `frontend/src/api/formulas.ts` -- Unused export 'previewFormula' (l.99)
- **F-213** [deadcode] `frontend/src/api/formulas.ts` -- Unused type 'FormulaListResponse' (l.22)
- **F-214** [deadcode] `frontend/src/api/formulas.ts` -- Unused type 'UserFormulaOverrideResponse' (l.29)
- **F-215** [deadcode] `frontend/src/api/formulas.ts` -- Unused type 'FormulaPreviewResponse' (l.38)
- **F-216** [deadcode] `frontend/src/api/formulas.ts` -- Unused type 'FormulaVersionResponse' (l.44)
- **F-217** [deadcode] `frontend/src/api/formulas.ts` -- Unused type 'FormulaVersionListResponse' (l.56)
- **F-218** [deadcode] `frontend/src/api/hooks/useAdminFormulas.ts` -- Unused export 'adminFormulaKeys' (l.10)
- **F-219** [deadcode] `frontend/src/shared/components/index.ts` -- Unused export 'ParameterSlider' (l.8)
- **F-220** [deadcode] `frontend/src/shared/types/api.ts` -- Unused type 'LoginRequest' (l.17)
- **F-221** [deadcode] `frontend/src/shared/types/api.ts` -- Unused type 'RegisterRequest' (l.22)
- **F-222** [deadcode] `frontend/src/shared/types/api.ts` -- Unused type 'ApiError' (l.29)
- **F-223** [deadcode] `frontend/src/modules/cosmic-queries/types.ts` -- Unused type 'SkyViewState' (l.140)
- **F-224** [deadcode] `frontend/src/modules/cosmic-queries/hooks/useAladinViewer.ts` -- Unused type 'AladinStatus' (l.5)
- **F-225** [deadcode] `frontend/src/modules/discovery-engine/types.ts` -- Unused type 'BatchPOIItem' (l.38)

### REFUTED -- 3 findings

- **F-206** [deadcode] Unused export 'createTestQueryClient' (l.80) -- *false positive*
- **F-207** [deadcode] Unused export 'waitFor' (l.81) -- *false positive*
- **F-208** [deadcode] Unused export 'within' (l.81) -- *false positive*

## Coverage

- Hunters: 9/10 (browser skipped)
- Backend: dep, owasp, endpoint, correctness, typesafety, complexity, arch
- Frontend: frontend, deadcode
- Browser: SKIPPED
