# Bug Hunting Report -- 2026-02-16 (pipeline-4)

> Pipeline: `/bug-pipeline --frontend --browser --auth=admin@test.com:password`
> Scope: backend + frontend + browser audit (10 pages, auth admin)

## Resume executif

- **Findings nouveaux** : 2 (0 CRITIQUE, 0 HAUT, 0 MOYEN, 2 BAS, 0 INFO)
- **Findings preexistants confirmes** : 3 (F-023 BAS, F-026 HAUT, F-031 INFO)
- **Total Open** : 5
- **Resolved cumul** : 28

## Dependances

### Backend
- **Outdated** : 3 packages (patch versions uniquement, non-security)
  - astropy-iers-data, filelock, platformdirs
- **CVE** : 0 (pip-audit propre)

### Frontend
- **npm audit** : propre (0 vulnerabilites)

## OWASP

| Categorie | Resultat |
|-----------|----------|
| A03 Injection (SQL) | PROPRE -- SQLAlchemy ORM partout |
| A03 Injection (eval/exec) | PROPRE -- 0 pattern dangereux |
| A05 Security Misconfiguration | PROPRE -- CORS scope, debug disabled in prod |
| A07 Secrets / Hardcoded keys | PROPRE -- 0 secret expose |
| A08 Insecure Deserialization | PROPRE -- Pydantic partout |

## Scan statique

### Backend (ruff + mypy)
- ruff : 0 issues
- mypy `--warn-unreachable` : 4 unreachable (test factories only, false positives)
- Routes : alignees avec coverage-matrix.md (83 endpoints)
- Auth : toutes routes protegees, CORS non-wildcard

### Frontend
- `console.log` residuels : 0
- `: any` (type unsafe) : 0
- `TODO` / `FIXME` / `HACK` : 0
- Patterns XSS : 0
- `eslint-disable` : 1 (legitime -- CesiumGlobe import)

## Audit navigateur (10/10 pages)

| Page | Statut | Erreurs console | Erreurs reseau | A11y | Perf |
|------|--------|----------------|----------------|------|------|
| /login | OK | 0 | 0 | OK | TTFB 2ms |
| /modules/cosmic-queries | OK | 0 | 0 | OK | Excellent |
| /modules/discovery-engine | OK | 0 | 0 | OK | Excellent |
| /modules/launch-risk | OK | 0 | 0 | OK | Excellent |
| /modules/globe-3d | CRASH | 24 (F-026) | 2x 503 (transitoire) | ErrorBoundary | N/A |
| /settings | OK | 0 | 0 | OK | TTFB 2ms, load 106ms |
| /register | OK | 0 | 0 | OK | OK |
| /privacy | OK | 0 | 0 | OK | OK |
| /terms | OK | 0 | 0 | OK | OK |
| /admin | OK | 0 | 0 | OK | OK |

### Checks WCAG
- Images sans alt : 0
- Inputs sans label : 0
- Tabindex suspect : 0
- Headings : structure correcte sur toutes les pages

### Performance (echantillon /settings)
- TTFB : 2ms
- DOMContentLoaded : 100ms
- Load : 106ms
- FCP : 184ms

## Nouveaux findings

### F-032 -- i18n message erreur login (BAS)
- **Source** : Browser audit /login
- **Description** : Le message d'erreur "Invalid credentials" est affiche en anglais alors que l'UI est en francais. Le reste du formulaire (labels, placeholders, bouton) est traduit.
- **Fichier** : backend retourne `"Invalid credentials"` (backend/api/v1/auth.py) -- le frontend devrait mapper cela vers une traduction.
- **Impact** : Cosmetique, UX inconsistante pour les utilisateurs francophones
- **Classification** : i18n / UX

### F-033 -- Dead config access_token_expire_minutes (BAS)
- **Source** : Scan statique config.py
- **Description** : `backend/core/config.py:25` definit `access_token_expire_minutes: int = 30` mais cette valeur n'est jamais lue par le code. La duree reelle du JWT est `DEFAULT_ACCESS_EXPIRE = timedelta(minutes=15)` dans `backend/core/security.py:13` (fix F-012).
- **Fichier** : backend/core/config.py:25
- **Impact** : Code mort, confusion potentielle si quelqu'un modifie ce champ en pensant changer la duree JWT.
- **Classification** : Code mort / Maintenance

## Findings preexistants confirmes

| ID | Severity | Statut | Notes pipeline-4 |
|----|----------|--------|-----------------|
| F-023 | BAS | Open | React 19 migration toujours bloquee par resium incompatibilite |
| F-026 | HAUT | Open | Crash confirme (24 erreurs console, ErrorBoundary declenche) |
| F-031 | INFO | Open | Placeholders "[A completer...]" toujours visibles sur /privacy |

## Observations

1. **Codebase tres propre** : 0 vulnerabilite OWASP, 0 dead code (hors F-033), 0 pattern dangereux
2. **Frontend solide** : 0 type unsafe, 0 console.log residuel, a11y conforme WCAG
3. **9/10 pages sans erreur** : seul globe-3d crash (F-026, bloque par F-023 React 19)
4. **503 /debug/client-errors non reproductible** : test burst (15 req) retourne 204, pas de regression F-016
5. **Performance excellente** : FCP < 200ms, load < 110ms sur les pages testees
