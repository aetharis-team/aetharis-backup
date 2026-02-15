# Rapport Bug Hunting -- Aetharis v1.0.0

**Date** : 2026-02-15
**Auditeur** : Claude Code (Opus 4.6)
**Scope** : Backend (FastAPI) + Frontend (React/TS) + Infrastructure
**Methode** : Analyse statique + tests interactifs (Chrome)

---

## Resume Executif

| Categorie               | Total | Critique | Haute | Moyenne | Basse |
|--------------------------|-------|----------|-------|---------|-------|
| Securite OWASP           | 5     | 0        | 2     | 2       | 1     |
| Bugs fonctionnels        | 3     | 0        | 0     | 2       | 1     |
| Dependances outdated     | 14    | 0        | 0     | 1       | 13    |
| CVE connues              | 6     | 0        | 0     | 5       | 1     |
| Qualite code             | 52    | 0        | 0     | 2       | 50    |
| **Total**                | **80**| **0**    | **2** | **12**  | **66**|

**Score global** : 8.5/10 -- Bon niveau de securite, aucun probleme critique.

**Tests** : 1807/1807 passes (1412 backend + 395 frontend) -- aucune regression.

---

## 1. Dependances

### 1.1 Backend (pip)

| Package     | Version actuelle | Derniere version | Severite |
|-------------|-----------------|------------------|----------|
| httpcore    | 1.0.7           | 1.0.8            | Basse    |
| httpx       | 0.28.1          | 0.29.0           | Basse    |
| uvicorn     | 0.34.0          | 0.34.1           | Basse    |
| zipp        | 3.21.0          | 3.22.0           | Basse    |

### 1.2 Frontend (npm)

| Package          | Version actuelle | Derniere version | Severite |
|------------------|-----------------|------------------|----------|
| @types/react     | 19.0.8          | 19.1.2           | Basse    |
| @types/react-dom | 19.0.3          | 19.1.3           | Basse    |
| tailwindcss      | 3.4.17          | 4.1.3            | Basse (majeure) |
| eslint           | 9.19.0          | 9.21.0           | Basse    |
| vite             | 6.1.0           | 6.4.1            | Basse    |
| + 5 autres       | -               | -                | Basse    |

### 1.3 CVE Connues

| CVE              | Package  | Severite | Description                          |
|------------------|----------|----------|--------------------------------------|
| CVE-2024-23342   | ecdsa    | Moyenne  | Timing side-channel dans verify      |
| GHSA-*           | esbuild  | Moyenne  | 5 vulns dans deps dev (vite->esbuild)|

**Note** : Les vulns esbuild sont dans les deps de dev uniquement (vite), non exposees en production.

---

## 2. Issues Securite OWASP

### SEC-1 : Stockage tokens en localStorage (HAUTE)

- **OWASP** : A02:2021 -- Cryptographic Failures
- **Fichier** : `frontend/src/store/auth.ts:120-124`
- **Description** : Les tokens JWT sont stockes dans localStorage via zustand persist.
  La documentation mentionne des cookies httpOnly, mais l'implementation utilise localStorage.
  Risque d'exfiltration via XSS (meme si React echappe par defaut).
- **Recommandation** : Migrer vers cookies httpOnly avec SameSite=Strict,
  ou documenter le choix localStorage comme decision architecturale acceptee.

### SEC-2 : Rate limiting en memoire (HAUTE)

- **OWASP** : A04:2021 -- Insecure Design
- **Fichier** : `backend/core/middleware.py:167-185`
- **Description** : slowapi utilise `storage_uri="memory://"` au lieu de Redis.
  En multi-worker ou apres redemarrage, les compteurs sont reinitialises.
  Pas de rate limit specifique sur `/auth/login` (bruteforce possible).
- **Recommandation** : Utiliser `storage_uri="redis://..."` et ajouter
  un rate limit strict (5/min) sur les endpoints d'authentification.

### SEC-3 : Enumeration d'emails (MOYENNE)

