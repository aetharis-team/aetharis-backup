# Rapport Bug Hunting - 2026-02-15 - Audit Sequentiel par Couches

**Projet:** Aetharis v1.0.0
**Branche:** feat/debug-infrastructure
**Date:** 2026-02-15
**Methode:** Approche A - Sequentielle par couches

---

## Resume Executif

| Categorie | Count | Severite max |
|-----------|-------|-------------|
| **API routing modules (frontend)** | **1 (4 fichiers)** | **CRITIQUE** |
| Dependances outdated backend | 5 | -- |
| Dependances outdated frontend | 10 | -- |
| CVE backend | 3 | Moyenne |
| CVE frontend | 1 (unique) | Moyenne |
| OWASP backend | 0 | -- |
| Qualite backend (code mort) | 17 | Basse |
| Endpoints sans auth a verifier | 1 | Basse |
| CORS (PATCH manquant) | 1 WARN | Moyenne |
| Debug router en prod | 1 WARN | Basse |
| Frontend securite (statique) | 0 | -- |
| CVE npm (dev-only) | 5 | Basse |
| Console warnings (React Router) | 24 | Basse |
| **TOTAL FINDINGS** | **29 + 24 warnings** | **CRITIQUE** |

**Verdict global :** Le projet Aetharis v1.0.0 presente une posture de securite backend solide
(0 OWASP, auth correcte, headers complets). Le frontend applique une discipline TypeScript
exemplaire (0 `any`, 0 XSS, 0 secret).

Cependant, le debug live Chrome a revele un **bug critique** : le prefix `/modules/` est
manquant dans les 4 fichiers API frontend, rendant **tous les appels modules 404**.
C'est un bug fonctionnel bloquant, pas une vulnerabilite de securite.

Les 3 points d'action prioritaires :
1. **[CRITIQUE]** Corriger le prefix API `/modules/` dans les 4 fichiers api.ts frontend
2. **[HAUTE]** CORS `allow_methods` manque PATCH -- bloque 2 routes en production
3. **[MOYENNE]** Migration `python-jose` -> `PyJWT` (CVE ecdsa sans fix upstream)

---

## Couche 1 : Dependances et CVE

### 1.1 Backend (pip)

**Packages outdated:**

| Package | Version actuelle | Derniere version |
|---------|-----------------|------------------|
| filelock | 3.21.2 | 3.24.0 |
| openai | 2.20.0 | 2.21.0 |
| pip | 24.0 | 26.0.1 |
| platformdirs | 4.7.1 | 4.9.1 |
| pydantic-settings | 2.12.0 | 2.13.0 |

**CVE trouvees:**

| CVE ID | Package | Version | Severite | Description |
|--------|---------|---------|----------|-------------|
| CVE-2024-23342 | ecdsa | 0.19.1 | Moyenne (timing attack) | Attaque Minerva sur courbe P-256 via `SigningKey.sign_digest()`. Fuite du nonce interne pouvant mener a la decouverte de la cle privee. Signatures ECDSA, generation de cles et ECDH affectes. Pas de fix prevu (hors scope du projet python-ecdsa). |
| CVE-2025-8869 | pip | 24.0 | Moyenne (path traversal) | Extraction tar sans verification des liens symboliques si le module tarfile n'implemente pas PEP 706. Fix: pip >= 25.3 ou Python >= 3.12. |
| CVE-2026-1703 | pip | 24.0 | Moyenne (path traversal) | Installation de wheels malveillants : fichiers extraits hors du repertoire d'installation. Traversal limite aux prefixes du repertoire d'installation. Fix: pip >= 26.0. |

**Note:** `ecdsa` est une dependance transitive de `python-jose` (JWT). Le projet python-ecdsa considere les attaques side-channel hors scope et ne prevoit pas de fix. L'impact est attenue si les operations de signature sont effectuees cote serveur dans un environnement securise.

### 1.2 Frontend (npm)

**Packages outdated:**

| Package | Version actuelle | Derniere version |
|---------|-----------------|------------------|
| @types/react | 18.3.28 | 19.2.14 |
| @types/react-dom | 18.3.7 | 19.2.3 |
| @vitejs/plugin-react | 4.7.0 | 5.1.4 |
| eslint | 9.39.2 | 10.0.0 |
| jsdom | 25.0.1 | 28.1.0 |
| react | 18.3.1 | 19.2.4 |
| react-dom | 18.3.1 | 19.2.4 |
| react-router-dom | 6.30.3 | 7.13.0 |
| vite | 6.4.1 | 7.3.1 |
| vitest | 2.1.9 | 4.0.18 |

**CVE trouvees:**

| CVE ID | Package | Version | Severite | Description |
|--------|---------|---------|----------|-------------|
| GHSA-67mh-4wv8-2f99 | esbuild | <= 0.24.2 | Moyenne (CVSS 5.3) | Tout site web peut envoyer des requetes au serveur de developpement et lire les reponses (CWE-346: Origin Validation Error). Dependance transitive via vitest -> vite-node -> vite -> esbuild. Fix: vitest >= 4.0.18 (breaking change majeur). |

