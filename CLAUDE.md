# CLAUDE.md - Aetharis v1.0.0

Plateforme spatiale modulaire. Stack: FastAPI REST + React/TypeScript + PostgreSQL/Redis.

## Quick Start

```bash
python3 dev.py                                          # Full stack (recommended)

# Or manually:
docker compose up -d                                    # Postgres + Redis
pip install -e ".[dev]"                                 # Backend deps
python3 -m pytest backend/tests/ -x --tb=short          # Tests
python3 -m ruff check backend/                           # Lint
python3 -m mypy backend/                                 # Types
```

## Architecture

- `backend/core/` -- Config, database, auth, middleware, module system
- `backend/modules/` -- 4 modules domaine (cosmic_queries, discovery_engine, launch_risk, globe_3d)
- `backend/api/v1/` -- Endpoints transversaux (auth, users, admin, formulas)
- `backend/shared/` -- Data sources, external catalogs, orbital, LLM, cache, formula engine
- `backend/tests/` -- pytest + Factory Boy, structure miroir du code
- `frontend/src/` -- React + TypeScript + Tailwind + Zustand + TanStack Query

## Conventions

- TDD strict : tests AVANT code
- Conventional commits : feat: / fix: / chore: / docs: / refactor: / test:
- Python 3.12+, mypy strict, ruff
- Pas d'emojis (utiliser [OK], [WARN], [TODO])
- Repondre en francais quand l'utilisateur ecrit en francais

## Type Safety

- `# type: ignore` doit TOUJOURS specifier un code erreur (ex: `# type: ignore[assignment]`) + justification en commentaire
- Ne JAMAIS commenter ou desactiver les steps CI (mypy, tsc build, baselines)
- Baselines de suppressions de types (ne pas depasser sans justification) :
  - Backend `# type: ignore` : 36 (hors tests)
  - Frontend `@ts-expect-error` : 0 (hors tests)
- Si une suppression est necessaire, ajouter un commentaire expliquant pourquoi et reduire la baseline quand possible

## Debugging

### Scripts CLI (scripts/debug/)

| Script | Usage | Description |
|--------|-------|-------------|
| `debug-health.sh` | `./scripts/debug/debug-health.sh` | Verifie API, PostgreSQL, Redis |
| `debug-logs.sh` | `./scripts/debug/debug-logs.sh --level ERROR --last 5m` | Recherche dans les logs |
| `debug-api.sh` | `./scripts/debug/debug-api.sh GET /health/live` | Test endpoint avec details complets |
| `debug-db.sh` | `./scripts/debug/debug-db.sh tables` | Diagnostics PostgreSQL |
| `debug-trace.sh` | `./scripts/debug/debug-trace.sh <correlation-id>` | Trace un ID de correlation |

### Workflow de debug standard

1. `debug-health.sh` -- verifier que les services tournent
2. `debug-logs.sh --level ERROR --last 5m` -- chercher les erreurs recentes
3. `debug-trace.sh <correlation-id>` -- tracer une requete specifique
4. `debug-api.sh GET /api/v1/...` -- reproduire le probleme
5. `debug-db.sh last <table>` -- verifier les donnees

### Conventions logging

- Correlation ID : propage via ContextVar, present dans chaque log et chaque reponse d'erreur
- Header : `X-Request-ID` (response) -- utiliser pour tracer les requetes
- Logs JSON en production, pretty-print en dev
- Pattern de log : `METHOD /path STATUS DURATIONms`

### VS Code

- `scripts/start-debug.sh` -- lance uvicorn avec debugpy (port 5678)
- `.vscode/launch.json` : FastAPI Debug, Chrome Frontend, Full Stack, pytest
- Attacher VS Code apres avoir lance le script

## Documentation Vault Rules

- Ne JAMAIS creer de fichier dans le vault sans validation explicite de l'utilisateur
- Ne JAMAIS generer de best-practices generiques -- seulement des regles specifiques a Aetharis
- Avant de creer un fichier vault, verifier qu'un fichier similaire n'existe pas deja
- Format impose : frontmatter (created, updated, domain, status, tags) + contenu concis
- Pas de sections "Introduction" ou "Conclusion" sauf si explicitement demande
- Pas de listes a puces de plus de 7 items (forcer la categorisation)

## Source de reference

`~/Documents/Partage-Projets-SyncThing/Projets_Pro/[ACTIF]Act_In_Space/App-RefactorV3/` -- lecture seule, code a migrer

## Documentation

- `~/Documents/Partage-Projets-SyncThing/Projets_Pro/[ACTIF]Act_In_Space/Aetharis-Vault/` -- Vault Obsidian, ADRs + guide + diagrammes D2
- `~/Documents/Partage-Projets-SyncThing/Projets_Pro/[ACTIF]Act_In_Space/Aetharis-Vault/Guide/07-debugging.md` -- Guide complet de debugging
