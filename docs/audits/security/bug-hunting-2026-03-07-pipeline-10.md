# Bug Hunting Report -- Pipeline 10
> Date: 2026-03-07 | Scope: full | Branch: main

## Resume executif

Pipeline qualite complet avec 7 hunters dispatches (4 succes, 2 max_turns, 1 skip Chrome).
Skeptic : 12/12 CONFIRMED. Regression detectee sur F-100.

| Metrique | Valeur |
|----------|--------|
| Hunters lances | 7 (6 CLI + 1 browser) |
| Hunters succes | 4 (deadcode, frontend, endpoint, correctness) |
| Hunters echec | 2 (dep, owasp : max_turns) |
| Hunters skip | 1 (browser : Chrome non connecte) |
| Findings bruts | 16 |
| Apres dedup | 9 new + 6 KNOWN + 1 RESOLVED-DUPLICATE |
| Skeptic verdicts | 12 CONFIRMED, 0 REFUTED |

## Findings par tier

### Action Required (2)

| F-ID | Severity | Classe | Description | Fichier |
|------|----------|--------|-------------|---------|
| F-134 | CRITIQUE | Correctness | Race condition purge_user / cancel_deletion GDPR | backend/core/gdpr_service.py:124 |
| F-135 | HAUT | Correctness | Division by zero rms=0 via formula override | backend/modules/cosmic_queries/anomaly_service.py:165 |

### Recommended (4)

| F-ID | Severity | Classe | Description | Fichier |
|------|----------|--------|-------------|---------|
| F-136 | MOYEN | Correctness | Empty conditions rule match-all (POI flood) | backend/modules/discovery_engine/router.py:258 |
| F-137 | MOYEN | Correctness | batch_create_pois swallow exceptions silently | backend/modules/discovery_engine/router.py:348 |
| F-138 | MOYEN | Correctness | scan_region catch-all debug level | backend/modules/discovery_engine/router.py:229 |
| F-139 | MOYEN | Correctness | UniqueConstraint NULL semantics preset rules | backend/modules/discovery_engine/models.py:29 |

### Minor (5)

| F-ID | Severity | Classe | Description | Fichier |
|------|----------|--------|-------------|---------|
| F-140 | BAS | Correctness | Cache cannot store None value | backend/shared/cache.py:101 |
| F-141 | BAS | Endpoint | SpaceTrack URL hardcoded | backend/shared/data_sources/spacetrack.py:82 |
| F-142 | BAS | Endpoint | Celestrak URL hardcoded | backend/shared/data_sources/celestrak.py:28 |
| F-130 | BAS | Endpoint | [KNOWN] 5 POST routes sans response_model | backend/api+modules |
| F-131 | BAS | Frontend | [KNOWN] index as React key (1 restant) | frontend/src/modules/discovery-engine/components/RuleForm.tsx:101 |

### Regression (1)

| F-ID | Severity | Description |
|------|----------|-------------|
| F-100 | MOYEN | [RESOLVED-DUPLICATE] sentinel 0.001 au lieu de 1e-8 -- fix non applique |

## Hunters en echec

| Hunter | Modele | Raison | Cout |
|--------|--------|--------|------|
| dep-hunter | haiku | max_turns (21/20) -- analyse sans ecrire le fichier output | $0.08 |
| owasp-hunter | sonnet | max_turns (21/20) -- analyse sans ecrire le fichier output | $1.19 |
| browser-hunter | opus (inline) | Chrome extension non connectee | $0.00 |

## Couts

| Subagent | Modele | Cout |
|----------|--------|------|
| dep-hunter | haiku | $0.08 |
| owasp-hunter | sonnet | $1.19 |
| deadcode-hunter | haiku | ~$0.05 |
| endpoint-hunter | sonnet | ~$0.30 |
| frontend-hunter | haiku | ~$0.05 |
| correctness-hunter | opus | ~$1.50 |
| Aggregator | sonnet | ~$0.30 |
| Skeptic | sonnet | ~$0.30 |
| **Total scan** | | **~$3.77** |

## Notes

- Le correctness-hunter (opus) a produit 8/16 findings bruts -- le hunter le plus productif
- dep et owasp ont consomme leurs 20 turns sans ecrire le fichier output (BUG connu des hunters)
- F-100 (collision probability sentinel) semble avoir regresse depuis la resolution de fevrier
