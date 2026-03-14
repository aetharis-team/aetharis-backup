# Bug Hunting Report -- 2026-03-13 (Run 2)

## Resume Executif

Pipeline complet execute le 2026-03-13. 10 hunters (9 CLI + 1 browser inline).
Verification adversariale (Skeptic sonnet + Referee opus + Reconciliation haiku).

| Metrique | Valeur |
|----------|--------|
| Findings bruts | 45 |
| Apres dedup | 44 |
| Skeptic CONFIRMED | 32 |
| Skeptic REFUTED | 11 |
| Skeptic UNCERTAIN | 1 |
| Referee findings | 18 (tous overlap hunters) |
| Final: STRONG CONFIRMED | 16 |
| Final: CONFIRMED | 17 |
| Final: DISPUTED | 1 |
| Final: REFUTED | 10 |
| Presentables | 34 |

## Tier 1 -- Action Required (2)

| F-ID | Sev | Classe | Fichier | Description |
|------|-----|--------|---------|-------------|
| F-229 | HAUT | correctness | backend/main.py:69-71 | LLM client startup sans guard -- app crash si LMS indisponible |
| F-183 | HAUT | arch | backend/modules/discovery_engine/router.py:167 | Import cross-module discovery_engine -> cosmic_queries |

## Tier 2 -- Recommended (16)

| F-ID | Sev | Classe | Fichier | Description |
|------|-----|--------|---------|-------------|
| F-226 | MOYEN | dep+owasp | frontend/package-lock.json | flatted 3.3.3 CVE DoS (GHSA-25h7-pfq9-p65f) |
| F-230 | MOYEN | correctness | launch_risk/router.py:315 | save_assessment sans guard -- perte resultat si DB fail |
| F-231 | MOYEN | correctness | shared/anomaly_service.py:362 | [DISPUTED] Silent swallow exceptions detecteur |
| F-232 | MOYEN | correctness | celestrak.py:95,188 | Naive/aware datetime mix dans Satellite.epoch |
| F-235 | MOYEN | endpoint | discovery_engine/schemas.py:95 | Batch POI sans max_length |
| F-251 | MOYEN | deadcode | shared/anomaly_service.py | Fichier orphelin 433 lignes |
| F-252 | MOYEN | arch | discovery_engine/router.py:160-261 | Pipeline metier complet dans router |
| F-253 | MOYEN | arch | discovery_engine/router.py:406-444 | Orchestration LLM dans router |
| F-254 | MOYEN | arch | launch_risk/router.py:41 | Import fonctions privees _datetime_to_jd |
| F-255 | MOYEN | arch | discovery_engine/router.py | 15 imports distincts (coupling) |
| F-260 | MOYEN | dep | backend/Dockerfile | Deps sans lock file (derive CI/prod) |
| F-188 | MOYEN | owasp | middleware.py:225 | Rate limit IP directe (bypass proxy) |
| F-191 | MOYEN | arch | launch_risk/router.py:342-365 | Logique SGP4 dans router |
| F-192 | MOYEN | arch | launch_risk/router.py | 16 imports (coupling) |
| [RD:F-173] | MOYEN | correctness | formula_engine.py:36 | Exponent regex incomplete |
| [RD:ISSUE-42] | MOYEN | browser | frontend token global | WCAG AA contrast text-text-tertiary |

## Tier 3 -- Minor (16)

16 findings BAS/INFO (rate limits, type annotations, i18n, a11y, inline styles).
Details dans le blackboard.

## REFUTED (10)

10 findings refutes par le Skeptic (principalement unused imports test-only ruff-F401 + faux positifs).