**Note:** Les 5 vulnerabilites npm rapportees concernent toutes la meme chaine de dependance : `vitest -> vite-node -> vite -> esbuild` (GHSA-67mh-4wv8-2f99). Il s'agit d'une seule vulnerabilite racine (esbuild) propagee a travers 4 packages dependants. L'impact est limite au serveur de developpement (pas de risque en production). Fix disponible via `vitest@4.0.18` (breaking change majeur v2 -> v4).

### Summary Couche 1

- Total packages outdated backend : **5**
- Total packages outdated frontend : **10**
- Total CVE backend : **3** (critique: 0, haute: 0, moyenne: 3, basse: 0)
- Total CVE frontend : **1 unique** (critique: 0, haute: 0, moyenne: 1, basse: 0) -- 5 entrees npm audit mais 1 seule vulnerabilite racine

---

## Couche 2 : Securite OWASP Backend

### A01:2021 - Broken Access Control

Aucun finding. Aucune ouverture de fichier avec variables utilisateur, aucune construction
de chemin dynamique, aucun envoi de fichier avec chemin non-sanitise.

### A03:2021 - Injection

Aucun finding.

- **Code injection** : Aucune evaluation dynamique de code. Le formula engine utilise
  `asteval.Interpreter(minimal=True)` (`backend/shared/formula_engine.py:83`) -- sandbox
  avec limitation 500 chars et variables read-only.
- **Command injection** : Aucun appel systeme shell dans le code source.
- **SQL injection** : Toutes les requetes passent par SQLAlchemy ORM (parametrise).
  Les seuls `text()` sont des chaines statiques (health check, index).
- **Template injection** : Aucun rendu de template dynamique.

### A07:2021 - Secrets Hardcodes

Aucun finding. Toute la configuration passe par Pydantic Settings / variables d'environnement.
Les correspondances pour credentials en dur sont exclusivement dans les tests (fixtures).

### A08:2021 - Deserialization

Aucun finding. Aucun usage de serialisation binaire non securisee.
La deserialization se fait via `json.loads()` (safe) dans `backend/shared/cache.py:47`
et `backend/shared/llm/client.py:237,247`.

### Observations positives

1. Formula engine sandbox : `asteval.Interpreter(minimal=True)` avec limitations strictes
2. ORM systematique : aucune construction SQL dynamique
3. Pas de fichier I/O dynamique avec chemins utilisateur
4. Secrets via environment uniquement (Pydantic Settings)
5. Sanitization : `CatalogService._sanitize_object_name()` (`backend/modules/cosmic_queries/service.py:48`)

### Summary Couche 2

- A01 findings : **0**
- A03 findings : **0**
- A07 findings : **0**
- A08 findings : **0**
- **Total OWASP : 0 finding**

---

## Couche 3 : Qualite Backend

### Imports non utilises (F401)

| Fichier:Ligne | Import | Module |
|---------------|--------|--------|
| `backend/core/gdpr_service.py:10` | `delete` | `sqlalchemy` |
| `backend/shared/data_sources/health.py:7` | `field` | `dataclasses` |
| `backend/tests/unit/api/test_admin.py:6` | `AsyncMock` | `unittest.mock` |
| `backend/tests/unit/api/test_admin_pipeline.py:15` | `Base` | `backend.core.database` |
| `backend/tests/unit/core/test_gdpr_admin.py:9` | `GDPRService` | `backend.core.gdpr_service` |
| `backend/tests/unit/core/test_pipeline_models.py:7` | `inspect` | `sqlalchemy` |
| `backend/tests/unit/core/test_quotas.py:3` | `pytest` | `pytest` |
| `backend/tests/unit/core/test_rate_limiting.py:3` | `Request` | `fastapi` |
| `backend/tests/unit/core/test_rate_limiting.py:6` | `RateLimitExceeded` | `slowapi.errors` |
| `backend/tests/unit/core/test_rate_limiting.py:7` | `SlowAPIMiddleware` | `slowapi.middleware` |
| `backend/tests/unit/core/test_rate_limiting.py:8` | `get_remote_address` | `slowapi.util` |
| `backend/tests/unit/core/test_rgpd_fields.py:8` | `select` | `sqlalchemy` |
| `backend/tests/unit/core/test_scheduler.py:9` | `AsyncSession` | `sqlalchemy.ext.asyncio` |

**Total : 13** (2 dans le code applicatif, 11 dans les tests)
Tous fixables automatiquement via `ruff check --fix --select=F401`.

### Variables non utilisees (F841)

Aucune variable morte.

### Code unreachable

| Fichier:Ligne | Description |
|---------------|-------------|
| `backend/tests/unit/factories/test_astronomical.py:17` | Subclass of "SpaceObjectFactory" and "SpaceObject" cannot exist: incompatible method signatures |
| `backend/tests/unit/factories/test_astronomical.py:18` | Statement is unreachable (consequence de la ligne 17) |
| `backend/tests/unit/factories/test_astronomical.py:35` | Subclass of "SatelliteFactory" and "Satellite" cannot exist: incompatible method signatures |
| `backend/tests/unit/factories/test_astronomical.py:36` | Statement is unreachable (consequence de la ligne 35) |

