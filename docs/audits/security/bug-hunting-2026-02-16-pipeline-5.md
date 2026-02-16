# Audit Securite - Bug Pipeline #5
> Date : 2026-02-16
> Scope : Backend + Frontend (sans --browser)
> Pipeline : #5

## Resume Executif

Scan complet du backend et du frontend. **Aucune nouvelle vulnerabilite** detectee.
La codebase est propre sur tous les axes OWASP, CVE, code mort et qualite.

## Dependances Python

| Statut | Detail |
|--------|--------|
| pip-audit | 0 CVE sur 120 packages |
| Outdated | 3 packages (patch) : astropy-iers-data, filelock, platformdirs |

## Dependances Frontend (npm)

| Statut | Detail |
|--------|--------|
| npm audit | 0 vulnerabilite |
| Outdated | 9 packages (dont 5 lies a React 19 migration, deja tracke F-023 / #9) |

Packages outdated notables :
- react/react-dom 18.3.1 -> 19.2.4 (F-023)
- resium 1.18.3 -> 1.19.3 (bloque par React 19 - F-023)
- eslint 9.39.2 -> 10.0.0 (major, dev tool)
- i18next 25.8.8 -> 25.8.10 (patch)
- jsdom 25.0.1 -> 28.1.0 (major, test dep)

## OWASP Top 10

| Categorie | Statut | Detail |
|-----------|--------|--------|
| A01 Broken Access Control | [OK] | Tous les endpoints proteges ont get_current_user ou _require_admin |
| A02 Cryptographic Failures | [OK] | Pas d'algorithmes faibles |
| A03 Injection | [OK] | SQLAlchemy ORM (queries parametrees), pas de shell=True |
| A04 Insecure Design | [OK] | Rate limiting sur login (5/min) et register (3/min) |
| A05 Misconfiguration | [OK] | CORS specifique, validation wildcard en prod, pas de debug=True |
| A06 Vulnerable Components | [OK] | 0 CVE pip-audit, 0 CVE npm audit |
| A07 Auth Failures | [OK] | Pas de secrets hardcodes, JWT expiration 15min |
| A08 Integrity Failures | [OK] | Pas de deserialisation dangereuse |
| A09 Logging Failures | [OK] | Correlation ID, audit logging admin |
| A10 SSRF | [OK] | Pas d'URL utilisateur non validee |

## Code Mort et Qualite

| Check | Resultat |
|-------|----------|
| ruff F401 (imports inutilises) | 0 |
| ruff F841 (variables inutilisees) | 0 |
| mypy unreachable | 4 warnings (test factories, false positive factory_boy) |

## Endpoints

- Routes backend : 83 (toutes dans coverage-matrix)
- Routes frontend : 10 (toutes dans coverage-matrix)
- Routes sans auth : health/live, health/ready, debug/client-errors (intentionnel)
- CORS : settings.cors_origins (specifique, pas wildcard)

## Findings

| ID | Severity | Source | Detail |
|----|----------|--------|--------|
| - | INFO | mypy | 4 unreachable dans test_astronomical.py (false positive factory_boy) |
| - | INFO | pip | 3 packages outdated (patch) |
| - | INFO | npm | eslint 10.0.0 disponible (major, dev tool) |
| - | INFO | npm | i18next 25.8.10 patch disponible |

Aucun finding CRITIQUE, HAUT, MOYEN ou BAS. Tous INFO -> rapport seulement.

## Actions Recommandees

1. [BAS] Planifier migration React 19 quand resium supporte React 19 (F-023 existant)
2. [INFO] Mettre a jour les 3 packages pip (patch, sans risque)
3. [INFO] Evaluer eslint 10 quand le temps le permet
4. [INFO] Mettre a jour i18next (patch)
