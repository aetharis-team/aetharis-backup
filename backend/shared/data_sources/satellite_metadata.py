"""IVOA-compliant column metadata for satellite data schemas.

Parallel to vizier_catalogs.py which provides ColumnMeta for astronomical
catalog data. This module provides ColumnMeta registries for satellite
orbital data exposed by the globe_3d and launch_risk modules.

UCDs follow the IVOA UCD1+ controlled vocabulary (v1.4+):
https://www.ivoa.net/documents/UCD1+/20200212/
"""

from __future__ import annotations

from backend.shared.data_sources.vizier_catalogs import ColumnMeta

# ---------------------------------------------------------------------------
# Globe 3D module -- OrbitalInfoResponse
# ---------------------------------------------------------------------------

ORBITAL_INFO_COLUMN_META: dict[str, ColumnMeta] = {
    "norad_id": ColumnMeta(
        ucd="meta.id;meta.main",
        unit="",
        description="NORAD catalog number uniquely identifying the satellite",
        dtype="int",
    ),
    "inclination_deg": ColumnMeta(
        ucd="src.orbital.inclination",
        unit="deg",
        description="Orbital inclination relative to the equatorial plane",
        dtype="float",
    ),
    "eccentricity": ColumnMeta(
        ucd="src.orbital.eccentricity",
        unit="",
        description="Orbital eccentricity (0=circular, 0-1=elliptical)",
        dtype="float",
    ),
    "period_minutes": ColumnMeta(
        ucd="time.period.revolution",
        unit="min",
        description="Orbital period for one complete revolution",
        dtype="float",
    ),
    "altitude_km_approx": ColumnMeta(
        ucd="pos.distance;pos.earth",
        unit="km",
        description="Approximate mean orbital altitude above Earth surface",
        dtype="float",
    ),
    "orbit_type": ColumnMeta(
        ucd="src.class",
        unit="",
        description="Derived orbit classification (LEO, MEO, GEO, HEO)",
        dtype="str",
    ),
    "raan_deg": ColumnMeta(
        ucd="src.orbital.node",
        unit="deg",
        description="Right Ascension of the Ascending Node",
        dtype="float",
    ),
    "arg_perigee_deg": ColumnMeta(
        ucd="src.orbital.periastron",
        unit="deg",
        description="Argument of perigee",
        dtype="float",
    ),
    "mean_motion_rev_day": ColumnMeta(
        ucd="src.orbital.meanMotion",
        unit="rev/day",
        description="Mean motion in revolutions per day",
        dtype="float",
    ),
    "error": ColumnMeta(
        ucd="meta.code.error",
        unit="",
        description="Error message if orbital parameters could not be computed",
        dtype="str",
    ),
}

# ---------------------------------------------------------------------------
# Globe 3D module -- GroundTrackPoint
# ---------------------------------------------------------------------------

GROUND_TRACK_COLUMN_META: dict[str, ColumnMeta] = {
    "lat": ColumnMeta(
        ucd="pos.earth.lat",
        unit="deg",
        description="Sub-satellite point geographic latitude",
        dtype="float",
    ),
    "lon": ColumnMeta(
        ucd="pos.earth.lon",
        unit="deg",
        description="Sub-satellite point geographic longitude",
        dtype="float",
    ),
    "alt_km": ColumnMeta(
        ucd="pos.distance;pos.earth",
        unit="km",
        description="Satellite altitude above Earth surface",
        dtype="float",
    ),
    "time": ColumnMeta(
        ucd="time.epoch",
        unit="",
        description="UTC date-time of the ground track sample (ISO 8601)",
        dtype="str",
    ),
}

# ---------------------------------------------------------------------------
# Globe 3D module -- VisibilityResponse
# ---------------------------------------------------------------------------

VISIBILITY_COLUMN_META: dict[str, ColumnMeta] = {
    "norad_id": ColumnMeta(
        ucd="meta.id;meta.main",
        unit="",
        description="NORAD catalog number of the observed satellite",
        dtype="int",
    ),
    "altitude_deg": ColumnMeta(
        ucd="pos.az.alt",
        unit="deg",
        description="Satellite elevation angle above the observer horizon",
        dtype="float",
    ),
    "azimuth_deg": ColumnMeta(
        ucd="pos.az.azi",
        unit="deg",
        description="Satellite azimuth measured clockwise from north",
        dtype="float",
    ),
    "distance_km": ColumnMeta(
        ucd="pos.distance",
        unit="km",
        description="Slant range from observer to satellite",
        dtype="float",
    ),
    "is_visible": ColumnMeta(
        ucd="meta.code",
        unit="",
        description="True if satellite is above the observer horizon",
        dtype="bool",
    ),
}

