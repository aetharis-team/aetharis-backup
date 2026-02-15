# Bug Hunting Report -- 2026-02-15 (Pipeline)

> Scan complet via `/bug-pipeline`. Premiere execution.

## Resume Executif

- **Scope** : backend/ complet (78 endpoints, 10 pages frontend)
- **Findings** : 8 (0 CRITIQUE, 0 HAUT, 1 MOYEN, 7 BAS)
- **CVE** : 0 / 126 deps
- **Packages outdated** : 0
- **Securite OWASP** : Aucun finding securite

## Dependances

pip-audit : 126 packages scannes, 0 vulnerabilites. Aucun CVE.

## OWASP Top 10

| Categorie | Statut | Details |
|-----------|--------|---------|
| A01 Broken Access Control | [OK] | Admin routes protegees, modules avec auth deps, debug non-prod only |
| A02 Cryptographic Failures | [OK] | Aucun algo faible, bcrypt pour passwords |
| A03 Injection | [OK] | SQLAlchemy ORM parametre, pas de patterns dangereux |
| A04 Insecure Design | [OK] | slowapi rate limiting, Pydantic validation |
| A05 Security Misconfiguration | [OK] | CORS specifique, SEC-5 bloque wildcard prod |
| A06 Vulnerable Components | [OK] | pip-audit 0 CVE |
| A07 Auth Failures | [OK] | Secrets via env vars, JWT avec signature |
| A08 Integrity Failures | [OK] | asteval sandbox, pas de deserialisation non securisee |
| A09 Logging Failures | [OK] | Correlation ID, pas de logging secrets |
| A10 SSRF | [OK] | Pas de requetes HTTP basees sur input utilisateur |

## Code Mort / Qualite

- ruff : 22 warnings (11 src, 11 tests)
- mypy unreachable : 2 (Factory Boy + mypy connu, faux positif)
- TODO/FIXME/HACK : 0

## Findings

### F-001 [MOYEN] Blind exception assertion
- Fichier : test_config.py:157
- `pytest.raises(Exception)` ne valide pas le type specifique

### F-002 [BAS] Import inutilise
- Fichier : test_router.py:5, import uuid non utilise

### F-003 [BAS] Variable boucle inutilisee
- Fichier : test_admin_pipeline.py:187, variable i

### F-004 [BAS] Regex metachar
- Fichier : test_config.py:173, match pattern intentionnel

### F-005 [BAS] Retour booleen simplifiable
- Fichier : usage.py:80, SIM103

### F-006 [BAS] Imports TYPE_CHECKING
- 5 imports dans admin.py, admin_schemas.py, main.py

### F-007 [BAS] Imports non tries
- 6 fichiers (I001)

### F-008 [BAS] Import tardif
- auth.py:158-159, intentionnel (section RGPD)
