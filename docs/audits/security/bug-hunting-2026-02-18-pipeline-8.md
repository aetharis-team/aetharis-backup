# Bug Hunting Report -- Pipeline 8
> Date: 2026-02-18 | Branche: fix/bugfix-batch-issues-45-78

## Resume Executif

Scan complet avec 6 hunters (dep, owasp, deadcode, endpoint, frontend, correctness).
Browser-hunter desactive (pas de pre-check services).
38 findings bruts apres dedup, 15 selectionnes pour fix (CRITIQUE + HAUT + MOYEN).

| Metrique | Valeur |
|----------|--------|
| Findings bruts | 39 |
| Apres dedup | 38 |
| Selectionnes (Gate 1) | 15 |
| Fixes appliques | 15/15 |
| Tests | 1471 passed, 0 failed |
| Fichiers modifies | 17 (10 source + 5 tests + 2 deps) |

## Findings Fixes

| F-ID | Sev | Fichier | Description | Fix |
|------|-----|---------|-------------|-----|
| F-086 | CRITIQUE | discovery_engine/router.py | DataFrame traite comme dict (.get au lieu de .to_dict) | `.to_dict(orient="records")` |
| F-087 | HAUT | core/config.py | Secret key sans min_length en prod | `min_length=32` validator |
| F-088 | HAUT | core/config.py | cookie_secure=False accepte en prod | `validate_cookie_secure` model_validator |
| F-089 | HAUT | core/usage.py | Counter leak INCR daily sans rollback si monthly fail | Try/except imbrique avec rollback |
| F-090 | MOYEN | api/v1/debug.py | Endpoint sans auth | `Depends(get_current_user)` |
| F-091 | MOYEN | api/v1/formulas.py | `f"Evaluation error: {exc}"` expose internals | Message generique + logger |
| F-092 | MOYEN | launch_risk/router.py | `f"Failed to fetch TLE: {exc}"` expose internals | Messages fixes |
| F-093 | MOYEN | discovery_engine/router.py | `f"Gaia query failed: {exc}"` expose internals | Message generique + logger |
| F-094 | MOYEN | core/config.py | log_level defaut DEBUG | Defaut INFO |
| F-095 | MOYEN | core/middleware.py | `except Exception` fail-open sur JWT | `except PyJWTError` specifique |
| F-096 | MOYEN | api/v1/admin.py | `str(exc)` expose details internes | Messages fixes |
| F-097 | MOYEN | core/config.py | CORS defaut localhost:3000 residuel | Retire, garde :5173 seul |
| F-098 | MOYEN | discovery_engine/poi_service.py | RA wrap 0/360 manquant | `or_()` pour bornes negatives/>360 |
| F-099 | MOYEN | launch_risk/service.py | Midnight wrap facteur temporel | Branche `t_start > t_end` |
| F-100 | MOYEN | launch_risk/service.py | Prob collision defaut 0.001 trop eleve | `1e-8` (sous seuil NASA) |

## Findings Skipped (BAS)

23 findings BAS non fixes (F-101 a F-123) :
- 9 frontend key={index} (cosmetic)
- 11 endpoint response_model manquants
- 3 hardcoded URL (public APIs)

## Categories

| Categorie | Count |
|-----------|-------|
| Information Disclosure (exc leak) | 5 |
| Security Config (prod validators) | 4 |
| Logic / Correctness | 3 |
| Access Control | 1 |
| Race Condition | 1 |
| Type Mismatch (DataFrame) | 1 |

## Issue GitHub liee

- #61 (F-068 TOCTOU) : directement fixe par F-089. Proposer fermeture.
