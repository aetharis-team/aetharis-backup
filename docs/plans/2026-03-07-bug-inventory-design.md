# Bug Inventory -- Design

## Objectif

Produire un inventaire exhaustif des bugs de l'application Aetharis en naviguant
l'app reelle via Chrome sur `http://cosmic:5173`. Focus sur les bugs utilisateur
(pas les patterns de code statiques).

## Approche

Test fonctionnel feature par feature, module par module. Pour chaque feature :
- Tester l'interaction end-to-end (UI -> API -> resultat)
- Noter le comportement attendu vs observe
- Capturer les erreurs console et reseau
- Classifier la severite

## Modules testes (Auth exclu -- deja stable)

1. **Cosmic Queries** (8 features) -- Search, Results, Anomalies, History
2. **Discovery Engine** (4 features) -- Scan, Rules, POIs, Stats
3. **Launch Risk** (8 features) -- Gate premium, Config, Results, Windows
4. **Globe 3D** (6 features) -- Gate premium, Globe Cesium, Tracked, Views
5. **Settings** (2 features) -- Profil, Modification
6. **Admin** (5 features) -- Gate admin, Users, Formulas, Pipeline, Usage
7. **Navigation/Layout** (3 features) -- Sidebar, TopBar, Routing

## Format de sortie

`docs/bug-inventory-2026-03-07.md` avec pour chaque bug :
- Module / Feature
- Statut : [OK] / [BUG] / [BLOQUE]
- Attendu vs Observe
- Erreurs console / reseau
- Severite : critique / majeur / mineur

## App cible

- URL : `http://cosmic:5173` (frontend Vite)
- Backend : `http://cosmic:8000` (uvicorn)
- Git : commit `6f4da1e` sur main (identique desktop et cosmic)