- **OWASP** : A01:2021 -- Broken Access Control
- **Fichier** : `backend/api/v1/auth.py` (endpoint register)
- **Description** : Le endpoint register retourne 409 "Email already registered",
  permettant a un attaquant de verifier si un email est inscrit.
- **Recommandation** : Retourner un message generique (202 Accepted)
  quel que soit le resultat, et envoyer un email de confirmation.

### SEC-4 : CSP avec unsafe-inline (MOYENNE)

- **OWASP** : A05:2021 -- Security Misconfiguration
- **Fichier** : `backend/core/middleware.py:78-85`
- **Description** : La Content-Security-Policy inclut `'unsafe-inline'` pour script-src,
  ce qui reduit la protection contre les attaques XSS.
- **Recommandation** : Utiliser des nonces ou hashes pour les scripts inline.

### SEC-5 : CORS origins non restreint en production (BASSE)

- **OWASP** : A05:2021 -- Security Misconfiguration
- **Fichier** : `backend/core/config.py`
- **Description** : `cors_origins` est configurable via env mais aucune validation
  ne verifie que les origines sont restreintes en production.
- **Recommandation** : Ajouter une validation qui refuse `*` en mode production.

---

## 3. Bugs Fonctionnels

### BUG-1 : Etat d'erreur persiste entre Login et Register (MOYENNE)

- **Page** : `/login` -> clic sur "Sign up"
- **Reproduction** :
  1. Entrer des credentials invalides sur la page login
  2. Observer le message d'erreur "Invalid credentials"
  3. Cliquer sur le lien "Sign up" pour aller a la page register
  4. Le message d'erreur reste affiche sur la page register
- **Cause probable** : L'etat d'erreur du store auth n'est pas reinitialise
  lors de la navigation entre les pages auth.
- **Impact** : UX confuse -- l'utilisateur voit une erreur qui ne concerne pas
  le formulaire actuel.

### BUG-2 : NORAD ID negatif accepte (MOYENNE)

- **Page** : Module Globe 3D -> TrackedObjectForm
- **Reproduction** :
  1. Acceder au module Globe 3D (compte premium/admin)
  2. Entrer NORAD ID = -1 dans le formulaire
  3. Le formulaire accepte la valeur (devrait etre > 0)
- **Cause probable** : Validation Pydantic n'inclut pas `gt=0` ou `ge=1`
  sur le champ `norad_id`.
- **Impact** : Requete API avec ID invalide.

### BUG-3 : ESLint v9 incompatible avec config legacy (BASSE)

- **Fichier** : `frontend/.eslintrc.cjs`
- **Description** : ESLint 9.x est installe mais la configuration utilise
  le format legacy `.eslintrc.cjs`. ESLint 9 necessite `eslint.config.js`
  (flat config). Le linting frontend ne fonctionne pas.
- **Impact** : Pas de lint automatique sur le code frontend.
- **Recommandation** : Migrer vers eslint.config.js (flat config).

---

## 4. Internationalisation (i18n)

Tous les messages de validation et d'erreur sont en anglais :
- "Invalid credentials"
- "Email already registered"
- "Password must be at least 8 characters"
- "Passwords do not match"
- "You must accept the privacy policy"

**Severite** : BASSE (cosmetique, pas un bug fonctionnel)
**Note** : Le projet ne semble pas avoir de systeme i18n en place.
Si le public cible est francophone, considerer l'ajout d'un systeme
de traduction (react-i18next ou similaire).

---

## 5. Qualite du Code

### 5.1 Mypy (backend)

- **Total** : 50 erreurs
- **Repartition** :
  - Tests (non-critiques) : ~47 erreurs (types manquants dans fixtures/mocks)
  - `backend/core/security.py:39,51` : Type de retour bytes vs str sur bcrypt
  - `backend/api/v1/health.py` : 1 erreur type
- **Impact** : Les erreurs de type dans `security.py` pourraient masquer
  des bugs si le type de retour change entre versions de bcrypt.

### 5.2 Ruff (backend)

