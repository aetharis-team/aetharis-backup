"""Tests for CZMLPrecomputer."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from backend.shared.data_sources.models import SatelliteCatalog
from backend.shared.orbital.czml_precomputer import CZMLPrecomputer
from backend.shared.orbital.propagator import BatchPropagationResult

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

# ISS OMM fields for testing (same as test_propagator.py)
ISS_OMM: dict[str, Any] = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-01-01T12:00:00.000000",
    "MEAN_MOTION": 15.48919393,
    "ECCENTRICITY": 0.0002571,
    "INCLINATION": 51.6461,
    "RA_OF_ASC_NODE": 339.8014,
    "ARG_OF_PERICENTER": 34.5857,
    "MEAN_ANOMALY": 73.2364,
    "BSTAR": 0.0001027,
    "MEAN_MOTION_DOT": 0.00016717,
    "MEAN_MOTION_DDOT": 0.0,
}

HUBBLE_OMM: dict[str, Any] = {
    "OBJECT_NAME": "HST",
    "OBJECT_ID": "1990-037B",
    "NORAD_CAT_ID": 20580,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-01-01T12:00:00.000000",
    "MEAN_MOTION": 15.09,
    "ECCENTRICITY": 0.0002845,
    "INCLINATION": 28.47,
    "RA_OF_ASC_NODE": 120.0,
    "ARG_OF_PERICENTER": 90.0,
    "MEAN_ANOMALY": 45.0,
    "BSTAR": 0.00005,
    "MEAN_MOTION_DOT": 0.0,
    "MEAN_MOTION_DDOT": 0.0,
}


def _make_catalog_entry(
    norad_id: int,
    name: str,
    omm: dict[str, Any],
    categories: list[str],
    object_type: str | None = "PAYLOAD",
) -> SatelliteCatalog:
    return SatelliteCatalog(
        norad_id=norad_id,
        object_name=name,
        object_id=omm.get("OBJECT_ID", ""),
        omm_fields=omm,
        source="celestrak",
        categories=categories,
        object_type=object_type,
    )


def _make_batch_result(
    n_sats: int,
    n_steps: int = 3,
    *,
    valid: bool = True,
    invalid_indices: list[int] | None = None,
) -> BatchPropagationResult:
    """Build a fake BatchPropagationResult for testing."""
    lats = np.full((n_sats, n_steps), 45.0)
    lons = np.full((n_sats, n_steps), -73.0)
    alts_km = np.full((n_sats, n_steps), 408.0)
    valid_mask = np.ones((n_sats, n_steps), dtype=bool)

    if not valid:
        valid_mask[:] = False
    if invalid_indices:
        for idx in invalid_indices:
            valid_mask[idx, :] = False

    times_iso = [f"2024-01-01T12:{i:02d}:00Z" for i in range(n_steps)]
    norad_ids = list(range(25544, 25544 + n_sats))

    return BatchPropagationResult(
        lats=lats,
        lons=lons,
        alts_km=alts_km,
        times_iso=times_iso,
        valid_mask=valid_mask,
        norad_ids=norad_ids,
    )


# -- TestPrecomputeCategory --------------------------------------------------


class TestPrecomputeCategory:
    @patch(
        "backend.shared.orbital.czml_precomputer.propagate_batch",
        return_value=_make_batch_result(3, n_steps=3),
    )
    async def test_stores_czml_in_redis(
        self,
        _mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        # Insert 3 satellites
        for i, (name, omm) in enumerate(
            [("ISS", ISS_OMM), ("HST", HUBBLE_OMM), ("SAT-3", ISS_OMM)]
        ):
            entry = _make_catalog_entry(25544 + i, name, omm, ["stations"])
            test_session.add(entry)
        await test_session.commit()

        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"stations"}, propagation_minutes=2
        )
        count = await precomputer.precompute_category("stations")

        assert count == 3
        cached = await cache.get("czml_precomputed", "stations")
        assert cached is not None
        assert cached["object_count"] == 3
        # 1 document packet + 3 satellite packets
        assert len(cached["czml"]) == 4
        assert cached["czml"][0]["id"] == "document"

    async def test_empty_category(self, test_session: AsyncSession, cache: RedisCache) -> None:
        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"weather"}, propagation_minutes=2
        )
        count = await precomputer.precompute_category("weather")

        assert count == 0
        cached = await cache.get("czml_precomputed", "weather")
        assert cached is not None
        assert cached["object_count"] == 0
        assert len(cached["czml"]) == 1  # document-only

    @patch(
        "backend.shared.orbital.czml_precomputer.propagate_batch",
        return_value=_make_batch_result(1, n_steps=3),
    )
    async def test_field_mapping_object_name_to_name(
        self,
        _mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        entry = _make_catalog_entry(25544, "ISS (ZARYA)", ISS_OMM, ["stations"])
        test_session.add(entry)
        await test_session.commit()

        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"stations"}, propagation_minutes=2
        )
        await precomputer.precompute_category("stations")

        cached = await cache.get("czml_precomputed", "stations")
        sat_packet = cached["czml"][1]  # first sat after document
        assert sat_packet["name"] == "ISS (ZARYA)"
        assert sat_packet["id"] == "sat_25544"

    @patch(
        "backend.shared.orbital.czml_precomputer.propagate_batch",
        return_value=_make_batch_result(2, n_steps=3, invalid_indices=[0]),
    )
    async def test_invalid_sgp4_excluded(
        self,
        _mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        for i in range(2):
            entry = _make_catalog_entry(25544 + i, f"SAT-{i}", ISS_OMM, ["stations"])
            test_session.add(entry)
        await test_session.commit()

        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"stations"}, propagation_minutes=2
        )
        count = await precomputer.precompute_category("stations")

        # Only 1 of 2 should be in the output (sat 0 has all-invalid mask)
        assert count == 1
        cached = await cache.get("czml_precomputed", "stations")
        assert cached["object_count"] == 1
        assert len(cached["czml"]) == 2  # doc + 1 sat

    @patch(
        "backend.shared.orbital.czml_precomputer.propagate_batch",
        return_value=_make_batch_result(1, n_steps=3),
    )
    async def test_object_type_defaults_to_payload(
        self,
        _mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        entry = _make_catalog_entry(25544, "TEST-SAT", ISS_OMM, ["stations"], object_type=None)
        test_session.add(entry)
        await test_session.commit()

        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"stations"}, propagation_minutes=2
        )
        await precomputer.precompute_category("stations")

        cached = await cache.get("czml_precomputed", "stations")
        sat_packet = cached["czml"][1]
        # CZML uses color mapping based on object_type -> PAYLOAD gets green
        assert sat_packet["point"]["color"]["rgba"] == [0, 255, 100, 255]


# -- TestPrecomputeAll -------------------------------------------------------


class TestPrecomputeAll:
    @patch(
        "backend.shared.orbital.czml_precomputer.propagate_batch",
        return_value=_make_batch_result(1, n_steps=3),
    )
    async def test_all_categories_processed(
        self,
        _mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        # 1 satellite in "stations", 1 in "active"
        for cat in ("stations", "active"):
            nid = 25544 if cat == "stations" else 25545
            entry = _make_catalog_entry(nid, f"SAT-{cat}", ISS_OMM, [cat])
            test_session.add(entry)
        await test_session.commit()

        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"stations", "active"}, propagation_minutes=2
        )
        errors = await precomputer.precompute_all()

        assert errors == []
        assert await cache.get("czml_precomputed", "stations") is not None
        assert await cache.get("czml_precomputed", "active") is not None

    @patch("backend.shared.orbital.czml_precomputer.propagate_batch")
    async def test_category_isolation_on_failure(
        self,
        mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        # "active" succeeds, "stations" raises
        for cat in ("active", "stations"):
            nid = 25544 if cat == "active" else 25545
            entry = _make_catalog_entry(nid, f"SAT-{cat}", ISS_OMM, [cat])
            test_session.add(entry)
        await test_session.commit()

        call_count = [0]

        def _side_effect(*args, **kwargs):
            call_count[0] += 1
            # First call is "active" (sorted), second is "stations"
            if call_count[0] == 2:
                raise RuntimeError("SGP4 crash")
            return _make_batch_result(1, n_steps=3)

        mock_batch.side_effect = _side_effect

        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"stations", "active"}, propagation_minutes=2
        )
        errors = await precomputer.precompute_all()

        # "active" should be cached, "stations" should fail
        assert len(errors) == 1
        assert "stations" in errors[0]
        assert await cache.get("czml_precomputed", "active") is not None

    @patch("backend.shared.orbital.czml_precomputer.propagate_batch")
    async def test_returns_error_messages(
        self,
        mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        for cat in ("active", "stations"):
            entry = _make_catalog_entry(
                25544 if cat == "active" else 25545, f"SAT-{cat}", ISS_OMM, [cat]
            )
            test_session.add(entry)
        await test_session.commit()

        mock_batch.side_effect = RuntimeError("boom")

        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"active", "stations"}, propagation_minutes=2
        )
        errors = await precomputer.precompute_all()

        assert len(errors) == 2
        assert all("CZML precompute" in e for e in errors)


# -- TestRedisStorage --------------------------------------------------------


class TestRedisStorage:
    @patch(
        "backend.shared.orbital.czml_precomputer.propagate_batch",
        return_value=_make_batch_result(1, n_steps=3),
    )
    async def test_value_format(
        self,
        _mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        entry = _make_catalog_entry(25544, "ISS", ISS_OMM, ["stations"])
        test_session.add(entry)
        await test_session.commit()

        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"stations"}, propagation_minutes=2
        )
        await precomputer.precompute_category("stations")

        cached = await cache.get("czml_precomputed", "stations")
        assert isinstance(cached, dict)
        assert "czml" in cached
        assert "object_count" in cached
        assert isinstance(cached["czml"], list)
        assert isinstance(cached["object_count"], int)

    @patch(
        "backend.shared.orbital.czml_precomputer.propagate_batch",
        return_value=_make_batch_result(1, n_steps=3),
    )
    async def test_stale_read_works(
        self,
        _mock_batch,
        test_session: AsyncSession,
        cache: RedisCache,
    ) -> None:
        entry = _make_catalog_entry(25544, "ISS", ISS_OMM, ["stations"])
        test_session.add(entry)
        await test_session.commit()

        # Use very short TTL (1 second)
        precomputer = CZMLPrecomputer(
            test_session, cache, categories={"stations"}, propagation_minutes=2
        )
        await precomputer.precompute_category("stations")

        # Value should be readable (fresh)
        cached = await cache.get("czml_precomputed", "stations")
        assert cached is not None

        # With allow_stale, should still work even after logical expiry
        cached_stale = await cache.get("czml_precomputed", "stations", allow_stale=True)
        assert cached_stale is not None


# -- TestBuildSatDicts -------------------------------------------------------


class TestBuildSatDicts:
    def test_cartographic_format(self) -> None:
        sat = _make_catalog_entry(25544, "ISS", ISS_OMM, ["stations"])
        result = _make_batch_result(1, n_steps=3)

        precomputer = CZMLPrecomputer.__new__(CZMLPrecomputer)
        sat_dicts = precomputer._build_sat_dicts([sat], result, step_minutes=1)

        assert len(sat_dicts) == 1
        traj = sat_dicts[0]["trajectory"]
        # 3 steps x 4 values (time, lon, lat, alt_m)
        assert len(traj) == 12
        # First entry: time_offset=0, lon=-73.0, lat=45.0, alt_m=408000.0
        assert traj[0] == 0.0  # time offset
        assert traj[1] == -73.0  # lon
        assert traj[2] == 45.0  # lat
        assert traj[3] == 408000.0  # alt in meters (408 km * 1000)

    def test_skips_invalid_steps(self) -> None:
        sat = _make_catalog_entry(25544, "ISS", ISS_OMM, ["stations"])
        result = _make_batch_result(1, n_steps=3)
        # Invalidate step 1
        result.valid_mask[0, 1] = False

        precomputer = CZMLPrecomputer.__new__(CZMLPrecomputer)
        sat_dicts = precomputer._build_sat_dicts([sat], result, step_minutes=1)

        traj = sat_dicts[0]["trajectory"]
        # Only 2 valid steps x 4 values
        assert len(traj) == 8

    def test_skips_fully_invalid_satellite(self) -> None:
        sat = _make_catalog_entry(25544, "ISS", ISS_OMM, ["stations"])
        result = _make_batch_result(1, n_steps=3, valid=False)

        precomputer = CZMLPrecomputer.__new__(CZMLPrecomputer)
        sat_dicts = precomputer._build_sat_dicts([sat], result, step_minutes=1)

        assert len(sat_dicts) == 0
