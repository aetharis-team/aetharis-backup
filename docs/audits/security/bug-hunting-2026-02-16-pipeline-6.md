# Bug Hunting Report -- 2026-02-16 (pipeline-6)

## Resume executif

Pipeline complet : scan statique + audit navigateur (10 pages) + triage.
Backend securise (0 CVE, 0 OWASP), 3 nouveaux findings navigateur.

## Dependances

### Python (pip-audit)
- **CVEs** : 0
- **Packages outdated** : 3 (astropy-iers-data, filelock, platformdirs -- mises a jour mineures)

### Frontend (npm)
- Couvert par F-023 (#9) : migration React 19 en attente

## Scan OWASP

| Categorie | Status | Details |
|-----------|--------|---------|
| A01 Broken Access Control | CONFORME | RBAC + middleware tier enforcement |
| A02 Cryptographic Failures | CONFORME | bcrypt + JWT HS256 + SHA-256 API keys |
| A03 Injection | CONFORME | SQLAlchemy ORM, asteval sandbox |
| A05 Security Misconfiguration | CONFORME | Validation secret_key prod, CORS non-wildcard |
| A07 Authentication Failures | CONFORME | Rate limiting, JWT 15min, refresh httpOnly |
| A08 Deserialization | CONFORME | Aucun usage dangereux detecte |
| A09 Logging Failures | CONFORME | Audit logging admin, correlation ID |
| A10 SSRF | CONFORME | URLs externes hardcodees |

## Code mort et qualite

- **ruff F401/F841** : 0 finding
- **mypy unreachable** : 4 warnings dans test factories (fichier test, BAS)

## Analyse endpoints

- **CORS** : `settings.cors_origins` (pas de wildcard), methodes specifiques
- **Auth** : Tous endpoints proteges (sauf /health/*, /debug prod-disabled)
- **Routes** : 83 backend + 10 frontend, matrice synchronisee

## Audit navigateur (10/10 pages)

| Page | Console | a11y | Perf (load) | Flows | Status |
|------|---------|------|-------------|-------|--------|
| /login | 0 err | OK | 137ms | Vide OK, 401 OK | F-034 (i18n validation) |
| /register | 0 err | OK | 116ms | UI OK (pas soumis) | OK |
| /privacy | 0 err | OK | 90ms | Contenu present | F-036 (pas de lien retour) |
| /terms | 0 err | OK | 123ms | Contenu present | F-036 (pas de lien retour) |
| /cosmic-queries | 0 err | OK | 62ms | Resolve M31 OK | OK |
| /discovery-engine | 0 err | OK | 116ms | UI scan visible | OK |
| /launch-risk | 0 err | OK | 122ms | Config visible | OK |
| /globe-3d | Cesium errs | OK | 61ms | Canvas present | Connu (F-026, env) |
| /settings | 0 err | OK | 113ms | Profil visible | OK |
| /admin | 0 err | OK | 63ms | 5 users, table OK | OK |

### Issue transversale
- **F-035** : `GET /formulas/my-overrides` retourne 500 sur chaque page authentifiee

## Nouveaux findings

| ID | Severity | Summary |
|----|----------|---------|
| F-034 | MOYEN | Messages validation login en anglais (i18n manquant) |
| F-035 | MOYEN | GET /formulas/my-overrides retourne 500 |
| F-036 | BAS | Pages legales sans lien retour vers /login |

## Findings dedupliques

- Globe 3D rendering error -> deja couvert par F-026 (resolu, environnement sans GPU)

## Actions recommandees

1. **F-035** (MOYEN) : Investiguer le 500 sur /formulas/my-overrides -- probablement table/migration manquante
2. **F-034** (MOYEN) : Ajouter traductions FR pour messages validation formulaire (zod/react-hook-form)
3. **F-036** (BAS) : Ajouter un lien "Retour a la connexion" sur /privacy et /terms
