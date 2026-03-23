# Cosmic Queries

Natural language queries against orbital databases with AI-assisted anomaly
detection and spectral energy distribution analysis.

## Features

- **Catalog browsing** -- List and search available astronomical catalogs
- **Object resolution** -- Resolve object names to catalog entries
- **Natural language queries** -- Interpret free-text queries via LLM
- **Multi-catalog search** -- Query across multiple catalogs simultaneously
- **Cross-matching** -- Find matching objects across different catalogs
- **Anomaly detection** -- Automated detection of orbital anomalies
- **SED analysis** -- Spectral Energy Distribution construction

## Key Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/catalogs` | List available catalogs |
| GET | `/resolve/{name}` | Resolve an object name |
| POST | `/interpret` | Interpret a natural language query |
| GET | `/query/multi` | Query across multiple catalogs |
| GET | `/query/{catalog}` | Query a specific catalog |
| GET | `/crossmatch` | Cross-match objects between catalogs |
| POST | `/anomalies` | Detect anomalies in orbital data |
| POST | `/sed` | Build spectral energy distribution |

## Usage

1. Browse available catalogs via the catalog list
2. Enter a natural language query (e.g., "find satellites near ISS")
3. The LLM interprets the query and returns matching objects
4. Run anomaly detection on selected objects
5. View results on the Globe 3D visualization