**Note :** mypy detecte un conflit de signatures entre les factories Factory Boy et les dataclasses/modeles qu'elles produisent.
Les tests passent a l'execution (runtime), mais mypy considere ces sous-types comme theoriquement impossibles.
A investiguer : les factories declarent probablement des attributs avec des types incompatibles avec les modeles cibles.

### Summary Couche 3

- Imports non utilises : **13** (2 applicatif + 11 tests)
- Variables non utilisees : **0**
- Code unreachable (mypy) : **4** (2 paires dans 1 fichier test)
- **Total : 17 findings**

---

## Couche 4 : Endpoints et Exposition

### Inventaire des routes

#### Routes transversales (backend/api/v1/ + backend/main.py)

| Route | Methode | Fichier:Ligne | Auth | Notes |
|-------|---------|---------------|------|-------|
| `/health/live` | GET | `backend/main.py:86` | Aucune | Liveness probe |
| `/health/ready` | GET | `backend/main.py:90` | Aucune | Readiness probe (DB+Redis) |
| `/api/v1/auth/register` | POST | `backend/api/v1/auth.py:38` | Aucune | Inscription |
| `/api/v1/auth/login` | POST | `backend/api/v1/auth.py:59` | Aucune | Authentification JWT |
| `/api/v1/auth/refresh` | POST | `backend/api/v1/auth.py:83` | Token refresh (validation interne) | Echange refresh token |
| `/api/v1/auth/me` | GET | `backend/api/v1/auth.py:116` | `get_current_user` | Profil utilisateur |
| `/api/v1/auth/export` | GET | `backend/api/v1/auth.py:130` | `get_current_user` | Export RGPD |
| `/api/v1/auth/delete-account` | POST | `backend/api/v1/auth.py:139` | `get_current_user` | Suppression compte |
| `/api/v1/auth/cancel-deletion` | POST | `backend/api/v1/auth.py:151` | `get_current_user_allow_inactive` | Annulation suppression |
| `/api/v1/auth/profile` | PATCH | `backend/api/v1/auth.py:162` | `get_current_user` | Mise a jour profil |
| `/api/v1/debug/client-errors` | POST | `backend/api/v1/debug.py:31` | Aucune | Reception erreurs frontend |
| `/api/v1/admin/users` | GET | `backend/api/v1/admin.py:57` | `_require_admin` | Liste utilisateurs |
| `/api/v1/admin/users/{user_id}/role` | PATCH | `backend/api/v1/admin.py:86` | `_require_admin` | Modifier role |
| `/api/v1/admin/usage/{user_id}` | GET | `backend/api/v1/admin.py:122` | `_require_admin` | Stats usage |
| `/api/v1/admin/pipeline/status` | GET | `backend/api/v1/admin.py:143` | `_require_admin` | Statut pipeline |
| `/api/v1/admin/pipeline/history` | GET | `backend/api/v1/admin.py:157` | `_require_admin` | Historique pipeline |
| `/api/v1/admin/pipeline/trigger/{job_id}` | POST | `backend/api/v1/admin.py:186` | `_require_admin` | Declenchement pipeline |
| `/api/v1/admin/health/sources` | GET | `backend/api/v1/admin.py:212` | `_require_admin` | Sante sources externes |
| `/api/v1/admin/cache/stats` | GET | `backend/api/v1/admin.py:235` | `_require_admin` | Stats cache |
| `/api/v1/admin/cache/clear/{source}` | POST | `backend/api/v1/admin.py:248` | `_require_admin` | Purge cache |
| `/api/v1/admin/gdpr/pending-deletions` | GET | `backend/api/v1/admin.py:265` | `_require_admin` | Suppressions en attente |
| `/api/v1/admin/gdpr/purge/{user_id}` | POST | `backend/api/v1/admin.py:280` | `_require_admin` | Purge forcee utilisateur |
| `/api/v1/formulas` | GET | `backend/api/v1/formulas.py:48` | `get_current_user` | Liste formules |
| `/api/v1/formulas/by-key/{key}/versions` | GET | `backend/api/v1/formulas.py:73` | `get_current_user` | Historique versions |
| `/api/v1/formulas/by-key/{key}/preview` | POST | `backend/api/v1/formulas.py:88` | `get_current_user` | Preview formule |
| `/api/v1/formulas/by-key/{key}/revert` | POST | `backend/api/v1/formulas.py:116` | `require_role(ADMIN)` | Revert formule |
| `/api/v1/formulas/by-key/{key}` | PUT | `backend/api/v1/formulas.py:136` | `require_role(ADMIN)` | Modifier formule |
| `/api/v1/formulas/by-key/{key}` | GET | `backend/api/v1/formulas.py:176` | `get_current_user` | Lire formule |

#### Routes modules (backend/modules/*/router.py, prefix /api/v1/modules/<slug>)

**Cosmic Queries** (prefix: `/api/v1/modules/cosmic-queries`, tier: FREE)

