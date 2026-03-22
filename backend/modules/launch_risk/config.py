"""Launch configuration data -- sites and target orbits.

Ported from App-RefactorV3/src/services/launch/config.py.
"""

from __future__ import annotations

from typing import Any, Final

# Altitude margin (km) applied when filtering orbital objects around a target band.
# Objects on elliptical orbits can cross the target altitude even when their
# instantaneous SGP4 position falls outside [alt_min, alt_max].
ALTITUDE_MARGIN_KM: Final = 150

LAUNCH_SITES: dict[str, dict[str, Any]] = {
    "Kourou (CSG)": {
        "lat": 5.236,
        "lon": -52.775,
        "country": "French Guiana",
        "operator": "ESA/Arianespace",
        "description": "Europe's Spaceport, optimal for GEO launches due to equatorial location",
    },
    "Cape Canaveral": {
        "lat": 28.396,
        "lon": -80.605,
        "country": "USA",
        "operator": "NASA/SpaceX/ULA",
        "description": "Historic US launch site, supports ISS missions and commercial launches",
    },
    "Vandenberg": {
        "lat": 34.632,
        "lon": -120.611,
        "country": "USA",
        "operator": "USSF/SpaceX",
        "description": "Primary US site for polar and sun-synchronous orbits",
    },
    "Baikonur": {
        "lat": 45.965,
        "lon": 63.305,
        "country": "Kazakhstan",
        "operator": "Roscosmos",
        "description": "World's first spaceport, supports crewed Soyuz missions",
    },
    "Jiuquan": {
        "lat": 40.958,
        "lon": 100.291,
        "country": "China",
        "operator": "CNSA",
        "description": "China's oldest launch site, supports crewed missions",
    },
    "Tanegashima": {
        "lat": 30.400,
        "lon": 130.969,
        "country": "Japan",
        "operator": "JAXA",
        "description": "Japan's main launch facility, supports H-IIA/H3 rockets",
    },
    "Sriharikota": {
        "lat": 13.720,
        "lon": 80.230,
        "country": "India",
        "operator": "ISRO",
        "description": "India's primary spaceport, supports PSLV/GSLV missions",
    },
    "Plesetsk": {
        "lat": 62.925,
        "lon": 40.577,
        "country": "Russia",
        "operator": "Roscosmos",
        "description": "Northern Russian site, optimal for high-inclination orbits",
    },
    "Mahia Peninsula": {
        "lat": -39.262,
        "lon": 177.864,
        "country": "New Zealand",
        "operator": "Rocket Lab",
        "description": "Private launch site for small satellites, high launch cadence",
    },
    "Starbase Boca Chica": {
        "lat": 25.997,
        "lon": -97.157,
        "country": "USA",
        "operator": "SpaceX",
        "description": "SpaceX's Starship development and launch facility",
    },
}


TARGET_ORBITS: dict[str, dict[str, Any]] = {
    "LEO (400km)": {
        "alt_min": 350,
        "alt_max": 450,
        "typical_inc": 51.6,
        "description": "Low Earth Orbit - ISS altitude, typical for crewed missions",
        "use_cases": ["ISS resupply", "Crewed missions", "Earth observation"],
    },
    "LEO (550km - Starlink)": {
        "alt_min": 500,
        "alt_max": 600,
        "typical_inc": 53.0,
        "description": "Starlink constellation altitude, optimized for global coverage",
        "use_cases": ["Satellite internet", "Communication constellations"],
    },
    "SSO (600km)": {
        "alt_min": 550,
        "alt_max": 650,
        "typical_inc": 97.8,
        "description": "Sun-Synchronous Orbit - constant solar illumination angle",
        "use_cases": ["Earth observation", "Weather satellites", "Reconnaissance"],
    },
    "MEO (20000km)": {
        "alt_min": 19000,
        "alt_max": 21000,
        "typical_inc": 55.0,
        "description": "Medium Earth Orbit - GNSS constellation altitude",
        "use_cases": ["GPS/Galileo/GLONASS", "Navigation satellites"],
    },
    "GTO": {
        "alt_min": 200,
        "alt_max": 35786,
        "typical_inc": 6.0,
        "description": "Geostationary Transfer Orbit - transition to GEO",
        "use_cases": ["GEO satellite deployment", "Communication satellites"],
    },
    "GEO": {
        "alt_min": 35700,
        "alt_max": 35900,
        "typical_inc": 0.0,
        "description": "Geostationary Orbit - fixed position over Earth",
        "use_cases": ["Broadcasting", "Weather monitoring", "Communications"],
        "requires_equatorial": True,
    },
}


def get_site_details(site_name: str) -> dict[str, Any] | None:
    """Get details for a specific launch site, or None if unknown."""
    site = LAUNCH_SITES.get(site_name)
    if site:
        return {"name": site_name, **site}
    return None


def get_orbit_details(orbit_name: str) -> dict[str, Any] | None:
    """Get details for a specific target orbit, or None if unknown."""
    orbit = TARGET_ORBITS.get(orbit_name)
    if orbit:
        return {"name": orbit_name, **orbit}
    return None


def resolve_orbit_details(
    target_orbit: str,
    custom_altitude_km: float | None = None,
    custom_inclination_deg: float | None = None,
) -> dict[str, Any] | None:
    """Resolve orbit details by name or from custom parameters."""
    if target_orbit == "custom":
        if custom_altitude_km is None or custom_inclination_deg is None:
            return None
        return {
            "name": "custom",
            "alt_min": custom_altitude_km - 50,
            "alt_max": custom_altitude_km + 50,
            "typical_inc": custom_inclination_deg,
            "description": f"Custom orbit at {custom_altitude_km:.0f} km, {custom_inclination_deg:.1f} deg",
            "use_cases": [],
        }
    return get_orbit_details(target_orbit)
