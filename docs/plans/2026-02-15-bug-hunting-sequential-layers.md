# Bug Hunting : Audit Sequentiel par Couches - Plan d'Implementation

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Produire le premier audit complet de securite et qualite du projet Aetharis v1.0.0

**Architecture:** 6 couches de scan executees sequentiellement (dependances, OWASP, qualite, endpoints, frontend, debug live). Les couches 1-5 sont des scans statiques parallelisables. La couche 6 necessite l'app en cours d'execution et la participation de l'utilisateur via l'extension Chrome Claude.

**Tech Stack:** pip-audit, ruff, mypy, npm audit, grep/ripgrep, docker-compose, scripts debug du projet

**Design doc:** docs/plans/2026-02-15-bug-hunting-sequential-layers-design.md

**Rapport cible:** docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md

**Regle:** Aucune correction automatique. Tout est documente dans le rapport.

---

## Task 0 : Preparation

**Files:**
- Create: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md`

**Step 1: Creer le repertoire d'audit**

Run: `mkdir -p docs/audits/security/`

**Step 2: Initialiser le squelette du rapport**

Creer le fichier rapport avec le header et les sections vides :

```markdown
# Rapport Bug Hunting - 2026-02-15 - Audit Sequentiel par Couches

**Projet:** Aetharis v1.0.0
**Branche:** feat/debug-infrastructure
**Date:** 2026-02-15
**Methode:** Approche A - Sequentielle par couches

## Resume Executif