| Route | Methode | Fichier:Ligne | Auth | Notes |
|-------|---------|---------------|------|-------|
| `.../catalogs` | GET | `cosmic_queries/router.py:60` | `get_current_user` | Liste catalogues |
| `.../resolve/{name}` | GET | `cosmic_queries/router.py:71` | `get_current_user` | Resolution objet |
| `.../query/multi` | GET | `cosmic_queries/router.py:88` | `get_current_user` | Multi-catalogue |
| `.../query/{catalog_name}` | GET | `cosmic_queries/router.py:107` | `get_current_user` | Query catalogue |
| `.../crossmatch` | GET | `cosmic_queries/router.py:129` | `get_current_user` | Crossmatch |
| `.../anomalies` | POST | `cosmic_queries/router.py:163` | `get_current_user` | Detection anomalies |
| `.../anomalies/interpret` | POST | `cosmic_queries/router.py:183` | `get_current_user` | Interpretation LLM |
| `.../llm/status` | GET | `cosmic_queries/router.py:198` | `get_current_user` | Statut LLM |
| `.../history` | GET | `cosmic_queries/router.py:212` | `get_current_user` | Historique requetes |
| `.../history/{entry_id}/favorite` | POST | `cosmic_queries/router.py:227` | `get_current_user` | Toggle favori |
| `.../saved-queries` | GET | `cosmic_queries/router.py:250` | `get_current_user` | Requetes sauvegardees |
| `.../saved-queries` | POST | `cosmic_queries/router.py:264` | `get_current_user` | Sauvegarder requete |
| `.../saved-queries/{query_id}` | DELETE | `cosmic_queries/router.py:282` | `get_current_user` | Supprimer requete |

**Discovery Engine** (prefix: `/api/v1/modules/discovery-engine`, tier: FREE)

| Route | Methode | Fichier:Ligne | Auth | Notes |
|-------|---------|---------------|------|-------|
| `.../rules` | GET | `discovery_engine/router.py:81` | `get_current_user` | Liste regles |
| `.../rules` | POST | `discovery_engine/router.py:92` | `get_current_user` | Creer regle |
| `.../rules/{rule_id}/toggle` | POST | `discovery_engine/router.py:111` | `get_current_user` | Toggle regle |
| `.../rules/{rule_id}` | DELETE | `discovery_engine/router.py:125` | `get_current_user` | Supprimer regle |
| `.../scan` | POST | `discovery_engine/router.py:140` | `get_current_user` | Scanner region |
| `.../pois` | GET | `discovery_engine/router.py:261` | `get_current_user` | Liste POIs |
| `.../pois/{poi_id}` | GET | `discovery_engine/router.py:282` | `get_current_user` | Detail POI |
| `.../pois/batch` | POST | `discovery_engine/router.py:296` | `get_current_user` | Batch creation |
| `.../pois/{poi_id}/status` | POST | `discovery_engine/router.py:335` | `get_current_user` | MAJ statut POI |
| `.../pois/{poi_id}/interpret` | POST | `discovery_engine/router.py:349` | `get_current_user` | Interpretation POI |
| `.../pois/{poi_id}` | DELETE | `discovery_engine/router.py:389` | `get_current_user` | Supprimer POI |
| `.../stats` | GET | `discovery_engine/router.py:404` | `get_current_user` | Statistiques |

**Launch Risk** (prefix: `/api/v1/modules/launch-risk`, tier: PREMIUM)

| Route | Methode | Fichier:Ligne | Auth | Notes |
|-------|---------|---------------|------|-------|
| `.../sites` | GET | `launch_risk/router.py:50` | `get_current_user` | Sites de lancement |
| `.../sites/{name}` | GET | `launch_risk/router.py:62` | `get_current_user` | Detail site |
| `.../orbits` | GET | `launch_risk/router.py:77` | `get_current_user` | Orbites cibles |
| `.../orbits/{name}` | GET | `launch_risk/router.py:89` | `get_current_user` | Detail orbite |
| `.../tle/categories` | GET | `launch_risk/router.py:104` | `get_current_user` | Categories TLE |
| `.../tle/{category}` | GET | `launch_risk/router.py:112` | `get_current_user` | Donnees TLE |
| `.../spacetrack/status` | GET | `launch_risk/router.py:138` | `get_current_user` | Statut SpaceTrack |
| `.../spacetrack/objects` | GET | `launch_risk/router.py:152` | `get_current_user` | Objets SpaceTrack |
| `.../orbital-data` | GET | `launch_risk/router.py:177` | `get_current_user` | Donnees orbitales |
| `.../data-sources/status` | GET | `launch_risk/router.py:225` | `get_current_user` | Statut sources |
| `.../assess` | POST | `launch_risk/router.py:251` | `get_current_user` | Evaluation risque |

**Globe 3D** (prefix: `/api/v1/modules/globe-3d`, tier: PREMIUM)

