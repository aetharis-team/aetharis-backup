# Findings Backlog
> Mis a jour par /bug-pipeline. Last scan: 2026-02-15 (deep)

## Open
| ID | Severity | Source | Summary | File | GitHub Issue | Added |
|----|----------|--------|---------|------|-------------|-------|
(vide)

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
