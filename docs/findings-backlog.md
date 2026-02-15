# Findings Backlog
> Mis a jour par /bug-pipeline. Last scan: 2026-02-15 (deep)

## Open
| ID | Severity | Source | Summary | File | GitHub Issue | Added |
|----|----------|--------|---------|------|-------------|-------|
| F-009 | HAUT | A07:2021 | API key `expires_at` non verifie dans `_resolve_api_key` | `backend/core/deps.py:96` | - | 2026-02-15 |
| F-010 | HAUT | A09:2021 | Audit logging admin absent (role change, cache clear, GDPR purge) | `backend/api/v1/admin.py` | - | 2026-02-15 |
| F-011 | MOYEN | A05:2021 | Limite taille request body absente (gunicorn + middleware) | `backend/core/middleware.py` | - | 2026-02-15 |
| F-012 | MOYEN | A07:2021 | JWT blacklist/revocation absent (30min window) | `backend/core/security.py` | - | 2026-02-15 |
| F-013 | MOYEN | A03:2021 | LLM prompt input non valide (dict sans echappement) | `backend/shared/llm/agents.py:135` | - | 2026-02-15 |
| F-014 | BAS | Frontend | `console.warn` sans garde DEV dans apiInterceptor | `frontend/src/shared/utils/apiInterceptor.ts:35` | - | 2026-02-15 |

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
