# Bug Hunting Report -- 2026-02-16 (pipeline-3)

> Pipeline: `/bug-pipeline --frontend --browser`
> Scope: backend + frontend + browser audit (10 pages)

## Resume executif

- **Findings nouveaux** : 8 (0 CRITIQUE, 3 HAUT, 3 MOYEN, 1 BAS, 1 INFO)
- **Findings preexistants** (Open) : 2 (F-018 HAUT, F-023 BAS)
- **Total Open** : 10
- **Resolved cumul** : 21

## Dependances

### Backend
- **Outdated** : 3 packages (patch versions uniquement)
  - astropy-iers-data 0.2026.2.9 -> 0.2026.2.16
  - filelock 3.24.0 -> 3.24.2
  - platformdirs 4.9.1 -> 4.9.2
- **CVE** : 0 (pip-audit propre)

### Frontend
- **npm audit** : propre (0 vulnerabilites)
- **Outdated** : voir F-023 (React 19 migration en attente)

## OWASP

| Categorie | Resultat |
|-----------|----------|
| A03 Injection (SQL) | PROPRE -- SQLAlchemy ORM partout |
| A05 Misconfiguration (CORS) | OK -- wildcard rejete en prod |
| A07 Secrets hardcodes | OK -- dev secret avec validateur prod |
| A08 Deserialisation unsafe | PROPRE -- aucun pattern dangereux detecte |
| Auth endpoints | 24/24 proteges (Depends get_current_user / _require_admin) |
| Debug endpoint | Desactive en prod |

## Code mort / qualite

### Backend
- **ruff F401/F841** : 0 issue (propre)
- **mypy --warn-unreachable** : 4 warnings dans test factories (LSP violation, non critique)

### Frontend
- **console.log** : 0 (propre)
- **`: any`** : 0 (propre)
- **TODO/FIXME** : 0 (propre)
- **eslint-disable** : 1 occurrence justifiee (useAladinViewer.ts, react-hooks/exhaustive-deps)
- **XSS patterns** : 0 (propre)

## Matrice de couverture

- **Ecart** : 4 endpoints formulas (override) manquants dans la matrice (F-030)
- Backend : 79 documentes / 83 reels
- Frontend : 10/10 pages documentees

## Audit navigateur (10 pages)

### Synthese par page

| Page | Console | Network | A11y | Perf | Findings |
|------|---------|---------|------|------|----------|
| /login | OK | OK | 1 btn sans label | TTFB 2ms | F-028 |
| /register | OK | OK | 1 btn sans label | - | F-028 |
| /privacy | OK | OK | OK | - | F-031 (INFO) |
| /terms | OK | OK | OK | - | - |
| /modules/cosmic-queries | OK | OK | sidebar sans labels | TTFB 1ms, load 151ms | F-027 |
| /modules/discovery-engine | OK | OK | label AD vide | - | F-027, F-029 |
| /modules/launch-risk | OK | OK | sidebar sans labels | - | F-027 |
| /modules/globe-3d | CRASH | 503 (client-errors) | ErrorBoundary | - | F-026 |
| /settings | OK | OK | OK | - | F-027 |
| /admin | OK | OK | OK | - | F-027 |

### Performance

Toutes les pages (sauf Globe 3D crash) :
- TTFB < 5ms [BON]
- DOM Content Loaded < 200ms [BON]
- Load < 200ms [BON]

### Accessibilite WCAG

- Contraste : OK (seuls faux positifs de l'extension Chrome)
- Images sans alt : 0
- Tabindex suspects : 0
- Focus traps : non detectes

## Findings

| ID | Severite | Source | Fichier | Probleme |
|----|----------|--------|---------|----------|
| F-024 | HAUT | Test | backend/modules/launch_risk/service.py:115 | Regression F-021 : empty objects retourne "low" au lieu de "unknown" |
| F-025 | HAUT | Test | frontend/package.json | aladin-lite manquant, 6 tests frontend KO |
| F-026 | HAUT | Browser | frontend/src/modules/globe-3d/ | Crash resium Viewer (recentlyCreatedOwnerStacks TypeError) |
| F-027 | MOYEN | Browser | frontend/src/core/layout/Sidebar.tsx | 6 boutons navigation sans aria-label |
| F-028 | MOYEN | Browser | frontend/src/core/auth/Login.tsx + Register.tsx | Bouton toggle mot de passe sans aria-label |
| F-029 | MOYEN | Browser | frontend/src/modules/discovery-engine/ | Label vide pour champ AD |
| F-030 | BAS | Scan | docs/coverage-matrix.md | 4 endpoints formulas override manquants |
| F-031 | INFO | Browser | frontend/src/core/legal/ | Placeholders RGPD (sous-traitants, DPO) |

## Actions recommandees

1. **F-024** : Fix immediat -- changer "low" en "unknown" dans le bloc `if not objects` (service.py:115)
2. **F-025** : Fix immediat -- `npm install aladin-lite@^3.6.5`
3. **F-026** : Investiguer compatibilite resium/React 18 -- potentiellement lie a F-023
4. **F-027/F-028/F-029** : Batch a11y -- ajouter aria-labels aux composants sidebar, toggle password, input AD
5. **F-030** : MAJ documentation -- ajouter les 4 routes dans coverage-matrix.md
6. **F-031** : Contenu -- remplir les placeholders RGPD avant mise en production
