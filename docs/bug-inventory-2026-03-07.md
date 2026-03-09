# Bug Inventory -- Aetharis v1.0.0 -- 2026-03-07

Commit : 6f4da1e (main, identique desktop et cosmic)
Test sur : http://cosmic:5173 via Chrome

## Resume

- Features testees : 36
- Fonctionnelles : 20
- Bugs trouves : 16 (critiques: 3, majeurs: 7, mineurs: 6)

---

## Bugs transversaux

### T-1. auth/refresh 401 en boucle (majeur)

- **Observe** : `POST /auth/refresh` retourne 401 en continu en arriere-plan alors que l'utilisateur est connecte. Les logs s'accumulent a chaque changement de page/onglet.
- **Impact** : Pollution des logs, requetes inutiles, risque de deconnexion intempestive.
- **Precision** : Disparait apres un full page reload (navigation directe). Le probleme est specifique a la navigation SPA (React Router). Deux correlation IDs distincts suggerent des refresh concurrents.
- **Fichier source** : `frontend/src/shared/utils/apiInterceptor.ts`

### T-2. Logs console dupliques x5-x10 (majeur)

- **Observe** : Chaque appel API est logue 5 a 10 fois dans la console avec le meme correlation ID et timestamp. Le nombre de duplications augmente a chaque changement d'onglet/page.
- **Impact** : Impossible de debugger efficacement, signale un probleme de re-renders React excessifs ou de listeners non nettoyes.
- **Precision** : Les logs des pages PRECEDENTES se repetent aussi (ex: discovery-engine/scan 500 apparait sur la page launch-risk).
- **Fichier source** : `frontend/src/shared/utils/apiInterceptor.ts`

### T-3. Error reporter backend 401 (majeur)

- **Observe** : `POST /api/v1/debug/client-errors` retourne 401. Le systeme d'envoi d'erreurs client au backend ne fonctionne pas.
- **Impact** : Les erreurs frontend (Cesium crash, etc.) ne sont pas tracees cote serveur.

---

## Module 1 : Cosmic Queries

### CQ-1. Aladin Lite -- WebGL2 non supporte (majeur)

- **Feature** : Vue du ciel (SkyViewPanel / AladinViewer)
- **Attendu** : Visualisation astronomique interactive du champ de recherche
- **Observe** : "Echec du chargement du visualiseur. WebGL2 not supported by your browser." Zone vide avec lien fallback "Ouvrir Aladin Lite en externe".
- **Precision** : A verifier dans un navigateur classique. Si WebGL2 n'est pas disponible chez certains utilisateurs, le composant n'a pas de fallback gracieux (pas d'image statique, pas de message informatif clair).
- **Severite** : majeur (feature principale non disponible sans WebGL2)

### CQ-2. Taux d'anomalie 200% (majeur)

- **Feature** : Anomalies Tab -- statistiques
- **Attendu** : Taux = anomalies / sources * 100 = 10/500 = 2%
- **Observe** : Affiche "200.0%"
- **Severite** : majeur (donnee fausse affichee)

### CQ-3. Bouton "Interpreter" inactif (mineur)

- **Feature** : Anomalies Tab -- AnomalyCard
- **Attendu** : Cliquer sur "Interpreter" lance une analyse LLM de l'anomalie
- **Observe** : Aucun effet, aucun appel API. `/llm/status` retourne 200 mais le bouton ne declenche rien.
- **Precision** : Probable que le LLM n'est pas configure sur Cosmic. Mais aucun feedback utilisateur (pas de toast "LLM non disponible", pas de disable du bouton).
- **Severite** : mineur (feature secondaire, mais UX trompeuse)

### CQ-4. Historique vide apres recherche (majeur)

- **Feature** : Historique Tab
- **Attendu** : La recherche M31/Gaia effectuee apparait dans "Requetes recentes"
- **Observe** : "Aucun historique de requete." Les APIs `/history` et `/saved-queries` retournent 200 mais des tableaux vides. Les recherches ne sont pas sauvegardees.
- **Severite** : majeur (feature non fonctionnelle)

---

## Module 2 : Discovery Engine

### DE-1. Scan 500 Internal Server Error (critique)

- **Feature** : Scan Tab -- ScanForm
- **Attendu** : Scanner une cible (M31) retourne des resultats de decouverte
- **Observe** : `POST /modules/discovery-engine/scan` retourne 500. Aucun message d'erreur affiche a l'utilisateur -- echec silencieux, le formulaire reste identique.
- **Severite** : critique (feature principale du module completement cassee + pas de feedback erreur)

### DE-2. Stats/Regles inconsistants (mineur)

- **Feature** : Stats Tab
- **Attendu** : Le nombre de regles actives reflete l'onglet Regles
- **Observe** : Stats affiche "Regles: 0, 0 actives" alors que l'onglet Regles montre 2 regles predefinies cochees.
- **Precision** : Stats ne compte probablement que les regles personnalisees, pas les predefinies. Mais c'est confus pour l'utilisateur.
- **Severite** : mineur

---

## Module 3 : Launch Risk

### LR-1. Probabilite de collision en notation scientifique brute (mineur)

- **Feature** : Resultats Tab -- RiskScoreDisplay
- **Attendu** : Probabilite formatee lisiblement (ex: "< 0.001%" ou "negligeable")
- **Observe** : Affiche "0.00e+0" -- notation scientifique brute non interpretable par l'utilisateur moyen.
- **Severite** : mineur (cosmétique mais nuit a la lisibilite)

### LR-2. Badge "unknown" dans analyse de densite (mineur)

- **Feature** : Resultats Tab -- DensityAnalysisCard
- **Attendu** : Affiche le type d'orbite (ex: "GTO")
- **Observe** : Badge "unknown" en haut a droite de la section
- **Severite** : mineur

### LR-3. Densite orbitale tout a zero (majeur)

- **Feature** : Resultats Tab -- DensityAnalysisCard
- **Attendu** : Pour GTO, des donnees de densite non nulles (objets, debris, satellites, corps de fusee)
- **Observe** : Tout a 0 (0 objets, 0 debris, 0 satellites, 0 corps de fusee). Densite: 0.0000 obj/1000 km3.
- **Precision** : Probablement lie au fait que spacetrack est defaillant (HTTP 401 dans Pipeline). Sans source de donnees TLE, les calculs de densite retournent zero.
- **Severite** : majeur (resultat factuellement faux)

### LR-4. Labels de fenetres contradictoires (mineur)

- **Feature** : Fenetres Tab
- **Attendu** : Labels coherents (risque faible = fenetre bonne)
- **Observe** : Cartes affichent simultanement "Faible" (vert) et "eleve" (rouge). Ex: "Score: 15.8 Faible eleve". Les deux labels se contredisent visuellement.
- **Severite** : mineur (UX confuse)

---

## Module 4 : Globe 3D

### G3D-1. CesiumWidget crash WebGL (critique -- a confirmer)

- **Feature** : Globe Tab -- CesiumGlobe
- **Attendu** : Globe 3D interactif avec visualisation d'objets orbitaux
- **Observe** : "Error constructing CesiumWidget. The browser supports WebGL, but initialization failed." Dialog d'erreur Cesium bloquant. 28+ erreurs console en cascade. Le composant tente de se reconstruire en boucle (re-renders).
- **Precision** : A CONFIRMER dans un navigateur classique avec GPU. Si le probleme persiste, tout le module est inutilisable. Meme si c'est un probleme d'environnement, il n'y a aucun fallback gracieux (pas d'image statique, pas de message utilisateur propre).
- **Severite** : critique (module entier inutilisable si confirme)

