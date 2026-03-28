# LM Studio -- Checklist post-reinstallation

LM Studio se met a jour environ tous les 10 jours via `.deb`.
Chaque reinstallation reinitialise plusieurs parametres critiques.
Sans cette checklist, le backend cosmic perd l'acces au LLM.

**Derniere mise a jour** : 2026-03-28

## Checklist

### 1. Serve on network

Dans **Settings > Server** : activer "Serve on network".

- Par defaut : LM Studio ecoute sur `127.0.0.1:1234` (localhost uniquement)
- Apres activation : `0.0.0.0:1234` (accessible via MagicDNS depuis cosmic/laptop)

Verification rapide :

```bash
ss -tlnp | grep 1234
# Attendu : 0.0.0.0:1234 (pas 127.0.0.1:1234)
```

### 2. Config anti-mmap (par modele)

Dans **My Models**, cliquer l'engrenage sur le modele GGUF :

| Parametre       | Valeur  | Pourquoi                                        |
|-----------------|---------|-------------------------------------------------|
| `tryMmap`       | `false` | Evite la pression IO massive (PSI >40%) quand le modele deborde de la VRAM |
| `gpu`           | `max`   | Force le chargement complet en VRAM              |
| `flashAttention`| `true`  | Reduit l'empreinte memoire du contexte           |

**Ne PAS creer de fichiers `model.yaml` manuels** dans `~/.lmstudio/models/`.
Depuis la v0.4.8, LM Studio utilise model.yaml comme manifeste de modele virtuel
(modelyaml.org). Un model.yaml manuel dans le dossier GGUF cause des erreurs
`badModels` et rend le modele invisible dans l'UI (issue LM Studio #1321).

### 3. Preset "Act-In-Space Astro"

Verifier dans **Presets** que le preset Aetharis est configure :

| Parametre   | Valeur |
|-------------|--------|
| temperature | 0.3    |
| thinking    | off    |
| minP        | 0.05   |

### 4. Charger le modele

Modele : `zai-org/glm-4.7-flash` (GGUF)

Si le modele a ete telecharge a nouveau apres la reinstallation,
repasser par l'etape 2 (config anti-mmap) avant le premier chargement.

### 5. Verification

Depuis cosmic (ou toute machine du reseau Tailscale) :

```bash
curl http://desktop:1234/lmstudio-greeting
# Attendu : reponse JSON avec le nom du modele charge
```

Si timeout ou connection refused :
- Verifier l'etape 1 (Serve on network)
- Verifier que le modele est bien charge (pas seulement telecharge)
- Verifier que Tailscale est actif sur les deux machines

## Pieges connus

| Piege | Symptome | Solution |
|-------|----------|----------|
| mmap reactif apres update | PSI IO >40%, latence LLM | Reconfigurer etape 2 |
| Serve on network desactive | `curl: connection refused` depuis cosmic | Reactiver etape 1 |
| model.yaml manuel | Modele invisible, erreur `badModels` | Supprimer le fichier, configurer via GUI |
| Modele pas charge | Greeting OK mais pas de reponse LLM | Charger le modele dans l'UI |

## Contexte

Le 28 mars 2026, apres reinstallation `.deb`, LM Studio ecoutait sur
`127.0.0.1:1234` uniquement. Le backend cosmic ne pouvait pas se connecter,
rendant toutes les interpretations LLM inoperantes.

Issues liees : #76, #536, #537.

## Frequence

~Tous les 10 jours (cycle de mise a jour LM Studio `.deb`).
A executer systematiquement apres chaque `sudo dpkg -i lmstudio*.deb`.
