"""Factory Boy factories for astronomical data models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import factory

from backend.shared.data_sources.celestrak import Satellite
from backend.shared.data_sources.spacetrack import SpaceObject

# OMM fields matching ISS orbital parameters (consistent with former TLE data)
_OMM_FIELDS: dict[str, Any] = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-02-14T13:10:30",
    "MEAN_MOTION": 15.4958164,
    "ECCENTRICITY": 0.0002026,
    "INCLINATION": 51.64,
    "RA_OF_ASC_NODE": 208.9163,
    "ARG_OF_PERICENTER": 358.0832,
    "MEAN_ANOMALY": 54.2643,
    "BSTAR": 0.0001027,
    "MEAN_MOTION_DOT": 0.00016717,
    "MEAN_MOTION_DDOT": 0.0,
    "OBJECT_TYPE": "PAYLOAD",
    "COUNTRY_CODE": "US",
    "LAUNCH_DATE": "1998-11-20",
    "RCS_SIZE": "LARGE",
}


class SpaceObjectFactory(factory.Factory):
    """Factory for SpaceTrack SpaceObject instances."""

    class Meta:
        model = SpaceObject

    name = factory.Sequence(lambda n: f"OBJECT-{n}")
    norad_id = factory.Sequence(lambda n: 25544 + n)
    intl_designator = factory.LazyAttribute(lambda o: f"2024-{o.norad_id:03d}A")
    object_type = "PAYLOAD"
    country = "US"
    launch_date = "2024-01-15"
    rcs_size = "MEDIUM"
    omm = factory.LazyFunction(lambda: dict(_OMM_FIELDS))
    epoch = factory.LazyFunction(lambda: datetime(2024, 2, 14, tzinfo=UTC))


class SatelliteFactory(factory.Factory):
    """Factory for Celestrak Satellite instances."""

    class Meta:
        model = Satellite

    name = factory.Sequence(lambda n: f"SAT-{n}")
    norad_id = factory.Sequence(lambda n: 40000 + n)
    intl_designator = factory.LazyAttribute(lambda o: f"2024-{o.norad_id:03d}B")
    omm = factory.LazyFunction(lambda: dict(_OMM_FIELDS))
    epoch = factory.LazyFunction(lambda: datetime(2024, 2, 14, tzinfo=UTC))


class GpResponseFactory(factory.Factory):
    """Factory for Space-Track GP JSON response entries (dict format)."""

    class Meta:
        model = dict

    NORAD_CAT_ID = factory.Sequence(lambda n: str(25544 + n))
    OBJECT_NAME = factory.Sequence(lambda n: f"GP-OBJECT-{n}")
    OBJECT_ID = factory.LazyAttribute(lambda o: f"2024-{int(o.NORAD_CAT_ID):03d}A")
    OBJECT_TYPE = "PAYLOAD"
    COUNTRY_CODE = "US"
    LAUNCH_DATE = "2024-01-15"
    RCS_SIZE = "MEDIUM"
    EPOCH = "2024-02-14T13:10:30"
    CLASSIFICATION_TYPE = "U"
    EPHEMERIS_TYPE = 0
    ELEMENT_SET_NO = 999
    REV_AT_EPOCH = 0
    MEAN_MOTION = 15.4958164
    ECCENTRICITY = 0.0002026
    INCLINATION = 51.64
    RA_OF_ASC_NODE = 208.9163
    ARG_OF_PERICENTER = 358.0832
    MEAN_ANOMALY = 54.2643
    BSTAR = 0.0001027
    MEAN_MOTION_DOT = 0.00016717
    MEAN_MOTION_DDOT = 0.0