| Route | Methode | Fichier:Ligne | Auth | Notes |
|-------|---------|---------------|------|-------|
| `.../czml` | POST | `globe_3d/router.py:47` | `get_current_user` | Generation CZML |
| `.../ground-track/{norad_id}` | GET | `globe_3d/router.py:64` | `get_current_user` | Ground track |
| `.../visibility` | POST | `globe_3d/router.py:78` | `get_current_user` | Visibilite satellite |
| `.../orbital-info/{norad_id}` | GET | `globe_3d/router.py:93` | `get_current_user` | Info orbitale |
| `.../views` | GET | `globe_3d/router.py:108` | `get_current_user` | Vues sauvegardees |
| `.../views` | POST | `globe_3d/router.py:120` | `get_current_user` | Creer vue |
| `.../views/{view_id}` | GET | `globe_3d/router.py:133` | `get_current_user` | Detail vue |
| `.../views/{view_id}` | PUT | `globe_3d/router.py:146` | `get_current_user` | Modifier vue |
| `.../views/{view_id}` | DELETE | `globe_3d/router.py:160` | `get_current_user` | Supprimer vue |
| `.../tracked` | GET | `globe_3d/router.py:175` | `get_current_user` | Objets suivis |
| `.../tracked` | POST | `globe_3d/router.py:187` | `get_current_user` | Suivre objet |
| `.../tracked/{tracked_id}` | PUT | `globe_3d/router.py:200` | `get_current_user` | MAJ objet suivi |
| `.../tracked/{tracked_id}` | DELETE | `globe_3d/router.py:214` | `get_current_user` | Arreter suivi |
| `.../tracked/czml` | POST | `globe_3d/router.py:226` | `get_current_user` | CZML objets suivis |

### Routes sans authentification

| Route | Methode | Fichier:Ligne | Intentionnel ? | Risque |
|-------|---------|---------------|----------------|--------|
| `/health/live` | GET | `backend/main.py:86` | Oui | Aucun -- liveness probe standard K8s |
| `/health/ready` | GET | `backend/main.py:90` | Oui | Faible -- expose etat DB/Redis (healthy/degraded) mais pas de details sensibles |
| `/api/v1/auth/register` | POST | `backend/api/v1/auth.py:38` | Oui | Faible -- endpoint public necessaire. Rate limiting actif (slowapi). Pas de CAPTCHA cote backend |
| `/api/v1/auth/login` | POST | `backend/api/v1/auth.py:59` | Oui | Faible -- messages d'erreur generiques (401). Login ne revele pas l'existence d'un email |
| `/api/v1/auth/refresh` | POST | `backend/api/v1/auth.py:83` | Oui | Aucun -- valide le refresh token en interne avant emission |
| `/api/v1/debug/client-errors` | POST | `backend/api/v1/debug.py:31` | Partiellement | [WARN] Pas d'auth. Renvoie 404 en production, mais le routeur est quand meme monte. Un attaquant peut envoyer des payloads JSON arbitraires en dev/staging. Pas de rate limiting specifique au-dela du global |

**Routes a risque zero non-authentifiees :** 0 finding critique
**Points d'attention :** 1 (debug/client-errors)

### Configuration CORS

- **allow_origins:** `settings.cors_origins` (computed depuis `cors_origins_str`)
  - Valeur par defaut : `["http://localhost:5173", "http://localhost:3000"]`
  - Configurable par variable d'environnement `CORS_ORIGINS_STR`
  - Fichier : `backend/core/config.py:35-36` + `backend/core/config.py:68-71`
- **allow_methods:** `["GET", "POST", "PUT", "DELETE", "OPTIONS"]`
  - PATCH absent alors qu'il est utilise par `/api/v1/auth/profile` et `/api/v1/admin/users/{id}/role`
- **allow_credentials:** `True`
- **allow_headers:** `["Content-Type", "Authorization", "X-API-Key", "X-Request-ID"]`
- **Fichier:Ligne:** `backend/core/middleware.py:197-203`

**Evaluation : [WARN]**
1. [OK] `allow_origins` n'est PAS `"*"` -- pas de wildcard, origines explicites
2. [OK] `allow_credentials: True` est valide car `allow_origins` n'est pas `"*"`
3. [WARN] `PATCH` est absent de `allow_methods` alors que 2 routes l'utilisent (`/auth/profile`, `/admin/users/{id}/role`). En production, les requetes PATCH seront bloquees par les preflight CORS du navigateur
4. [OK] Les headers autorises sont pertinents et restrictifs
5. [NOTE] La configuration depend de la variable d'environnement `CORS_ORIGINS_STR` en production -- verifier que l'URL de production y est listee

### Routes debug/admin