(a remplir en fin d'audit)

## Couche 1 : Dependances et CVE
### 1.1 Backend (pip)
### 1.2 Frontend (npm)

## Couche 2 : Securite OWASP Backend
### A01:2021 - Broken Access Control
### A03:2021 - Injection
### A07:2021 - Secrets Hardcodes
### A08:2021 - Deserialization

## Couche 3 : Qualite Backend
### Imports non utilises (F401)
### Variables non utilisees (F841)
### Code unreachable

## Couche 4 : Endpoints et Exposition
### Inventaire des routes
### Routes sans authentification
### Configuration CORS

## Couche 5 : Frontend Securite et Qualite
### Patterns XSS
### Logs de debug residuels
### Types non stricts
### CVE npm

## Couche 6 : Debug Live Chrome
### Erreurs console
### Requetes reseau
### Composants React
### Headers securite

## Actions Recommandees
```

**Step 3: Commit le squelette**

```bash
git add docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md
git commit -m "docs: init bug hunting report skeleton"
```

---

## Task 1 : Couche 1 - Dependances et CVE

**Files:**
- Modify: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md` (section Couche 1)

**Step 1: Activer le venv et scanner les deps Python outdated**

Run: `cd /home/jawkah/Documents/Partage-Projets-SyncThing/Projets_Pro/\[ACTIF\]Act_In_Space/aetharis/ && source .venv/bin/activate && pip list --outdated --format=json`

Documenter chaque package dans le tableau :
| Package | Version actuelle | Derniere version | Severite |

**Step 2: Scanner les CVE Python**

Run: `pip-audit --format=json`

Documenter chaque CVE trouvee dans le rapport :
| CVE | Package | Severite | Description |

Si pip-audit n'est pas installe : `pip install pip-audit` d'abord.

**Step 3: Scanner les deps npm outdated**

Run: `cd frontend/ && npm outdated --json`

**Step 4: Scanner les CVE npm**

Run: `npm audit --json`

Documenter les vulnerabilites trouvees.

**Step 5: Mettre a jour la section Couche 1 du rapport**

Remplir les tableaux 1.1 (Backend) et 1.2 (Frontend) avec les resultats.

---

## Task 2 : Couche 2 - Securite OWASP Backend

**Files:**
- Modify: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md` (section Couche 2)
- Scan: `backend/` (tous les .py)

**Step 1: Scanner A03 - Injection (code et commande)**

Chercher dans backend/ les patterns d'injection de code et de commandes shell.
Ref: liste complete des regex dans le skill `/hunting-bugs`, section "Scan Securite OWASP".

Documenter chaque occurrence : [fichier:ligne] Description

**Step 2: Scanner A03 - SQL Injection**

Chercher les constructions SQL dynamiques avec interpolation de variables
(f-strings dans des requetes, concatenation de strings SQL).

Note : Aetharis utilise SQLAlchemy async, donc les requetes brutes devraient
etre rares. Verifier surtout dans `backend/shared/` et `backend/modules/`.

**Step 3: Scanner A07 - Secrets hardcodes**

Chercher les credentials, mots de passe, cles API en dur dans le code source.
Exclure : .env, .env.example (attendus), fichiers de test (fixtures).

**Step 4: Scanner A08 - Deserialization non securisee**

Chercher les usages de deserialization non securisee (formats binaires,
YAML sans safe loader).

**Step 5: Scanner A01 - Path traversal**

Chercher les ouvertures de fichier avec chemins construits a partir d'input
utilisateur.

**Step 6: Mettre a jour la section Couche 2 du rapport**

Classer chaque finding par categorie OWASP avec [fichier:ligne].

---

## Task 3 : Couche 3 - Qualite Backend

**Files:**
- Modify: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md` (section Couche 3)

**Step 1: Lancer ruff pour les imports morts**

Run: `source .venv/bin/activate && python3 -m ruff check backend/ --select=F401 --output-format=json`

Documenter chaque import non utilise.

**Step 2: Lancer ruff pour les variables mortes**

Run: `python3 -m ruff check backend/ --select=F841 --output-format=json`

Documenter chaque variable non utilisee.

**Step 3: Lancer mypy pour le code unreachable**

Run: `python3 -m mypy backend/ --warn-unreachable --no-error-summary 2>&1 | grep "unreachable"`

Documenter chaque bloc de code unreachable.

**Step 4: Mettre a jour la section Couche 3 du rapport**

Remplir les 3 sous-sections avec les resultats.

---

## Task 4 : Couche 4 - Endpoints et Exposition

**Files:**
- Modify: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md` (section Couche 4)
- Scan: `backend/api/v1/` et `backend/core/middleware.py`

**Step 1: Inventorier toutes les routes**

Chercher tous les decorateurs de route (@router.get, @router.post, etc.)
dans backend/api/v1/.

Construire le tableau :
| Route | Methode | Fichier | Auth requise |

**Step 2: Identifier les routes sans authentification**

Pour chaque route, verifier si elle a une dependance d'authentification
(Depends contenant get_current_user, get_current_active_user, ou similaire).

Lister les routes sans auth et evaluer si c'est intentionnel
(health checks, login, register) ou un oubli.

**Step 3: Analyser la configuration CORS**

Chercher CORSMiddleware dans backend/core/ et backend/main.py.
Verifier :
- allow_origins : est-ce que "*" est utilise ?
- allow_methods : trop permissif ?
- allow_credentials : coherent avec allow_origins ?

**Step 4: Verifier les routes debug et admin**

Verifier que backend/api/v1/debug.py est protege ou desactive en production.
Verifier les routes admin dans backend/api/v1/admin.py.

**Step 5: Mettre a jour la section Couche 4 du rapport**

---

## Task 5 : Couche 5 - Frontend Securite et Qualite

**Files:**
- Modify: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md` (section Couche 5)
- Scan: `frontend/src/`

**Step 1: Scanner les patterns XSS**

Chercher dans frontend/src/ les usages de rendu HTML non securise
(props React dangereuses, manipulation directe du DOM).

**Step 2: Scanner les logs de debug residuels**

Chercher console.log, console.error, console.warn dans frontend/src/.
Exclure : fichiers de config, error reporters intentionnels.

**Step 3: Scanner les types non stricts**

Chercher les usages de `: any` dans les fichiers TypeScript.
Compter et lister les fichiers avec le plus d'occurrences.

**Step 4: Verifier les secrets dans le code frontend**

Chercher des tokens, cles API, URLs avec credentials dans le code source.
Verifier que les variables d'environnement passent par import.meta.env.

**Step 5: Resultats npm audit (deja fait en Task 1)**

Reporter les CVE npm trouvees en Task 1 dans cette section.

**Step 6: Mettre a jour la section Couche 5 du rapport**

---

## Task 6 : Compilation du rapport Phase 1

**Files:**
- Modify: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md`

**Step 1: Compter les findings par categorie**

Parcourir les couches 1-5 et compter :
- Dependances outdated (backend + frontend)
- CVE (critique, haute, moyenne, basse)
- Issues OWASP
- Code mort
- Endpoints exposes sans auth
- Issues frontend

**Step 2: Rediger le Resume Executif**

Remplir la section "Resume Executif" avec les compteurs.

**Step 3: Rediger les Actions Recommandees (couches 1-5)**

Classer chaque finding par priorite :
1. [CRITIQUE] -- action immediate
2. [HAUTE] -- action cette semaine
3. [MOYENNE] -- action ce sprint
4. [BASSE] -- backlog

**Step 4: Commit le rapport intermediaire**

```bash
git add docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md
git commit -m "docs: bug hunting report - static analysis layers 1-5"
```

**Step 5: Point de synchronisation**

Presenter le rapport intermediaire a l'utilisateur.
Attendre son feu vert avant de passer a la couche 6.

---

## Task 7 : Couche 6 - Debug Live Chrome

**Prerequis:** App demarree (docker-compose up) + utilisateur actif avec Chrome Claude.

**Files:**
- Modify: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md` (section Couche 6)

**Step 1: Demarrer l'application**

Run: `docker-compose up -d`
Run: `./scripts/debug/debug-health.sh` pour verifier que tout tourne.

**Step 2: [CLI] Verifier les headers de securite**

Run: `./scripts/debug/debug-api.sh GET /api/v1/auth/me`

Verifier la presence de :
- X-Request-ID
- X-Content-Type-Options
- X-Frame-Options
- Content-Security-Policy
- Strict-Transport-Security

**Step 3: [CLI] Analyser les logs en temps reel**

Run: `./scripts/debug/debug-logs.sh --follow --level WARNING`

Observer pendant que l'utilisateur teste les flows.

**Step 4: [UTILISATEUR - Chrome Claude] Inspecter le frontend**

L'utilisateur utilise Chrome Claude pour :
- Ouvrir React DevTools : inspecter arbre composants, state, props
- Ouvrir l'onglet Network : reperer requetes echouees, lentes, non cachees
- Ouvrir la Console : capturer erreurs JS, warnings
- Tester les flows : login, navigation, actions sur chaque module

Reporter les findings dans le chat.

**Step 5: [CLI] Croiser les findings**

Pour chaque erreur reportee par l'utilisateur :
- Recuperer le correlation ID via les headers de reponse
- Run: `./scripts/debug/debug-trace.sh <correlation-id>`
- Documenter la chaine complete requete -> backend -> reponse

**Step 6: Mettre a jour la section Couche 6 du rapport**

---

## Task 8 : Rapport Final

**Files:**
- Modify: `docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md`

**Step 1: Completer le Resume Executif**

Ajouter les findings de la couche 6 aux compteurs.

**Step 2: Completer les Actions Recommandees**

Integrer les findings du debug live dans la liste priorisee.

**Step 3: Afficher le resume console**

Presenter un resume concis dans le terminal :
```
=== Bug Hunting Report - 2026-02-15 ===
Dependances outdated : X (backend) / X (frontend)
CVE                  : X (C:X H:X M:X L:X)
OWASP                : X findings
Code mort            : X occurrences
Endpoints sans auth  : X
Frontend issues      : X
Debug live issues    : X
TOTAL                : X findings
```

**Step 4: Commit le rapport final**

```bash
git add docs/audits/security/bug-hunting-2026-02-15-sequential-layers.md
git commit -m "docs: complete bug hunting report - all 6 layers"
```
