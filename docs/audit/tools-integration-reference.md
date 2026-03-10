# Audit Tools -- Integration Reference

Reference pour integrer les outils d'audit dans les skills existantes (bug-pipeline, chrome-qa).
Ce document ne modifie rien -- il documente les possibilites pour une decision future.

## 1. bug-pipeline -- Nouveaux hunters possibles

### 1.1 complexity-hunter

Detecte les fonctions trop complexes et les fichiers a faible maintenabilite.

**Commandes :**

```bash
# Complexite cyclomatique -- fonctions grade C+ (CC >= 11)
radon cc backend/ -s -n C -j > /tmp/bb-complexity-{timestamp}.md

# Indice de maintenabilite -- fichiers sous le seuil
radon mi backend/ -s -j > /tmp/radon-mi.json
```

**Seuils recommandes :**
- CC >= 15 (grade D+) : severite MOYEN
- CC >= 25 (grade E) : severite HAUT
- MI < 20 (grade C) : severite MOYEN (hors tests)

**Format de sortie (blackboard) :**

```markdown
## Findings:
- F-XXX | MOYEN | complexity | CC=18 calculate_collision_probability | backend/modules/launch_risk/service.py
- F-XXX | HAUT | complexity | CC=37 _evaluate_condition | backend/modules/discovery_engine/rules_service.py
- F-XXX | MOYEN | complexity | MI=19.5 low maintainability | backend/tests/unit/modules/launch_risk/test_router.py
```

**Modele :** haiku (parsing JSON + seuils, pas de raisonnement complexe)
**max_turns :** 10

**Mapping F-ID :** Nouvelle source `complexity`. Pas de conflit avec les sources existantes (dep, owasp, deadcode, endpoint, frontend, correctness, browser).

### 1.2 arch-hunter

Detecte les problemes architecturaux : dependances circulaires, couplage fort, modules trop connectes.

**Commandes backend :**

```bash
# Graphe de dependances (JSON parseable)
pydeps backend/modules --cluster --no-show -o /tmp/backend-deps.svg 2>&1

# Note : pydeps ne genere pas de JSON exploitable directement.
# Alternative : analyser les imports manuellement via grep
rg "^from backend\." backend/ --type py -n | grep -v tests/ | sort
```

**Commandes frontend :**

```bash
# Detection circulaires (exit 1 si violations)
cd frontend && npx depcruise src --no-config --include-only "^src" --output-type err

# JSON pour analyse fine
cd frontend && npx depcruise src --no-config --include-only "^src" --output-type json
```

**Seuils recommandes :**
- Dependance circulaire : severite HAUT
- Module avec > 15 dependances entrantes : severite MOYEN (couplage afferent)
- Module avec > 10 dependances sortantes : severite BAS (couplage efferent)

**Format de sortie (blackboard) :**

```markdown
## Findings:
- F-XXX | HAUT | arch | Circular dependency: A -> B -> C -> A | frontend/src/...
- F-XXX | MOYEN | arch | High afferent coupling (17 dependents) | backend/core/deps.py
```

**Modele :** sonnet (analyse structurelle, interpretation des graphes)
**max_turns :** 25

### 1.3 Extension deadcode-hunter (frontend)

Le deadcode-hunter actuel (Python-only) utilise ruff (F401, F841) et mypy (--warn-unreachable). Pour couvrir le frontend :

**Commande supplementaire :**

```bash
cd frontend && npx knip --reporter json > /tmp/knip-output.json
```

**Format JSON knip :**

```json
{
  "files": [...],
  "dependencies": [...],
  "devDependencies": [...],
  "unlisted": [...],
  "exports": [{"name": "usePOI", "pos": 42, "filePath": "src/modules/discovery-engine/api.ts"}],
  "types": [...]
}
```

**Mapping vers findings :**
- `exports` non utilises : severite BAS (code mort)
- `dependencies` non utilisees : severite MOYEN (dep fantome)
- `unlisted` : severite MOYEN (dep non declaree)
- `files` orphelins : severite BAS

**Integration :** Ajouter un bloc conditionnel dans le hunter existant :

```
Si scope inclut frontend :
  1. Executer knip --reporter json
  2. Parser le JSON
  3. Generer les findings avec source "deadcode"
```

**Modele :** inchange (haiku)
**max_turns :** +5 (total 25)

### 1.4 Extension dep-hunter (graphes)

Le dep-hunter actuel verifie les CVEs et versions. Extension possible :

**Ajout :** Apres le check CVE, generer un graphe de dependances pour visualisation.

```bash
# Backend
pydeps backend --cluster --max-bacon=2 --no-show -o /tmp/backend-deps-{timestamp}.svg

# Frontend
cd frontend && npx depcruise src --no-config --include-only "^src" --output-type dot | dot -T svg > /tmp/frontend-deps-{timestamp}.svg
```

**Valeur ajoutee :** Les SVG sont attaches au rapport d'audit pour reference visuelle.
Pas de finding genere -- c'est un output informatif.

**Modele :** inchange (sonnet)
**max_turns :** +5 (total 35)

### 1.5 Contrainte MCP pour CodeScene

Les hunters actuels desactivent tous les MCP via `--strict-mcp-config --mcp-config /tmp/no-mcp.json`.
Un eventuel codescene-hunter necesserait un `--mcp-config` custom :