| Route | Protection | Desactive en prod ? | Risque |
|-------|-----------|---------------------|--------|
| `/api/v1/debug/client-errors` | Aucune auth | Oui (renvoie 404 si `app_env == "production"`) | [WARN] Le routeur est toujours monte en production. La protection est applicative (if/404), pas au niveau du montage. Un attaquant ne peut pas exploiter l'endpoint, mais le path existe et est detectable (404 specifique vs 405 pour path inexistant) |
| `/api/v1/admin/users` | `_require_admin` (role ADMIN) | N/A (toujours actif) | [OK] Protection correcte |
| `/api/v1/admin/users/{id}/role` | `_require_admin` | N/A | [OK] + protection contre auto-demotion |
| `/api/v1/admin/usage/{id}` | `_require_admin` | N/A | [OK] |
| `/api/v1/admin/pipeline/status` | `_require_admin` | N/A | [OK] |
| `/api/v1/admin/pipeline/history` | `_require_admin` | N/A | [OK] |
| `/api/v1/admin/pipeline/trigger/{id}` | `_require_admin` | N/A | [OK] Action privilegiee bien protegee |
| `/api/v1/admin/health/sources` | `_require_admin` | N/A | [OK] |
| `/api/v1/admin/cache/stats` | `_require_admin` | N/A | [OK] |
| `/api/v1/admin/cache/clear/{source}` | `_require_admin` | N/A | [OK] Action destructive bien protegee |
| `/api/v1/admin/gdpr/pending-deletions` | `_require_admin` | N/A | [OK] |
| `/api/v1/admin/gdpr/purge/{user_id}` | `_require_admin` | N/A | [OK] Action destructive bien protegee |
| `/api/v1/formulas/by-key/{key}/revert` | `require_role(ADMIN)` | N/A | [OK] |
| `/api/v1/formulas/by-key/{key}` (PUT) | `require_role(ADMIN)` | N/A | [OK] |

### Analyse complementaire

#### Securite des headers (middleware)
- `backend/core/middleware.py:70-98` -- `SecurityHeadersMiddleware`
- X-Content-Type-Options: nosniff [OK]
- X-Frame-Options: DENY [OK]
- Referrer-Policy: strict-origin-when-cross-origin [OK]
- Permissions-Policy: geolocation=(), microphone=(), camera=() [OK]
- HSTS: max-age=31536000; includeSubDomains (production only) [OK]
- CSP: configure pour Cesium + Google Fonts, connect-src 'self' [OK]
- [OK] Les headers de securite sont complets et bien configures

#### Protection tier (middleware)
- `backend/core/middleware.py:101-164` -- `TierEnforcementMiddleware`
- Les modules PREMIUM (launch_risk, globe_3d) sont proteges au niveau middleware
- Un utilisateur avec role "user" recoit 403 sur les modules PREMIUM
- Les quotas sont verifies et incrementes (si usage_tracker est actif)
- [OK] La protection tier est correctement implementee

#### Mecanisme d'authentification
- `backend/core/deps.py:52-93` -- `get_current_user`
- Support double : JWT Bearer token ET API Key (header X-API-Key)
- Les utilisateurs inactifs sont bloques (403) sauf sur `cancel-deletion`
- [NOTE] `_resolve_api_key` (deps.py:96-107) itere sur TOUTES les cles actives pour comparaison -- performance O(n) sur le nombre de cles API actives. Pas un probleme de securite mais une consideration de scalabilite
- [OK] La verification des API keys utilise `hmac.compare_digest` (timing-safe)

### Summary Couche 4

