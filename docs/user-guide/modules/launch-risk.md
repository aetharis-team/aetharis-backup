# Launch Risk

Launch risk assessment with collision probability calculation, orbital
conjunction analysis, and multi-source orbital data.

## Features

- **Launch sites** -- Browse and inspect global launch sites
- **Target orbits** -- Define target orbital parameters
- **TLE data** -- Access Two-Line Element sets by category
- **SpaceTrack integration** -- Query Space-Track.org for conjunction data
- **Orbital data** -- Aggregated orbital data from multiple sources
- **Risk assessment** -- Calculate collision probability for planned launches

## Key Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/sites` | List launch sites |
| GET | `/sites/{name}` | Get site details |
| GET | `/orbits` | List target orbits |
| GET | `/orbits/{name}` | Get orbit details |
| GET | `/tle/categories` | List TLE categories |
| GET | `/tle/{category}` | Get TLE data by category |
| GET | `/spacetrack/status` | SpaceTrack connection status |
| GET | `/spacetrack/objects` | Query SpaceTrack objects |
| GET | `/orbital-data` | Aggregated orbital data |
| GET | `/data-sources/status` | Data source health status |

## Data Sources

Launch Risk aggregates data from multiple sources:

- **CelesTrak** -- Public TLE and orbital data
- **Space-Track.org** -- US Space Command conjunction data (requires account)
- **Local database** -- Cached and user-provided orbital elements