# ---------------------------------------------------------------------------
# Launch Risk module -- HighRiskObjectSchema
# ---------------------------------------------------------------------------

HIGH_RISK_OBJECT_COLUMN_META: dict[str, ColumnMeta] = {
    "norad_id": ColumnMeta(
        ucd="meta.id;meta.main",
        unit="",
        description="NORAD catalog number of the space object",
        dtype="int",
    ),
    "name": ColumnMeta(
        ucd="meta.id",
        unit="",
        description="Official catalog name of the space object",
        dtype="str",
    ),
    "distance_km": ColumnMeta(
        ucd="pos.distance",
        unit="km",
        description="Minimum approach distance to the planned trajectory",
        dtype="float",
    ),
    "risk_level": ColumnMeta(
        ucd="meta.code.qual",
        unit="",
        description="Risk classification (low, moderate, high, critical)",
        dtype="str",
    ),
    "object_type": ColumnMeta(
        ucd="src.class",
        unit="",
        description="Space object type (DEBRIS, PAYLOAD, ROCKET BODY, etc.)",
        dtype="str",
    ),
    "object_alt_km": ColumnMeta(
        ucd="pos.distance;pos.earth",
        unit="km",
        description="Current altitude of the tracked object above Earth surface",
        dtype="float",
    ),
    "trajectory_alt_km": ColumnMeta(
        ucd="pos.distance;pos.earth",
        unit="km",
        description="Altitude of the planned trajectory at closest approach",
        dtype="float",
    ),
}

# ---------------------------------------------------------------------------
# Launch Risk module -- DensityAnalysisSchema
# ---------------------------------------------------------------------------

DENSITY_ANALYSIS_COLUMN_META: dict[str, ColumnMeta] = {
    "total_objects": ColumnMeta(
        ucd="meta.number",
        unit="",
        description="Total tracked objects in the analyzed orbital shell",
        dtype="int",
    ),
    "debris_count": ColumnMeta(
        ucd="meta.number",
        unit="",
        description="Number of debris objects in the orbital shell",
        dtype="int",
    ),
    "rocket_body_count": ColumnMeta(
        ucd="meta.number",
        unit="",
        description="Number of rocket body objects in the orbital shell",
        dtype="int",
    ),
    "satellite_count": ColumnMeta(
        ucd="meta.number",
        unit="",
        description="Number of satellites in the orbital shell",
        dtype="int",
    ),
    "altitude_band": ColumnMeta(
        ucd="meta.note",
        unit="",
        description="Human-readable altitude band label (e.g. 400-600 km)",
        dtype="str",
    ),
    "shell_volume_km3": ColumnMeta(
        ucd="phys.size.volume",
        unit="km3",
        description="Volume of the analyzed orbital shell",
        dtype="float",
    ),
    "density_per_1000km3": ColumnMeta(
        ucd="phys.density",
        unit="1/1000km3",
        description="Object density per 1000 km^3 within the shell",
        dtype="float",
    ),
    "risk_level": ColumnMeta(
        ucd="meta.code.qual",
        unit="",
        description="Density-derived risk classification",
        dtype="str",
    ),
    "data_available": ColumnMeta(
        ucd="meta.code",
        unit="",
        description="True if actual density data was available",
        dtype="bool",
    ),
}

# ---------------------------------------------------------------------------
# Shared -- OMM fields (used by TLEDataResponse + SpaceTrackObjectsResponse)
# ---------------------------------------------------------------------------