```bash
# Fichier MCP custom pour CodeScene
cat > /tmp/codescene-mcp.json << 'EOF'
{
  "mcpServers": {
    "codescene": {
      "command": "cs-mcp",
      "env": { "CS_ACCESS_TOKEN": "${CS_ACCESS_TOKEN}" }
    }
  }
}
EOF
```

**Prerequis :** Abonnement CodeScene (payant). Non prioritaire.

## 2. chrome-qa -- Integration potentielle

### 2.1 Priorisation par score de sante

**Concept :** Avant la boucle de test (Step 3), scorer les composants source de chaque page
et prioriser les pages dont le code a le pire score de complexite.

**Implementation possible :**

```python
# Pseudo-code pour le controleur chrome-qa
for page in pages:
    component_path = registry[page]['component']  # ex: src/modules/cosmic-queries/...
    # Pas de radon pour TS, mais on peut utiliser les metriques depcruise
    dep_count = count_dependencies(component_path)  # depuis frontend-deps.json
    # Ou utiliser les resultats knip pour signaler le code mort dans le composant
```

**Colonne supplementaire dans le rapport :**

```
| Page | Critere | Statut | Health | Details |
|------|---------|--------|--------|---------|
| /login | Form visible | [PASS] | 8/10 | |
| /modules/cosmic-queries | Data loads | [FAIL] | 4/10 | ... |
```

**Limitation :** Sans CodeScene, le "health score" serait un proxy base sur :
- Nombre de dependances du composant (depcruise)
- Presence de code mort dans le module (knip)
- Frequence de modification (git log)

Ce n'est pas aussi fiable qu'un vrai score de sante. A evaluer si la valeur ajoutee justifie la complexite.

## 3. Commandes de reference

### radon

```bash
# Complexite cyclomatique (toutes fonctions, JSON)
radon cc backend/ -s -j

# Complexite cyclomatique (grade C+ seulement, JSON)
radon cc backend/ -s -n C -j

# Complexite cyclomatique (grade D+ seulement, texte lisible)
radon cc backend/ -s -n D

# Indice de maintenabilite (JSON)
radon mi backend/ -s -j

# Metriques brutes (LOC, SLOC, comments, blank -- JSON)
radon raw backend/ -s -j

# CI gate : fail si grade D+ existe
radon cc backend/ -n D --no-assert
# Note : radon retourne exit code > 0 si des resultats existent avec -n
```

### pydeps

```bash
# Graphe complet avec clustering
pydeps backend --cluster --max-bacon=2 --no-show -o output.svg

# Modules internes seulement
pydeps backend/modules --cluster --no-show -o output.svg

# Flags utiles :
#   --cluster          : grouper par package
#   --max-bacon=N      : profondeur max des dependances
#   --no-show          : ne pas ouvrir le viewer (headless)
#   --exclude=X        : exclure des packages
#   --reverse          : dependances inversees (qui depend de X)
```

### vulture

```bash
# Detection code mort (seuil de confiance 80%)
vulture backend/ --min-confidence 80

# Avec whitelist (reduire faux positifs)
vulture backend/ --min-confidence 80 --ignore-names "seeded_*"

# Flags utiles :
#   --min-confidence N  : seuil de confiance (60-100)
#   --ignore-names      : patterns a ignorer
#   --ignore-decorators : decorateurs a ignorer
```

### dependency-cruiser

```bash
# Detection circulaires (exit 1 si violations)
cd frontend && npx depcruise src --no-config --include-only "^src" --output-type err

# Graphe DOT -> SVG
cd frontend && npx depcruise src --no-config --include-only "^src" --output-type dot | dot -T svg > output.svg

# JSON complet (modules + dependances + summary)
cd frontend && npx depcruise src --no-config --include-only "^src" --output-type json > output.json

# Output types disponibles : err, dot, json, csv, html, text, markdown, mermaid, flat
# Note : d3 n'est plus supporte dans v17+

# Flags utiles :
#   --no-config         : pas de .dependency-cruiser.js requis
#   --include-only "^src" : limiter au code source
#   --exclude "test"    : exclure les tests
#   --max-depth N       : profondeur max
#   --output-type X     : format de sortie
```

### knip

```bash
# Rapport compact (lisible)
cd frontend && npx knip --reporter compact

# Rapport JSON (parseable)
cd frontend && npx knip --reporter json

# Sections dans le JSON : files, dependencies, devDependencies, unlisted,
#   exports, types, duplicates, enumMembers

# Flags utiles :
#   --reporter compact|json|markdown|csv
#   --include files,exports    : limiter les checks
#   --exclude dependencies     : exclure certains checks
#   --no-progress              : pas de spinner (CI)
```

### git hotspots

```bash
# Top 20 fichiers les plus modifies (6 mois)
git log --since="6 months ago" --name-only --pretty=format: -- backend/ frontend/src/ \
  | grep -v '^$' | sort | uniq -c | sort -rn | head -20

# Variante : avec auteur
git log --since="6 months ago" --format="%an" --name-only -- backend/ \
  | awk '/^$/{next} !author{author=$0;next} {print author, $0; author=""}' \
  | sort | uniq -c | sort -rn | head -20

# Churn (lignes ajoutees + supprimees)
git log --since="6 months ago" --numstat --pretty=format: -- backend/ \
  | awk '{add+=$1; del+=$2; file=$3} END{}' \
  | sort -rn | head -20
```
