# Bug Hunting Report -- 2026-02-15 (Deep Security Scan)

> Scan securite approfondi via /bug-pipeline. OWASP + analyse ciblee + frontend.

## Resume Executif

- **Scope** : backend/ complet (79 endpoints) + frontend/src/ (182 fichiers TS/TSX)
- **Findings** : 6 nouveaux (0 CRITIQUE, 2 HAUT, 3 MOYEN, 1 BAS)
- **CVE** : 0 / 126 deps (pip-audit clean)
- **Packages outdated** : 0 (pip list --outdated clean)
- **OWASP** : 7 categories scannees, 0 finding CRITIQUE
- **Posture globale** : Solide. Bonnes pratiques en place, quelques manques de defense en profondeur.

## 1. Analyse Dependances

| Metrique | Valeur |
|----------|--------|
| Packages scannes | 126 |
| CVE detectees | 0 |
| Packages outdated | 0 |

[OK] Aucune vulnerabilite connue. Toutes les dependances sont a jour.

## 2. Scan OWASP (7 categories)

### A01:2021 -- Broken Access Control
[OK] Pas de path traversal. Tous les endpoints proteges par auth decorators.

### A02:2021 -- Cryptographic Failures
[OK] bcrypt pour passwords, sha256 pour API keys, secrets.token_hex pour generation. Pas de MD5/SHA1/ECB.

### A03:2021 -- Injection
[OK] Pas de eval/exec/os.system/subprocess shell=True. SQLAlchemy ORM exclusif.

### A05:2021 -- Security Misconfiguration
[OK] debug=False par defaut. CORS valide par validator. Headers securite complets.

**INFO** : Endpoint debug sans auth, mais double-gate (non monte en prod + 404).
**INFO** : Credentials DB par defaut dans config, surcharge par env vars.

### A07:2021 -- Authentication Failures
[OK] Timing-safe API key verification.

**INFO** : Secret JWT dev par defaut, bloque en prod par validator.
**HAUT** : expires_at non verifie -> F-009.

### A08:2021 -- Data Integrity
[OK] Pas de deserialization dangereuse.

### A10:2021 -- SSRF
[OK] Requetes HTTP uniquement vers URLs hardcodees.

## 3. Analyse Ciblee

### 3.1 Formula Engine Sandbox
[OK] Interpreter(minimal=True), limite 500 chars, variables read-only.

### 3.2 LLM Prompt Injection
[CONCERN] Dict details injecte sans echappement. Schema accepte dict libre. -> F-013

### 3.3 CSRF Protection
[OK] Bearer token + cookie scope + SameSite=Lax.

### 3.4 Request Size Limits
[CONCERN] Aucune limite body size configuree. -> F-011

### 3.5 API Key Rotation
[CONCERN] expires_at jamais verifie a l'auth. -> F-009

### 3.6 Session Revocation
[CONCERN] Pas de token blacklist. Access token valide 30min apres logout. -> F-012

### 3.7 Audit Logging Admin
[CONCERN] Actions admin sans log d'audit structure. -> F-010

## 4. Code Mort et Qualite

### 4.1 Ruff
- 3 TC002 dans les tests (meme type que F-006 resolved)
- [OK] Backend clean

### 4.2 Mypy
- 0 code unreachable
- Faux positifs mypy (stubs pyjwt/redis obsoletes)
- [OK] Pas de code mort

## 5. Scan Frontend (182 fichiers)

| Pattern | Occurrences | Verdict |
|---------|-------------|---------|
| console.* | 4 | [OK] error handlers / dev mode |
| : any | 0 | [OK] |
| TODO/FIXME/HACK | 0 | [OK] |
| XSS unsafe HTML | 0 | [OK] |
| eslint-disable | 1 | [OK] justifie |
| Secrets hardcodes | 0 | [OK] |
| eval / Function | 0 | [OK] |

Finding : apiInterceptor.ts:35 console.warn non conditionnel -> F-014

## 6. Findings

### F-009 -- API key expires_at non verifie [HAUT]

- **Severite** : HAUT | **OWASP** : A07:2021
- **Fichier** : backend/core/deps.py:96-107
- **Description** : _resolve_api_key filtre is_active=True mais ignore expires_at
- **Recommandation** : Ajouter filtre SQL sur expires_at
- **Effort** : Faible

### F-010 -- Audit logging admin absent [HAUT]

- **Severite** : HAUT | **OWASP** : A09:2021
- **Fichier** : backend/api/v1/admin.py
- **Description** : Changement de role (L86), cache clear (L248), GDPR purge (L280) sans log d'audit
- **Recommandation** : Ajouter logger.info AUDIT structure
- **Effort** : Faible

### F-011 -- Limite taille request body absente [MOYEN]

- **Severite** : MOYEN | **OWASP** : A05:2021
- **Fichier** : backend/core/middleware.py, backend/gunicorn.conf.py
- **Description** : Pas de limite body size globale. Vecteur DoS.
- **Recommandation** : limit_request_body gunicorn + middleware + max_length Pydantic
- **Effort** : Faible-Moyen

### F-012 -- JWT blacklist/revocation absent [MOYEN]

- **Severite** : MOYEN | **OWASP** : A07:2021
- **Fichier** : backend/core/security.py, backend/core/deps.py
- **Description** : Pas de revocation JWT. Access token valide 30min apres logout.
- **Mitigation** : is_active verifie en DB a chaque requete.
- **Recommandation** : Reduire TTL ou ajouter jti + blacklist Redis.
- **Effort** : Moyen-Eleve

### F-013 -- LLM prompt input non valide [MOYEN]

- **Severite** : MOYEN | **OWASP** : A03:2021
- **Fichier** : backend/shared/llm/agents.py:135, cosmic_queries/schemas.py:55
- **Description** : Schema anomaly accepte dict[str, Any] sans validation
- **Recommandation** : Typer strictement le schema + echappement uniforme
- **Effort** : Faible-Moyen

### F-014 -- console.warn sans garde DEV [BAS]

- **Severite** : BAS | **Source** : Frontend scan
- **Fichier** : frontend/src/shared/utils/apiInterceptor.ts:35
- **Description** : console.warn en production
- **Recommandation** : Wrapper dans if (import.meta.env.DEV)
- **Effort** : Trivial

## 7. Points Positifs Securite

1. Auth systematique (JWT Bearer + API key)
2. Headers securite complets (HSTS, CSP, X-Frame-Options, nosniff)
3. Rate limiting global + per-route
4. Timing-safe API key comparison
5. Exception handler global sans stack traces
6. Cookie refresh scope + SameSite=Lax
7. Formula engine sandbox (asteval minimal=True)
8. Frontend : 0 any, 0 XSS, 0 secrets
9. Validation Pydantic avec contraintes
10. Tier enforcement middleware

## 8. Verification Checklist

- [x] 7 categories OWASP scannees
- [x] pip-audit (0 CVE)
- [x] pip list --outdated (0 outdated)
- [x] Findings dedupliques vs F-001 a F-008
- [x] Frontend scan (182 fichiers)
- [x] Ruff check complet
- [x] Mypy warn-unreachable
- [x] Analyse ciblee 7 domaines
- [x] Matrice de couverture synchronisee (+1 route /logout)