OMM_COLUMN_META: dict[str, ColumnMeta] = {
    "NORAD_CAT_ID": ColumnMeta(
        ucd="meta.id;meta.main",
        unit="",
        description="NORAD catalog number",
        dtype="int",
    ),
    "OBJECT_NAME": ColumnMeta(
        ucd="meta.id",
        unit="",
        description="Official name of the space object",
        dtype="str",
    ),
    "OBJECT_ID": ColumnMeta(
        ucd="meta.id.cross",
        unit="",
        description="International designator (COSPAR ID)",
        dtype="str",
    ),
    "EPOCH": ColumnMeta(
        ucd="time.epoch",
        unit="",
        description="Epoch of the orbital element set (ISO 8601)",
        dtype="str",
    ),
    "MEAN_MOTION": ColumnMeta(
        ucd="src.orbital.meanMotion",
        unit="rev/day",
        description="Mean motion in revolutions per day",
        dtype="float",
    ),
    "ECCENTRICITY": ColumnMeta(
        ucd="src.orbital.eccentricity",
        unit="",
        description="Orbital eccentricity (dimensionless)",
        dtype="float",
    ),
    "INCLINATION": ColumnMeta(
        ucd="src.orbital.inclination",
        unit="deg",
        description="Orbital inclination relative to the equatorial plane",
        dtype="float",
    ),
    "RA_OF_ASC_NODE": ColumnMeta(
        ucd="src.orbital.node",
        unit="deg",
        description="Right Ascension of the Ascending Node",
        dtype="float",
    ),
    "ARG_OF_PERICENTER": ColumnMeta(
        ucd="src.orbital.periastron",
        unit="deg",
        description="Argument of pericenter (perigee for Earth orbits)",
        dtype="float",
    ),
    "MEAN_ANOMALY": ColumnMeta(
        ucd="src.orbital.meanAnomaly",
        unit="deg",
        description="Mean anomaly at epoch",
        dtype="float",
    ),
    "BSTAR": ColumnMeta(
        ucd="src.orbital",
        unit="1/earthRadii",
        description="SGP4 drag coefficient (B* parameter)",
        dtype="float",
    ),
    "MEAN_MOTION_DOT": ColumnMeta(
        ucd="src.orbital",
        unit="rev/day2",
        description="First derivative of mean motion (ballistic coefficient)",
        dtype="float",
    ),
    "MEAN_MOTION_DDOT": ColumnMeta(
        ucd="src.orbital",
        unit="rev/day3",
        description="Second derivative of mean motion",
        dtype="float",
    ),
    "REV_AT_EPOCH": ColumnMeta(
        ucd="meta.number",
        unit="",
        description="Revolution number at epoch",
        dtype="int",
    ),
    "CLASSIFICATION_TYPE": ColumnMeta(
        ucd="meta.code",
        unit="",
        description="Security classification (U=unclassified, C=classified, S=secret)",
        dtype="str",
    ),
    "ELEMENT_SET_NO": ColumnMeta(
        ucd="meta.number",
        unit="",
        description="Element set number (incremented on update)",
        dtype="int",
    ),
    "EPHEMERIS_TYPE": ColumnMeta(
        ucd="meta.code",
        unit="",
        description="Ephemeris type (0=SGP4)",
        dtype="int",
    ),
    "OBJECT_TYPE": ColumnMeta(
        ucd="src.class",
        unit="",
        description="Space object type (PAYLOAD, ROCKET BODY, DEBRIS, UNKNOWN)",
        dtype="str",
    ),
    "COUNTRY_CODE": ColumnMeta(
        ucd="meta.id.assoc",
        unit="",
        description="Country/organization responsible for the object",
        dtype="str",
    ),
    "LAUNCH_DATE": ColumnMeta(
        ucd="time.epoch",
        unit="",
        description="Launch date (ISO 8601 date)",
        dtype="str",
    ),
    "RCS_SIZE": ColumnMeta(
        ucd="src.class",
        unit="",
        description="Radar cross-section size category (SMALL, MEDIUM, LARGE)",
        dtype="str",
    ),
}


def get_satellite_column_meta() -> dict[str, dict[str, ColumnMeta]]:
    """Return all satellite column metadata registries.

    Returns a dict keyed by schema name, each value being a dict of
    field name -> ColumnMeta.
    """
    return {
        "OrbitalInfoResponse": ORBITAL_INFO_COLUMN_META,
        "GroundTrackPoint": GROUND_TRACK_COLUMN_META,
        "VisibilityResponse": VISIBILITY_COLUMN_META,
        "HighRiskObjectSchema": HIGH_RISK_OBJECT_COLUMN_META,
        "DensityAnalysisSchema": DENSITY_ANALYSIS_COLUMN_META,
        "OMM": OMM_COLUMN_META,
    }
