# Findings Backlog
> Mis a jour par /bug-pipeline. Last scan: 2026-02-15

## Open
| ID | Severity | Source | Summary | File | GitHub Issue | Added |
|----|----------|--------|---------|------|-------------|-------|
| F-001 | MOYEN | ruff B017 | Blind `Exception` assertion dans test_config | backend/tests/unit/core/test_config.py:157 | - | 2026-02-15 |
| F-002 | BAS | ruff F401 | Import `uuid` inutilise | backend/tests/unit/modules/cosmic_queries/test_router.py:5 | - | 2026-02-15 |
| F-003 | BAS | ruff B007 | Variable de boucle `i` non utilisee | backend/tests/unit/api/test_admin_pipeline.py:187 | - | 2026-02-15 |
| F-004 | BAS | ruff RUF043 | Regex metachar dans `match=` (intentionnel) | backend/tests/unit/core/test_config.py:173 | - | 2026-02-15 |
| F-005 | BAS | ruff SIM103 | Retour booleen simplifiable | backend/core/usage.py:80 | - | 2026-02-15 |
| F-006 | BAS | ruff TC002/TC003 | Imports deplacables dans TYPE_CHECKING | admin.py, admin_schemas.py, main.py | - | 2026-02-15 |
| F-007 | BAS | ruff I001 | Imports non tries | gdpr_service.py, main.py + 4 tests | - | 2026-02-15 |
| F-008 | BAS | ruff E402 | Import tardif (intentionnel section RGPD) | backend/api/v1/auth.py:158-159 | - | 2026-02-15 |

## Resolved
| ID | Summary | Resolution | GitHub Issue | Resolved |
|----|---------|-----------|-------------|----------|
