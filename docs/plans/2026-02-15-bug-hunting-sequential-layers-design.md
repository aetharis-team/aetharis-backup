# Design : Chasse aux Bugs - Audit Sequentiel par Couches

**Date** : 2026-02-15
**Projet** : Aetharis v1.0.0
**Branche** : feat/debug-infrastructure
**Rapport cible** : docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md

## Contexte

Premier audit de securite et qualite du projet Aetharis apres completion des phases 0-7.
Le projet est en v1.0.0 avec 1382 tests backend + 395 tests frontend.
Aucun audit precedent n'existe.

## Decisions

- **Approche** : Sequentielle par couche (Approche A) -- methodique et exhaustive
- **Perimetre** : Audit complet (dependances + OWASP + qualite + endpoints + frontend + debug live)
- **Auto-fix** : Aucun -- lister seulement dans le rapport
- **Chrome Claude** : Debug live frontend ET review code frontend
- **Strategie** : Scan statique d'abord (couches 1-5), puis debug live (couche 6)

## Architecture des couches

| # | Couche | Outils | Cible |
|---|--------|--------|-------|
| 1 | Dependances et CVE | pip-audit, pip list --outdated, npm audit | pyproject.toml, venv, package.json |
| 2 | Backend securite OWASP | Grep patterns | backend/ |
| 3 | Backend qualite | ruff check, mypy --warn-unreachable | backend/ |
| 4 | Endpoints et exposition | Grep routes, auth, CORS | backend/api/, backend/core/ |
| 5 | Frontend securite et qualite | Grep patterns, npm audit | frontend/src/ |
| 6 | Debug live Chrome | Extension Chrome Claude, debug-api.sh, logs | App running |

## Detail par couche

### Couche 1 : Dependances et CVE

- pip list --outdated --format=json dans le venv
- pip-audit --format=json pour CVE Python
- npm audit --json dans frontend/ pour CVE JS
- Sortie : tableau Package / Version / Derniere / CVE / Severite

### Couche 2 : Backend securite OWASP

Categories OWASP couvertes (patterns definis dans le skill hunting-bugs) :

- A01:2021 - Broken Access Control
- A03:2021 - Injection (code, command, SQL)
- A07:2021 - Secrets hardcodes
- A08:2021 - Deserialization non securisee

### Couche 3 : Backend qualite

- ruff check backend/ --select=F401,F841 (imports et variables morts)
- mypy backend/ --warn-unreachable (code unreachable)
- Listing sans correction

### Couche 4 : Endpoints et exposition

- Lister toutes les routes avec methode HTTP
- Verifier presence de dependance d'authentification
- Verifier config CORS
- Identifier routes debug/admin accessibles sans auth

### Couche 5 : Frontend securite et qualite

- Patterns XSS (props React non securisees)
- Logs de debug residuels
- npm audit pour CVE JS
- Tokens/secrets hardcodes dans le source
- Usage excessif de types non stricts en TypeScript

### Couche 6 : Debug live Chrome

- Lancer l'app (docker-compose up)
- Extension Chrome Claude : composants React, state, props
- Console navigateur : erreurs JS, warnings, requetes reseau
- Flows critiques : login, navigation modules, appels API
- Headers securite : CSP, X-Frame-Options, etc.

## Orchestration

### Phase 1 : Scan statique (couches 1-5)

Couches 1 a 5 lancees en parallele via subagents.
Redaction du rapport intermediaire.
Point de synchronisation avant phase 2.

### Phase 2 : Debug live (couche 6)

Necessite l'app demarree et participation active de l'utilisateur.

Separation des roles :

| Utilisateur (Chrome Claude) | CLI (Claude Code) |
|---|---|
| Inspecter composants React (DevTools) | Verifier headers de reponse HTTP |
| Verifier state/props | Analyser logs backend temps reel |
| Tester flows utilisateur | Tester endpoints via debug-api.sh |
| Reporter erreurs console/reseau | Croiser correlation IDs avec logs |

## Format du rapport

Chaque finding : [fichier:ligne] Description du probleme

Priorites :
1. [CRITIQUE] -- action immediate
2. [HAUTE] -- action cette semaine
3. [MOYENNE] -- action ce sprint
4. [BASSE] -- backlog
