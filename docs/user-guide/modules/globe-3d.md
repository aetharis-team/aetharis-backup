# Globe 3D

Interactive 3D globe visualization of satellites, orbits, and space events
using CesiumJS.

## Features

- **CZML generation** -- Convert orbital data to CZML for Cesium rendering
- **Ground tracks** -- Visualize satellite ground tracks
- **Visibility analysis** -- Check satellite visibility from ground stations
- **Orbital info** -- Detailed orbital parameters for any tracked object
- **Saved views** -- Save and restore camera positions and configurations
- **Object tracking** -- Track selected objects in real-time

## Key Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/czml` | Generate CZML from orbital data |
| GET | `/ground-track/{norad_id}` | Get ground track for a satellite |
| POST | `/visibility` | Check satellite visibility |
| GET | `/orbital-info/{norad_id}` | Get orbital parameters |
| GET | `/views` | List saved views |
| POST | `/views` | Create a saved view |
| PUT | `/views/{id}` | Update a saved view |
| DELETE | `/views/{id}` | Delete a saved view |
| GET | `/tracked` | List tracked objects |

## Visualization

The Globe 3D module uses CesiumJS (via Resium in React) to render:

- Satellite positions and orbits in 3D
- Ground tracks projected onto Earth's surface
- Visibility cones from observation points
- Quick filters for object categories
