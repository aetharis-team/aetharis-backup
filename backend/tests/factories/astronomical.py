"""Factory Boy factories for astronomical data models."""

from __future__ import annotations

from datetime import datetime, timezone

import factory

from backend.shared.data_sources.celestrak import Satellite
from backend.shared.data_sources.spacetrack import SpaceObject

# Valid TLE lines with correct checksums (ISS-based template)
_TLE_LINE1 = "1 25544U 98067A   24045.54896991  .00016717  00000+0  10270-3 0  9103"
_TLE_LINE2 = "2 25544  51.6400 208.9163 0002026 358.0832  54.2643 15.4958164      3"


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
    tle_line1 = _TLE_LINE1
    tle_line2 = _TLE_LINE2
    rcs_size = "MEDIUM"
    epoch = factory.LazyFunction(lambda: datetime(2024, 2, 14, tzinfo=timezone.utc))


class SatelliteFactory(factory.Factory):
    """Factory for Celestrak Satellite instances."""

    class Meta:
        model = Satellite

    name = factory.Sequence(lambda n: f"SAT-{n}")
    norad_id = factory.Sequence(lambda n: 40000 + n)
    intl_designator = factory.LazyAttribute(lambda o: f"2024-{o.norad_id:03d}B")
    tle_line1 = _TLE_LINE1
    tle_line2 = _TLE_LINE2
    epoch = factory.LazyFunction(lambda: datetime(2024, 2, 14, tzinfo=timezone.utc))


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
    TLE_LINE1 = _TLE_LINE1
    TLE_LINE2 = _TLE_LINE2
    RCS_SIZE = "MEDIUM"
    EPOCH = "2024-02-14T13:10:30"
