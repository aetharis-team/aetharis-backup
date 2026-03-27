# SpaceTrack / TraCSS -- Politique et veille transition

Derniere mise a jour : 2026-03-27

## Contexte

Le Departement du Commerce americain developpe **TraCSS** (Traffic Coordination System
for Space), un successeur civil a Space-Track.org gere par l'Office of Space Commerce (OSC).

- Site officiel : https://space.commerce.gov/traffic-coordination-system-for-space-tracss/
- FAQ : https://space.commerce.gov/traffic-coordination-system-for-space-tracss/tracss-frequently-asked-questions/
- Contact : TraCSS.Commerce@noaa.gov

## Etat de TraCSS (mars 2026)

| Dimension | Etat |
|---|---|
| Capacites initiales | Live depuis septembre 2024 (v1.0, groupe restreint) |
| PI 1.2 | Live depuis mai 2025 (screening a la demande, soumissions en masse) |
| Production release (PI 1.4) | Ciblee janvier 2026, vraisemblablement glissee |
| Acces | 17 organisations pilotes, liste d'attente ouverte depuis fevrier 2026 |
| Couverture | ~8 000 engins spatiaux (~80% des objets actifs en orbite) |
| Financement FY26 | Menace (Trump : 10M$ vs 65M$), retabli par le Congres (50-60M$) |

### Specifications techniques publiees (janvier 2026)

- **TraCSS-Spec-001 v2.1** : format CDM (Conjunction Data Message)
- **TraCSS-Spec-002 v2.1** : format OCM (Orbit Comprehensive Message)
- **TraCSS-Spec-003 v2.0.5** : catalogue satellites TraCSS (TraCSS Cat)

PDFs disponibles sur https://space.commerce.gov/osc-publishes-updated-tracss-specifications/

## Strategie de transition

### Coexistence parallele

TraCSS fonctionne **en parallele** avec Space-Track.org. Les operateurs peuvent utiliser
les deux systemes simultanement. La version initiale distribuait ses CDM via l'interface
Space-Track.org.

### Calendrier de migration

**Aucune date de coupure de Space-Track.org n'a ete annoncee.**

L'OSC vise une migration progressive des utilisateurs civils et commerciaux vers TraCSS.gov.
Le DoD cessera de fournir les services devenus disponibles via TraCSS, mais sans date fixee.

### Acces a l'API TraCSS

L'API est accessible par invitation uniquement (beta/pilotes). Pour rejoindre :
inscription sur la liste d'attente ouverte depuis fevrier 2026.

## Impact sur Aetharis

### Mecanisme actuel (ADR-006 implicite)

Aetharis utilise deux sources de donnees orbitales :

1. **CelesTrak** (source primaire) : GP JSON via `celestrak.py`
2. **SpaceTrack** (fallback + catalogue complet) : GP JSON via `spacetrack.py`

Format commun : **OMM (Orbital Mean-Elements Message)** en GP JSON.
Propagation : SGP4 directement depuis les champs OMM.

Logique de fallback dans `satellite_fetcher.py` :
- Requete unitaire : CelesTrak d'abord, SpaceTrack si echec
- Sync periodique (2h) : SpaceTrack en premier (catalogue complet), puis CelesTrak

### Fichiers impactes par une future migration

| Fichier | Role | Impact |
|---|---|---|
| `backend/shared/data_sources/spacetrack.py` | Client SpaceTrack | Remplacement complet |
| `backend/shared/data_sources/satellite_fetcher.py` | Logique fallback | Mise a jour mapping |
| `backend/shared/data_sources/sync_service.py` | Sync periodique | Adaptation appels |
| `backend/shared/data_sources/health.py` | Health check | URL SpaceTrack hardcodee |
| `backend/modules/launch_risk/orbital_data.py` | Donnees orbitales | Appels SpaceTrack |
| `backend/core/config.py` | Config | Credentials SpaceTrack |
| `.env.example` | Env vars | SPACETRACK_USER/PASSWORD |
| Frontend (2 fichiers) | Types + tests SpaceTrack | Adaptation |
| Tests (8 fichiers) | Tests unitaires/integration | Adaptation |

### Changements de format attendus

Les CDM TraCSS utilisent un format CCSDS modifie (TraCSS-Spec-001 v2.1),
**different du GP JSON/OMM actuel**. Une adaptation du parsing sera necessaire.

Point d'attention : verifier si TraCSS expose aussi un endpoint GP JSON compatible
avec le format actuel, ce qui simplifierait la migration.

## Plan de veille

### Points de surveillance

1. Annonce officielle de la production release TraCSS (PI 1.4)
2. Ouverture de l'API au public (hors liste d'attente)
3. Communication sur une date de fin de Space-Track.org pour les civils
4. Publication d'un endpoint GP JSON compatible dans l'API TraCSS

### Calendrier de revue

- **Q3 2026** (alignee JOSS) : prochaine revue
- Frequence : trimestrielle

### Sources a surveiller

- https://space.commerce.gov/ (annonces officielles OSC)
- Mailing list Space-Track (notifications email)
- SpaceNews (couverture secteur spatial)

## Historique des revues

### 2026-03-27 -- Revue initiale

**Conclusion** : pas d'action de code necessaire. Space-Track.org reste operationnel
sans date de coupure annoncee. TraCSS est en phase pilote avec acces restreint.
Le financement a ete retabli par le Congres apres menace de suppression.

Sources consultees :
- Office of Space Commerce (site officiel, FAQ, specifications)
- SpaceNews, Breaking Defense, Payload Space, SpacePolicyOnline
- Air & Space Forces Magazine
