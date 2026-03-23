# Discovery Engine

Automated scanning of orbital catalogs using configurable detection rules
and points of interest (POI) tracking.

## Features

- **Detection rules** -- Create, edit, toggle, and delete custom rules
- **Region scanning** -- Scan orbital regions using active rules
- **POI management** -- Track, classify, and update points of interest
- **Batch operations** -- Create multiple POIs at once

## Key Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/rules` | List all detection rules |
| POST | `/rules` | Create a new rule |
| PUT | `/rules/{id}` | Update a rule |
| DELETE | `/rules/{id}` | Delete a rule |
| POST | `/rules/{id}/toggle` | Enable/disable a rule |
| POST | `/scan` | Scan a region with active rules |
| GET | `/pois` | List points of interest |
| GET | `/pois/{id}` | Get POI details |
| POST | `/pois/batch` | Batch create POIs |
| POST | `/pois/{id}/status` | Update POI status |

## Workflow

1. Define detection rules with criteria (orbital parameters, thresholds)
2. Enable the rules you want active
3. Run a scan on a target region
4. Review discovered points of interest
5. Update POI status (confirmed, dismissed, monitoring)
