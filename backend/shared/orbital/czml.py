"""CZML generation for Cesium 3D satellite visualization."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from html import escape as html_escape
from typing import Any

# RGBA color mapping by object type
_COLORS: dict[str, list[int]] = {
    "PAYLOAD": [0, 255, 100, 255],
    "ROCKET BODY": [255, 165, 0, 255],
    "DEBRIS": [255, 50, 50, 255],
}
_DEFAULT_COLOR = [0, 150, 255, 255]


def get_satellite_color(object_type: str) -> list[int]:
    """Return RGBA color list for a satellite object type."""
    return _COLORS.get(object_type, _DEFAULT_COLOR)


def generate_czml(
    satellites: list[dict[str, Any]],
    hours_ahead: int = 6,
) -> list[dict[str, Any]]:
    """Generate CZML packets for Cesium time-dynamic visualization.

    Returns list[dict] (not JSON string) for flexible serialization.
    """
    now = datetime.now(UTC)
    end_time = now + timedelta(hours=hours_ahead)

    def _fmt(dt: datetime) -> str:
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    czml: list[dict[str, Any]] = [
        {
            "id": "document",
            "name": "Satellites",
            "version": "1.0",
            "clock": {
                "interval": f"{_fmt(now)}/{_fmt(end_time)}",
                "currentTime": _fmt(now),
                "multiplier": 60,
                "range": "LOOP_STOP",
                "step": "SYSTEM_CLOCK_MULTIPLIER",
            },
        }
    ]

    for sat in satellites:
        obj_type = sat.get("object_type", "UNKNOWN")
        color = get_satellite_color(obj_type)

        safe_name = html_escape(str(sat["name"]))
        safe_norad = html_escape(str(sat["norad_id"]))
        safe_type = html_escape(str(obj_type))
        safe_country = html_escape(str(sat.get("country", "N/A")))

        czml.append(
            {
                "id": f"sat_{sat['norad_id']}",
                "name": safe_name,
                "description": (
                    f"<p><b>NORAD ID:</b> {safe_norad}</p>"
                    f"<p><b>Type:</b> {safe_type}</p>"
                    f"<p><b>Country:</b> {safe_country}</p>"
                ),
                "point": {
                    "pixelSize": 6,
                    "color": {"rgba": color},
                    "outlineColor": {"rgba": [255, 255, 255, 200]},
                    "outlineWidth": 1,
                },
                "position": {
                    "interpolationAlgorithm": "LAGRANGE",
                    "interpolationDegree": 5,
                    "referenceFrame": "FIXED",
                    "epoch": _fmt(now),
                    "cartographicDegrees": sat.get("trajectory", []),
                },
                "path": {
                    "show": [{"boolean": True}],
                    "width": 1,
                    "material": {
                        "solidColor": {
                            "color": {"rgba": [color[0], color[1], color[2], 100]},
                        },
                    },
                    "resolution": 120,
                    "leadTime": 3600,
                    "trailTime": 3600,
                },
            }
        )

    return czml
