# Formulas

Cross-module mathematical formula system with versioning, preview,
and per-user overrides.

## Features

- **Formula catalog** -- Browse all formulas used across modules
- **Versioning** -- View and revert to previous formula versions
- **Preview** -- Test formula changes before applying
- **User overrides** -- Override default formulas with personal variants
- **Safe evaluation** -- Sandboxed execution via asteval

## Key Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | List all formulas |
| GET | `/by-key/{key}` | Get formula by key |
| PUT | `/by-key/{key}` | Update a formula (admin) |
| GET | `/by-key/{key}/versions` | List formula versions |
| POST | `/by-key/{key}/preview` | Preview formula result |
| POST | `/by-key/{key}/revert` | Revert to a previous version |
| GET | `/my-overrides` | List personal overrides |
| GET | `/by-key/{key}/my-override` | Get personal override |
| PUT | `/by-key/{key}/my-override` | Create/update personal override |
| DELETE | `/by-key/{key}/my-override` | Delete personal override |

## How Formulas Work

Formulas are mathematical expressions evaluated in a sandboxed environment
(asteval). They are used by other modules for scoring, risk calculation,
and anomaly detection thresholds.

Each formula has a key (e.g., `launch_risk.collision_probability`) and
a default expression. Users can override any formula with their own
expression without affecting other users.