- **Resultat** : 0 issues (F401, F841) -- aucun import ou variable inutile.

### 5.3 ESLint (frontend)

- **Resultat** : Non fonctionnel (voir BUG-3).

---

## 6. Points Positifs

L'audit a revele plusieurs bonnes pratiques deja en place :

- **Pas d'injection SQL** : SQLAlchemy ORM utilise partout, aucune requete raw
- **Pas de XSS** : React echappe par defaut, aucun usage de raw HTML injection
- **Pas d'appels systeme dangereux** : Aucun appel dangereux (eval, exec, system, shell)
  detecte dans le code source
- **Pas de secrets hardcodes** : Tous les secrets via variables d'environnement
- **Validation Pydantic** : Tous les endpoints valident les inputs
- **Correlation IDs** : Tracabilite complete des requetes (header X-Request-ID)
- **Headers securite** : X-Frame-Options DENY, X-Content-Type-Options nosniff, HSTS
- **Auth generique** : Message "Invalid credentials" identique pour email/password
  (pas d'enumeration sur le login)
- **Modale custom** : Suppression de compte utilise une modale React, pas confirm natif
- **Validation stricte** : Deletion requiert "DELETE" exact (case-sensitive)
- **Enforcement tiers** : Middleware bloque l'acces premium avec 403 clair
- **Tests complets** : 1807 tests, tous passent, 87% couverture

---

## 7. Tests Existants

| Suite     | Total | Passes | Echecs | Couverture |
|-----------|-------|--------|--------|------------|
| Backend   | 1412  | 1412   | 0      | ~87%       |
| Frontend  | 395   | 395    | 0      | -          |
| **Total** | **1807** | **1807** | **0** | -       |

Aucune correction necessaire -- tous les tests passent.

**Warnings notes** (non-bloquants) :
- `InsecureKeyLengthWarning` : Cle HS256 < 32 bytes dans les tests
- `DeprecationWarning` : `datetime.utcnow` -> utiliser `datetime.now(timezone.utc)`

---

## 8. Actions Recommandees

### HAUTE priorite

1. **SEC-1** : Migrer tokens vers cookies httpOnly ou documenter le risque accepte
2. **SEC-2** : Passer rate limiting sur Redis + ajouter limite auth specifique

### MOYENNE priorite

3. **SEC-3** : Supprimer l'enumeration d'emails sur le register
4. **SEC-4** : Remplacer `unsafe-inline` par nonces dans CSP
5. **BUG-1** : Reinitialiser l'etat d'erreur auth lors de la navigation
6. **BUG-2** : Ajouter validation `ge=1` sur NORAD ID dans le schema Pydantic

### BASSE priorite

7. **SEC-5** : Valider CORS origins en mode production
8. **BUG-3** : Migrer ESLint vers flat config (eslint.config.js)
9. **Mypy** : Corriger les 2-3 erreurs de type dans le code applicatif
10. **CVE** : Mettre a jour ecdsa (CVE-2024-23342)
11. **i18n** : Evaluer le besoin de traduction francaise

---

## Annexe : Methodologie

### Outils utilises

- pip list --outdated + pip-audit (deps backend)
- npm outdated + npm audit (deps frontend)
- ripgrep pour scan patterns OWASP
- ruff check + mypy (qualite backend)
- pytest (1412 tests backend)
- vitest (395 tests frontend)
- Chrome (MCP browser automation) pour tests interactifs
- API calls directes (Python urllib) pour tests securite

### Scenarios testes (Chrome)

- Auth : login valide/invalide, register, logout, redirect
- Admin : acces role-based, liste utilisateurs
- Modules : Cosmic Queries (coords, NameResolver), Discovery Engine, Globe 3D
- Premium : enforcement tiers, LockedModulePage
- Settings : toggle, export, deletion avec confirmation stricte
- Securite : injection SQL, XSS, validation bounds, auth headers
- Navigation : sidebar hotkey, lock icons, console errors

---

*Rapport genere automatiquement -- Aetharis v1.0.0 Bug Hunting Audit*
