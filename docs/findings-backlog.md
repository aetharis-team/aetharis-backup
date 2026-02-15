# Findings Backlog
> Mis a jour par /bug-pipeline. Last scan: 2026-02-15

## Open
| ID | Severity | Source | Summary | File | GitHub Issue | Added |
|----|----------|--------|---------|------|-------------|-------|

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
