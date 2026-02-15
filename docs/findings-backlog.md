# Findings Backlog
> Mis a jour par /bug-pipeline. Last scan: 2026-02-15 (pipeline-2)

## Open
| ID | Severity | Source | Summary | File | GitHub Issue | Added |
|----|----------|--------|---------|------|-------------|-------|
| F-018 | HAUT | GitHub | Resultats crossmatch perdus apres completion (probable fix par F-019) | frontend/src/modules/cosmic-queries/ | #18 | 2026-02-15 |
| F-023 | BAS | GitHub | React 19 migration (bloque par resium) | frontend/package.json | #9 | 2026-02-15 |

## Resolved
| ID | Summary | Resolution | GitHub Issue | Resolved |
|----|---------|-----------|-------------|----------|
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
| F-019 | React setState pendant render | Wrap state updates dans useEffect (SearchTab + NameResolver) | #17 [CLOSED] | 2026-02-16 |
| F-020 | Bouton Rechercher disabled pour RA=0, Dec=0 | Ajout flag `coordsTouched` au lieu de tester valeurs zero | #16 [CLOSED] | 2026-02-16 |
| F-021 | Densite orbitale "unknown" + labels non traduits | `"unknown"` -> `"low"` + i18n WindowsTab (EN/FR) | #20 [CLOSED] | 2026-02-16 |
| F-015 | Globe 3D crash (resium/React incompatibilite) | Downgrade resium 1.19.3 -> 1.18.4 (pin exact) | #21 [CLOSED] | 2026-02-16 |
| F-022 | CVE esbuild vitest/vite (dev-only) | Upgrade vitest 4 + vite 7 + react-router 7 (0 CVE) | #10 [CLOSED] | 2026-02-16 |