---

## Module 5 : Settings

- [OK] Profil affiche correctement (email, newsletter)
- [OK] Export GDPR et suppression compte presents

---

## Module 6 : Admin

### ADM-1. Spacetrack defaillant (majeur)

- **Feature** : Pipeline Tab -- Sante des sources
- **Attendu** : Toutes les sources de donnees sont saines
- **Observe** : spacetrack = "defaillant", HTTP 401. Credentials Space-Track.org manquants ou expires.
- **Impact** : Cascade sur Launch Risk (densite a zero) et potentiellement Discovery Engine (scan 500 si dependant de TLE).
- **Severite** : majeur (source de donnees critique indisponible)

### ADM-2. Usage tracking non fonctionnel (mineur)

- **Feature** : Utilisation Tab
- **Attendu** : Compteurs refletent l'utilisation reelle des modules
- **Observe** : Tous les compteurs a 0 (Quotidien et Mensuel) pour tous les modules, alors qu'on vient d'utiliser cosmic_queries et launch_risk.
- **Severite** : mineur (feature admin secondaire)

---

## Module 7 : Navigation/Layout

- [OK] Sidebar : tous les liens fonctionnent, module actif highlight
- [OK] TopBar : info user (Admin badge, email), bouton langue
- [OK] Routing : URLs directes fonctionnent (teste /settings, /admin)
- [NOTE] Le dialog Cesium (Globe 3D) bloque la navigation sidebar -- forcer un full reload pour en sortir

---

## Synthese des causes racines probables

| Cause racine suspectee | Bugs lies |
|------------------------|-----------|
| **Interceptor API / auth refresh SPA** | T-1, T-2 (re-renders, listeners non nettoyes) |
| **Credentials Space-Track manquants** | ADM-1, LR-3, possiblement DE-1 |
| **WebGL/GPU non disponible** | CQ-1, G3D-1 |
| **Calcul taux d'anomalie** | CQ-2 |
| **Historique non persiste** | CQ-4 |
| **Error reporting auth** | T-3 |
| **Usage tracking pas implemente** | ADM-2 |
| **Feedback erreur manquant** | DE-1 (echec silencieux), CQ-3, G3D-1 |