- **Total routes : 78** (28 transversales + 13 cosmic_queries + 12 discovery_engine + 11 launch_risk + 14 globe_3d)
- **Routes sans auth : 6** (intentionnel : 5, a verifier : 1)
  - Intentionnel : /health/live, /health/ready, /auth/register, /auth/login, /auth/refresh
  - A verifier : /debug/client-errors (pas d'auth, protection applicative seulement)
- **CORS : [WARN]** -- PATCH manquant dans allow_methods (2 routes PATCH existent)
- **Debug endpoints : protege** (404 en production, mais routeur toujours monte)
- **Admin endpoints : [OK]** (tous proteges par `_require_admin` ou `require_role(ADMIN)`)
- **Headers securite : [OK]** (complet, HSTS en production)
- **Tier enforcement : [OK]** (PREMIUM verifie en middleware)
- **Total findings : 2 WARN, 0 CRITIQUE**
  - WARN-4.1 : PATCH absent de CORS allow_methods
  - WARN-4.2 : Debug router monte en production (endpoint inactif mais path detectable)

---

## Couche 5 : Frontend Securite et Qualite

### Patterns XSS

| Fichier:Ligne | Pattern | Sanitise ? | Risque |
|---------------|---------|-----------|--------|

Aucun pattern XSS detecte. Les 3 patterns recherches (React dangerouslySet*, innerHTML, doc.write)
retournent 0 occurrence. Le frontend utilise exclusivement le rendering React standard
avec echappement automatique. [OK]

### Logs de debug residuels

| Fichier:Ligne | Type | Contexte |
|---------------|------|----------|
| `shared/utils/errorReporter.ts:23` | `console.error` | Utility de reporting d'erreurs global -- **attendu** |
| `shared/components/ErrorBoundary.tsx:24` | `console.error` | React Error Boundary componentDidCatch -- **attendu** |
| `shared/utils/apiInterceptor.ts:35` | `console.warn` | Erreur reseau dans l'intercepteur API -- **attendu** |
| `shared/utils/apiInterceptor.ts:56` | `console.debug` | Log de requete HTTP, garde par `import.meta.env.DEV` -- **attendu** |

**Total : 4 occurrences dans 3 fichiers**

[OK] Tous les usages de console sont dans des utilitaires dedies (error reporting, API interceptor,
error boundary). Aucun `console.log` sauvage dans les composants ou les services.
Le `console.debug` de l'apiInterceptor est correctement protege par un guard `import.meta.env.DEV`
et ne sera pas emis en production.

### Secrets dans le code

| Fichier:Ligne | Type | Valeur (masquee) |
|---------------|------|------------------|

Aucun secret detecte :
- Aucune URL avec credentials embeddees
- Aucune API key / token / secret hardcode
- Aucun pattern Bearer token statique
- Aucune cle OpenAI (sk-...) ou Google (AIza...)
- Les variables d'environnement utilisent correctement `import.meta.env.VITE_*` [OK]

### Types non stricts

**Fichiers avec 3+ usages de `any` en tant que type TypeScript :**

| Fichier | Count `any` (type) | Count `ts-ignore` |
|---------|-------------------|-------------------|

Aucun fichier ne contient de type `any` TypeScript.

**Detail de l'analyse :**
- 0 occurrence de `: any`, `<any>`, `any[]`, `as any`, `Record<string, any>`, `Promise<any>`
- 0 occurrence de `@ts-ignore`
- 0 occurrence de `@ts-expect-error`
- Les 9 occurrences du mot "any" dans le frontend sont :
  - 6x attribut HTML `step="any"` (valeur valide pour input type number)
  - 2x `expect.any(Object)` dans les tests (API Jest standard)
  - 1x `step="any"` dans POIsTab.tsx

**Total : 0 `any` type, 0 `ts-ignore/ts-expect-error`** [OK]

Le projet applique une discipline TypeScript stricte exemplaire.

### CVE npm

| Severite | Package | Description |
|----------|---------|-------------|
| moderate | `esbuild` <=0.24.2 | Permet a un site web d'envoyer des requetes au serveur de dev et lire la reponse (GHSA-67mh-4wv8-2f99) |
| moderate | `vite` 0.11.0 - 6.1.6 | Depend de la version vulnerable d'esbuild |
| moderate | `@vitest/mocker` <=3.0.0-beta.4 | Depend de la version vulnerable de vite |
| moderate | `vite-node` <=2.2.0-beta.2 | Depend de la version vulnerable de vite |
| moderate | `vitest` 0.0.1 - 3.0.0-beta.4 | Depend des versions vulnerables de vite, vite-node, @vitest/mocker |

**5 vulnerabilites de severite moderate** -- toutes dans la chaine de dev (vitest/vite/esbuild).
Aucune n'affecte le bundle de production. Le fix est `npm audit fix --force` (breaking change vers vitest 4.x).

### Summary Couche 5

- Patterns XSS : **0**
- Logs debug residuels : **4** (tous dans des utilitaires dedies, aucun sauvage)
- Fichiers avec `any` excessif : **0** (aucun type `any` dans le code)
- `ts-ignore` / `ts-expect-error` : **0**
- Secrets trouves : **0**
- CVE npm : **5 moderate** (dev-only, chaine vitest/vite/esbuild)
- **Total : 5 findings** (tous de severite basse, impact dev-only)

---

## Couche 6 : Debug Live Chrome

### [CRITIQUE] Bug API Routing -- prefix /modules/ manquant

Les 4 modules frontend utilisent un BASE path incorrect dans leur client API :

| Fichier | BASE actuel | BASE attendu |
|---------|-------------|-------------|
| `frontend/src/modules/cosmic-queries/api.ts:31` | `/cosmic-queries` | `/modules/cosmic-queries` |
| `frontend/src/modules/discovery-engine/api.ts:25` | `/discovery-engine` | `/modules/discovery-engine` |
| `frontend/src/modules/launch-risk/api.ts:20` | `/launch-risk` | `/modules/launch-risk` |
| `frontend/src/modules/globe-3d/api.ts:25` | `/globe-3d` | `/modules/globe-3d` |

**Impact :** Avec `apiClient.baseURL = "/api/v1"`, toutes les requetes modules sont envoyees a
`/api/v1/<module>/...` au lieu de `/api/v1/modules/<module>/...`. Le backend renvoie 404.

**Confirme en live :** `GET /api/v1/cosmic-queries/catalogs` -> 404 (x2 via TanStack Query retry)
tandis que `GET /api/v1/modules/cosmic-queries/catalogs` -> 200 avec les donnees.

**Fix :** Ajouter le prefix `/modules` dans chaque fichier api.ts de module.

### Erreurs console

- **24 warnings React Router v6 deprecation** (v7_startTransition, v7_relativeSplatPath)
  - Emis a chaque navigation (login -> modules -> changement de page)
  - Source : `react-router-dom.js:4435`
  - Impact : bruit dans la console, aucun impact fonctionnel
  - Lie a la migration react-router-dom 6 -> 7 (deja identifie en Couche 1)
- **0 erreur JavaScript** (aucun crash, aucune exception non geree)

### Requetes reseau

| Requete | Methode | Status | Notes |
|---------|---------|--------|-------|
| `/api/v1/auth/login` | POST | 200 | [OK] Login fonctionnel |
| `/api/v1/auth/me` | GET | 200 | [OK] Session validee apres login |
| `/api/v1/cosmic-queries/catalogs` | GET | 404 | [BUG] Prefix /modules/ manquant |
| `/api/v1/cosmic-queries/catalogs` | GET | 404 | [BUG] Retry TanStack Query (meme erreur) |

Aucune requete reseau echouee en dehors du bug de routing modules.
Le flow d'authentification (login + refresh token) fonctionne correctement.

### Headers securite (verifies en live)

| Header | Valeur | Statut |
|--------|--------|--------|
| X-Content-Type-Options | nosniff | [OK] |
| X-Frame-Options | DENY | [OK] |
| Referrer-Policy | strict-origin-when-cross-origin | [OK] |
| Permissions-Policy | geolocation=(), microphone=(), camera=() | [OK] |
| Content-Security-Policy | default-src 'self'; script/style/font/img/worker/connect configures | [OK] |
| X-Request-ID | UUID present sur chaque reponse | [OK] |
| Strict-Transport-Security | Absent en dev (normal, active en production) | [OK] |

**CORS PATCH confirme en live :** Preflight OPTIONS avec `Access-Control-Request-Method: PATCH`
renvoie 400 Bad Request. Le header `access-control-allow-methods` ne contient pas PATCH.
Confirme le finding WARN-4.1.

### Composants React et UI

- **Tier enforcement** : Module Premium (Launch Risk) affiche correctement un ecran de verrouillage
  pour les utilisateurs gratuits, sans faire d'appel API. [OK]
- **Cookie banner** : Present en bas de page, message RGPD correct. [OK]
- **i18n** : Interface en francais, traductions coherentes. [OK]
- **Navigation** : Sidebar avec les 4 modules, navigation fluide. [OK]

### Summary Couche 6

- **1 bug CRITIQUE** : prefix /modules/ manquant dans les 4 fichiers api.ts des modules
- **1 WARN confirme** : CORS PATCH bloque en preflight (confirme WARN-4.1)
- **24 warnings console** : deprecations React Router v6 (noise, pas de risque)
- **Headers securite** : complets et corrects
- **0 erreur JS, 0 crash, 0 requete reseau parasite**

---

## Actions Recommandees

### [CRITIQUE] -- Action immediate

0. **Corriger le prefix API /modules/ dans les 4 fichiers api.ts frontend**
   - `frontend/src/modules/cosmic-queries/api.ts:31` : `"/cosmic-queries"` -> `"/modules/cosmic-queries"`
   - `frontend/src/modules/discovery-engine/api.ts:25` : `"/discovery-engine"` -> `"/modules/discovery-engine"`
   - `frontend/src/modules/launch-risk/api.ts:20` : `"/launch-risk"` -> `"/modules/launch-risk"`
   - `frontend/src/modules/globe-3d/api.ts:25` : `"/globe-3d"` -> `"/modules/globe-3d"`
   - Impact : TOUS les appels API modules sont en 404 -- aucune fonctionnalite module ne marche
   - Fix : 4 lignes a modifier + mettre a jour les tests correspondants (api.test.ts)

### [HAUTE] -- Action cette semaine

1. **Ajouter PATCH a CORS allow_methods** (`backend/core/middleware.py:201`)
   - Bug fonctionnel : les requetes PATCH `/auth/profile` et `/admin/users/{id}/role` sont bloquees en production par les preflight CORS
   - Fix : ajouter `"PATCH"` a la liste `allow_methods`

2. **Mettre a jour pip** (24.0 -> 26.0.1)
   - 2 CVE moyennes (path traversal) corrigees
   - Fix : `pip install --upgrade pip`

### [MOYENNE] -- Action ce sprint

3. **Planifier la migration python-jose -> PyJWT + cryptography**
   - CVE-2024-23342 sur ecdsa (dependance transitive de python-jose) sans fix upstream
   - PyJWT + cryptography n'utilise pas python-ecdsa

4. **Conditionner le montage du debug router** (`backend/main.py:83`)
   - Monter le router uniquement si `app_env != "production"` au lieu de renvoyer 404 au niveau endpoint
   - Supprime le path detectable en production

5. **Nettoyer les imports morts dans le code applicatif** (2 fichiers)
   - `backend/core/gdpr_service.py:10` -- `delete` de sqlalchemy
   - `backend/shared/data_sources/health.py:7` -- `field` de dataclasses
   - Investiguer si `delete` dans gdpr_service signale du code mort plus large

### [BASSE] -- Backlog

6. **Nettoyer les imports morts dans les tests** (11 occurrences)
   - Fix automatique : `ruff check backend/tests/ --fix --select=F401`

7. **Investiguer les warnings mypy Factory Boy** (`backend/tests/unit/factories/test_astronomical.py`)
   - Conflit de signatures entre factories et modeles cibles
   - 4 warnings unreachable (2 paires)

8. **Evaluer la migration frontend** (React 18 -> 19, react-router-dom 6 -> 7, vitest 2 -> 4)
   - 10 packages outdated dont plusieurs breaking changes majeurs
   - Planifier en phase dediee (non urgent)

9. **Mettre a jour vitest** pour corriger la CVE esbuild (GHSA-67mh-4wv8-2f99)
   - Impact dev-only, mais le fix (vitest 4.x) est un breaking change
   - A combiner avec l'evaluation migration frontend (point 8)
