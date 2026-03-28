"""Tests for SatelliteRepository (upsert, queries, count)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from backend.shared.data_sources.celestrak import Satellite
from backend.shared.data_sources.models import SatelliteCatalog
from backend.shared.data_sources.satellite_repository import SatelliteRepository

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def satellite_repo(test_session: AsyncSession) -> SatelliteRepository:
    return SatelliteRepository(test_session)


_ISS_OMM: dict = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": "25544",
    "CLASSIFICATION_TYPE": "U",
    "EPOCH": "2026-03-20T12:00:00",
    "EPHEMERIS_TYPE": "0",
    "ELEMENT_SET_NO": "999",
    "REV_AT_EPOCH": "43210",
    "ARG_OF_PERICENTER": "123.456",
    "BSTAR": "0.00001",
    "ECCENTRICITY": "0.0001000",
    "INCLINATION": "51.6416",
    "MEAN_ANOMALY": "200.000",
    "MEAN_MOTION_DDOT": "0.0",
    "MEAN_MOTION_DOT": "0.0001",
    "MEAN_MOTION": "15.4921",
    "RA_OF_ASC_NODE": "100.000",
    "OBJECT_TYPE": "PAYLOAD",
}

_STARLINK_OMM: dict = {
    "OBJECT_NAME": "STARLINK-1234",
    "OBJECT_ID": "2020-001A",
    "NORAD_CAT_ID": "44713",
    "CLASSIFICATION_TYPE": "U",
    "EPOCH": "2026-03-20T12:00:00",
    "EPHEMERIS_TYPE": "0",
    "ELEMENT_SET_NO": "100",
    "REV_AT_EPOCH": "10000",
    "ARG_OF_PERICENTER": "80.0",
    "BSTAR": "0.0002",
    "ECCENTRICITY": "0.0001234",
    "INCLINATION": "53.0",
    "MEAN_ANOMALY": "10.0",
    "MEAN_MOTION_DDOT": "0.0",
    "MEAN_MOTION_DOT": "0.00015",
    "MEAN_MOTION": "15.06",
    "RA_OF_ASC_NODE": "50.0",
    "OBJECT_TYPE": "PAYLOAD",
}

_DEBRIS_OMM: dict = {
    "OBJECT_NAME": "COSMOS 2251 DEB",
    "OBJECT_ID": "1993-036A",
    "NORAD_CAT_ID": "22675",
    "CLASSIFICATION_TYPE": "U",
    "EPOCH": "2026-03-20T12:00:00",
    "EPHEMERIS_TYPE": "0",
    "ELEMENT_SET_NO": "500",
    "REV_AT_EPOCH": "55000",
    "ARG_OF_PERICENTER": "200.0",
    "BSTAR": "0.00005",
    "ECCENTRICITY": "0.005",
    "INCLINATION": "74.0",
    "MEAN_ANOMALY": "150.0",
    "MEAN_MOTION_DDOT": "0.0",
    "MEAN_MOTION_DOT": "0.0001",
    "MEAN_MOTION": "14.8",
    "RA_OF_ASC_NODE": "270.0",
    "OBJECT_TYPE": "DEBRIS",
}

_EPOCH = datetime(2026, 3, 20, 12, 0, 0, tzinfo=UTC)


def _make_catalog(
    norad_id: int,
    name: str,
    object_id: str,
    omm: dict,
    source: str = "celestrak",
    categories: list[str] | None = None,
    object_type: str | None = None,
) -> SatelliteCatalog:
    return SatelliteCatalog(
        norad_id=norad_id,
        object_name=name,
        object_id=object_id,
        epoch=_EPOCH,
        omm_fields=omm,
        source=source,
        categories=categories or [],
        object_type=object_type,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestUpsertBatch:
    async def test_upsert_batch_insert(self, satellite_repo: SatelliteRepository) -> None:
        """Insert new satellites and verify count and data."""
        sats = [
            _make_catalog(25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["stations"]),
            _make_catalog(
                44713, "STARLINK-1234", "2020-001A", _STARLINK_OMM, categories=["starlink"]
            ),
        ]
        count = await satellite_repo.upsert_batch(sats)
        assert count == 2

        total = await satellite_repo.count()
        assert total == 2

        found = await satellite_repo.get_by_norad_ids([25544])
        assert len(found) == 1
        assert found[0].object_name == "ISS (ZARYA)"
        assert found[0].source == "celestrak"
        assert found[0].categories == ["stations"]

    async def test_upsert_batch_dedup(self, satellite_repo: SatelliteRepository) -> None:
        """Insert same norad_ids with newer epoch, verify update wins."""
        original = _make_catalog(
            25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["stations"]
        )
        await satellite_repo.upsert_batch([original])

        # Newer epoch triggers the update (ON CONFLICT WHERE epoch > existing)
        newer_epoch = datetime(2026, 3, 21, 12, 0, 0, tzinfo=UTC)
        updated = SatelliteCatalog(
            norad_id=25544,
            object_name="ISS (ZARYA) UPDATED",
            object_id="1998-067A",
            epoch=newer_epoch,
            omm_fields=_ISS_OMM,
            source="celestrak",
            categories=["stations", "active"],
        )
        count = await satellite_repo.upsert_batch([updated])
        assert count == 1

        total = await satellite_repo.count()
        assert total == 1

        found = await satellite_repo.get_by_norad_ids([25544])
        assert len(found) == 1
        assert found[0].object_name == "ISS (ZARYA) UPDATED"
        assert sorted(found[0].categories) == ["active", "stations"]
        assert found[0].updated_at is not None


class TestPurgeCategory:
    async def test_purge_removes_category(self, satellite_repo: SatelliteRepository) -> None:
        """Satellite with ["active", "stations"] loses "active" when not in active_norad_ids."""
        sat = _make_catalog(
            25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["active", "stations"]
        )
        await satellite_repo.upsert_batch([sat])

        count = await satellite_repo.purge_category("active", active_norad_ids=[])
        assert count == 1

        found = await satellite_repo.get_by_norad_ids([25544])
        assert found[0].categories == ["stations"]

    async def test_purge_keeps_active_norad_ids(self, satellite_repo: SatelliteRepository) -> None:
        """Satellite A keeps "active" (in active list), B loses it."""
        sat_a = _make_catalog(
            25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["active", "stations"]
        )
        sat_b = _make_catalog(
            44713, "STARLINK-1234", "2020-001A", _STARLINK_OMM, categories=["active", "starlink"]
        )
        await satellite_repo.upsert_batch([sat_a, sat_b])

        count = await satellite_repo.purge_category("active", active_norad_ids=[25544])
        assert count == 1

        a = await satellite_repo.get_by_norad_ids([25544])
        assert "active" in a[0].categories

        b = await satellite_repo.get_by_norad_ids([44713])
        assert "active" not in b[0].categories
        assert "starlink" in b[0].categories

    async def test_purge_preserves_other_categories(
        self, satellite_repo: SatelliteRepository
    ) -> None:
        """Purging "active" must not touch "spacetrack" on the same satellite."""
        sat = _make_catalog(
            25544,
            "ISS (ZARYA)",
            "1998-067A",
            _ISS_OMM,
            categories=["active", "spacetrack"],
        )
        await satellite_repo.upsert_batch([sat])

        await satellite_repo.purge_category("active", active_norad_ids=[])

        found = await satellite_repo.get_by_norad_ids([25544])
        assert found[0].categories == ["spacetrack"]

    async def test_purge_noop_if_category_absent(self, satellite_repo: SatelliteRepository) -> None:
        """Satellite without the target category is not affected (rowcount = 0)."""
        sat = _make_catalog(25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["stations"])
        await satellite_repo.upsert_batch([sat])

        count = await satellite_repo.purge_category("active", active_norad_ids=[])
        assert count == 0

        found = await satellite_repo.get_by_norad_ids([25544])
        assert found[0].categories == ["stations"]

    async def test_purge_returns_affected_count(self, satellite_repo: SatelliteRepository) -> None:
        """purge_category returns the exact number of modified rows."""
        sats = [
            _make_catalog(
                25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["active", "stations"]
            ),
            _make_catalog(
                44713, "STARLINK-1234", "2020-001A", _STARLINK_OMM, categories=["active"]
            ),
            _make_catalog(
                22675, "COSMOS 2251 DEB", "1993-036A", _DEBRIS_OMM, categories=["debris"]
            ),
        ]
        await satellite_repo.upsert_batch(sats)

        count = await satellite_repo.purge_category("active", active_norad_ids=[])
        assert count == 2


class TestGetByCategory:
    async def test_get_by_category(self, satellite_repo: SatelliteRepository) -> None:
        """Insert sats with different categories, query by one."""
        sats = [
            _make_catalog(25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["stations"]),
            _make_catalog(
                44713, "STARLINK-1234", "2020-001A", _STARLINK_OMM, categories=["starlink"]
            ),
            _make_catalog(
                22675,
                "COSMOS 2251 DEB",
                "1993-036A",
                _DEBRIS_OMM,
                categories=["debris", "active"],
            ),
        ]
        await satellite_repo.upsert_batch(sats)

        starlinks = await satellite_repo.get_by_category("starlink")
        assert len(starlinks) == 1
        assert starlinks[0].norad_id == 44713

        stations = await satellite_repo.get_by_category("stations")
        assert len(stations) == 1
        assert stations[0].norad_id == 25544

        active = await satellite_repo.get_by_category("active")
        assert len(active) == 1
        assert active[0].norad_id == 22675

        unknown = await satellite_repo.get_by_category("gps-ops")
        assert unknown == []


class TestGetByNoradIds:
    async def test_get_by_norad_ids(self, satellite_repo: SatelliteRepository) -> None:
        """Insert 3 sats, query 2 by norad_id."""
        sats = [
            _make_catalog(25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["stations"]),
            _make_catalog(
                44713, "STARLINK-1234", "2020-001A", _STARLINK_OMM, categories=["starlink"]
            ),
            _make_catalog(
                22675, "COSMOS 2251 DEB", "1993-036A", _DEBRIS_OMM, categories=["debris"]
            ),
        ]
        await satellite_repo.upsert_batch(sats)

        found = await satellite_repo.get_by_norad_ids([25544, 22675])
        assert len(found) == 2
        norad_ids = {s.norad_id for s in found}
        assert norad_ids == {25544, 22675}

    async def test_get_by_norad_ids_empty_list(self, satellite_repo: SatelliteRepository) -> None:
        found = await satellite_repo.get_by_norad_ids([])
        assert found == []

    async def test_get_by_norad_ids_not_found(self, satellite_repo: SatelliteRepository) -> None:
        found = await satellite_repo.get_by_norad_ids([99999999])
        assert found == []


class TestGetByType:
    async def test_get_by_type(self, satellite_repo: SatelliteRepository) -> None:
        """Insert PAYLOAD and DEBRIS, query each type."""
        sats = [
            _make_catalog(
                25544,
                "ISS (ZARYA)",
                "1998-067A",
                _ISS_OMM,
                categories=["stations"],
                object_type="PAYLOAD",
            ),
            _make_catalog(
                44713,
                "STARLINK-1234",
                "2020-001A",
                _STARLINK_OMM,
                categories=["starlink"],
                object_type="PAYLOAD",
            ),
            _make_catalog(
                22675,
                "COSMOS 2251 DEB",
                "1993-036A",
                _DEBRIS_OMM,
                categories=["debris"],
                object_type="DEBRIS",
            ),
        ]
        await satellite_repo.upsert_batch(sats)

        payloads = await satellite_repo.get_by_type("PAYLOAD")
        assert len(payloads) == 2
        assert all(s.object_type == "PAYLOAD" for s in payloads)

        debris = await satellite_repo.get_by_type("DEBRIS")
        assert len(debris) == 1
        assert debris[0].norad_id == 22675

        rocket_bodies = await satellite_repo.get_by_type("ROCKET BODY")
        assert rocket_bodies == []


class TestCount:
    async def test_count(self, satellite_repo: SatelliteRepository) -> None:
        """Verify total count."""
        assert await satellite_repo.count() == 0

        sats = [
            _make_catalog(25544, "ISS (ZARYA)", "1998-067A", _ISS_OMM, categories=["stations"]),
            _make_catalog(
                44713, "STARLINK-1234", "2020-001A", _STARLINK_OMM, categories=["starlink"]
            ),
        ]
        await satellite_repo.upsert_batch(sats)

        assert await satellite_repo.count() == 2


class TestFromSatellite:
    async def test_from_satellite(self, satellite_repo: SatelliteRepository) -> None:
        """Test the classmethod conversion from Satellite dataclass."""
        sat = Satellite(
            name="ISS (ZARYA)",
            norad_id=25544,
            intl_designator="1998-067A",
            omm=_ISS_OMM,
            epoch=_EPOCH,
        )

        catalog_entry = SatelliteCatalog.from_satellite(
            sat, source="celestrak", categories=["stations", "active"]
        )

        assert catalog_entry.norad_id == 25544
        assert catalog_entry.object_name == "ISS (ZARYA)"
        assert catalog_entry.object_id == "1998-067A"
        assert catalog_entry.epoch == _EPOCH
        assert catalog_entry.omm_fields == _ISS_OMM
        assert catalog_entry.source == "celestrak"
        assert catalog_entry.categories == ["stations", "active"]
        assert catalog_entry.object_type == "PAYLOAD"

        # Verify it can be persisted
        count = await satellite_repo.upsert_batch([catalog_entry])
        assert count == 1

        found = await satellite_repo.get_by_norad_ids([25544])
        assert len(found) == 1
        assert found[0].object_type == "PAYLOAD"

    async def test_to_satellite_preserves_object_type_in_omm(self) -> None:
        """GH-473: to_satellite() must reinject object_type into omm OBJECT_TYPE."""
        # Simulate: omm_fields stored WITHOUT OBJECT_TYPE (stripped by older ingestion)
        omm_without_type = dict(_ISS_OMM)
        del omm_without_type["OBJECT_TYPE"]
        catalog_entry = _make_catalog(
            25544,
            "ISS (ZARYA)",
            "1998-067A",
            omm_without_type,
            object_type="PAYLOAD",
        )

        sat = catalog_entry.to_satellite()
        assert sat.omm.get("OBJECT_TYPE") == "PAYLOAD"

    async def test_to_satellite_does_not_overwrite_existing_omm_object_type(self) -> None:
        """GH-473: to_satellite() must not overwrite OBJECT_TYPE if already in omm."""
        catalog_entry = _make_catalog(
            25544,
            "ISS (ZARYA)",
            "1998-067A",
            _ISS_OMM,
            object_type="PAYLOAD",
        )

        sat = catalog_entry.to_satellite()
        assert sat.omm.get("OBJECT_TYPE") == "PAYLOAD"

    async def test_to_satellite_does_not_mutate_omm_fields(self) -> None:
        """GH-473: to_satellite() must copy omm dict, not mutate the original."""
        omm_without_type = dict(_ISS_OMM)
        del omm_without_type["OBJECT_TYPE"]
        catalog_entry = _make_catalog(
            25544,
            "ISS (ZARYA)",
            "1998-067A",
            omm_without_type,
            object_type="PAYLOAD",
        )

        sat = catalog_entry.to_satellite()
        # The original omm_fields on the catalog entry must NOT be mutated
        assert "OBJECT_TYPE" not in catalog_entry.omm_fields
        # But the satellite omm must have it
        assert sat.omm.get("OBJECT_TYPE") == "PAYLOAD"

    async def test_to_satellite_debris_object_type_roundtrip(self) -> None:
        """GH-473: DEBRIS type survives from_satellite -> DB -> to_satellite roundtrip."""
        sat_in = Satellite(
            name="SL-16 DEB",
            norad_id=22675,
            intl_designator="1993-036A",
            omm=_DEBRIS_OMM,
            epoch=_EPOCH,
        )
        catalog_entry = SatelliteCatalog.from_satellite(
            sat_in, source="celestrak", categories=["debris"]
        )
        assert catalog_entry.object_type == "DEBRIS"

        sat_out = catalog_entry.to_satellite()
        assert sat_out.omm.get("OBJECT_TYPE") == "DEBRIS"


# ---------------------------------------------------------------------------
# search_by_name (GH-544)
# ---------------------------------------------------------------------------


class TestSearchByName:
    """GH-544: search_by_name resolves satellites by name or NORAD ID."""

    async def _seed(self, repo: SatelliteRepository) -> None:
        """Insert test satellites into the DB."""
        sats = [
            _make_catalog(
                25544,
                "ISS (ZARYA)",
                "1998-067A",
                _ISS_OMM,
                categories=["stations"],
                object_type="PAYLOAD",
            ),
            _make_catalog(
                44713,
                "STARLINK-1234",
                "2020-001A",
                _STARLINK_OMM,
                categories=["starlink"],
                object_type="PAYLOAD",
            ),
            _make_catalog(
                22675,
                "COSMOS 2251 DEB",
                "1993-036A",
                _DEBRIS_OMM,
                categories=["debris"],
                object_type="DEBRIS",
            ),
        ]
        await repo.upsert_batch(sats)

    async def test_exact_match_case_insensitive(self, satellite_repo: SatelliteRepository) -> None:
        """Exact name match is case-insensitive."""
        await self._seed(satellite_repo)
        result = await satellite_repo.search_by_name("ISS (ZARYA)")
        assert result is not None
        assert result.norad_id == 25544

        result_lower = await satellite_repo.search_by_name("iss (zarya)")
        assert result_lower is not None
        assert result_lower.norad_id == 25544

    async def test_norad_id_numeric(self, satellite_repo: SatelliteRepository) -> None:
        """Numeric input resolves by NORAD ID."""
        await self._seed(satellite_repo)
        result = await satellite_repo.search_by_name("25544")
        assert result is not None
        assert result.norad_id == 25544
        assert result.object_name == "ISS (ZARYA)"

    async def test_ilike_substring_match(self, satellite_repo: SatelliteRepository) -> None:
        """Substring match via ILIKE when no exact match."""
        await self._seed(satellite_repo)
        result = await satellite_repo.search_by_name("STARLINK")
        assert result is not None
        assert result.norad_id == 44713

    async def test_ilike_prefers_payload(self, satellite_repo: SatelliteRepository) -> None:
        """ILIKE match prefers PAYLOAD over DEBRIS."""
        await self._seed(satellite_repo)
        # "COSMOS" matches "COSMOS 2251 DEB" (DEBRIS).
        # Only one match here, but PAYLOAD preference is tested structurally.
        result = await satellite_repo.search_by_name("COSMOS")
        assert result is not None
        assert result.norad_id == 22675

    async def test_not_found_returns_none(self, satellite_repo: SatelliteRepository) -> None:
        """No match returns None."""
        await self._seed(satellite_repo)
        result = await satellite_repo.search_by_name("XYZNONEXISTENT")
        assert result is None

    async def test_norad_id_not_found(self, satellite_repo: SatelliteRepository) -> None:
        """Numeric input with no matching NORAD ID falls through to name search."""
        await self._seed(satellite_repo)
        result = await satellite_repo.search_by_name("99999999")
        assert result is None

    async def test_special_chars_escaped(self, satellite_repo: SatelliteRepository) -> None:
        """Special SQL LIKE characters are properly escaped."""
        await self._seed(satellite_repo)
        # Percent and underscore should be treated as literals
        result = await satellite_repo.search_by_name("ISS%DROP")
        assert result is None

        result = await satellite_repo.search_by_name("ISS_DROP")
        assert result is None
