"""Tests for ExternalPOIRepository -- external POI CRUD and matching."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.discovery_engine.external_poi_repository import ExternalPOIRepository
from backend.modules.discovery_engine.models import DiscoveryRule
from backend.modules.discovery_engine.poi_repository import POIRepository


@pytest.fixture
async def ext_repo(test_session: AsyncSession) -> ExternalPOIRepository:
    """ExternalPOIRepository bound to test session."""
    return ExternalPOIRepository(test_session)


@pytest.fixture
async def repo(test_session: AsyncSession) -> POIRepository:
    """POIRepository bound to test session (for link_match tests that need POIs)."""
    return POIRepository(test_session)


class TestExternalPOI:
    """External POI CRUD and matching."""

    async def test_create_external_poi(
        self, ext_repo: ExternalPOIRepository, user_id: uuid.UUID
    ) -> None:
        epoi = await ext_repo.create_external_poi(
            user_id=user_id,
            external_id="SIMBAD:HD 123",
            source="simbad",
            ra=120.0,
            dec=-30.0,
            name="HD 123",
            object_type="Star",
            magnitude=8.5,
        )
        assert epoi.id is not None
        assert epoi.external_id == "SIMBAD:HD 123"

    async def test_batch_create_external(
        self, ext_repo: ExternalPOIRepository, user_id: uuid.UUID
    ) -> None:
        data = [
            {
                "external_id": f"SIMBAD:X{i}",
                "source": "simbad",
                "ra": 10.0 + i,
                "dec": 20.0,
                "name": f"X{i}",
            }
            for i in range(3)
        ]
        count = await ext_repo.create_external_pois_batch(data, user_id=user_id)
        assert count == 3

    async def test_find_nearby(self, ext_repo: ExternalPOIRepository, user_id: uuid.UUID) -> None:
        await ext_repo.create_external_poi(
            user_id=user_id,
            external_id="NEAR",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="Near",
        )
        await ext_repo.create_external_poi(
            user_id=user_id,
            external_id="FAR",
            source="simbad",
            ra=100.0,
            dec=80.0,
            name="Far",
        )
        nearby = await ext_repo.find_nearby_external(
            user_id=user_id, ra=10.01, dec=20.01, radius_deg=0.1
        )
        assert len(nearby) == 1
        assert nearby[0].external_id == "NEAR"

    async def test_link_match(
        self,
        repo: POIRepository,
        ext_repo: ExternalPOIRepository,
        db_rule: DiscoveryRule,
        user_id: uuid.UUID,
    ) -> None:
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=10.0,
            dec=20.0,
            source_data={},
        )
        epoi = await ext_repo.create_external_poi(
            user_id=user_id,
            external_id="SIMBAD:M1",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="M1",
        )
        match = await ext_repo.link_match(
            poi_id=poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=1.5,
            confidence=0.95,
        )
        assert match.separation_arcsec == 1.5

    async def test_get_matches_for_poi(
        self,
        repo: POIRepository,
        ext_repo: ExternalPOIRepository,
        db_rule: DiscoveryRule,
        user_id: uuid.UUID,
    ) -> None:
        poi = await repo.create_poi(
            user_id=user_id,
            source_id="s1",
            rule_id=db_rule.id,
            rule_name="r",
            ra=10.0,
            dec=20.0,
            source_data={},
        )
        epoi = await ext_repo.create_external_poi(
            user_id=user_id,
            external_id="SIMBAD:M2",
            source="simbad",
            ra=10.0,
            dec=20.0,
            name="M2",
        )
        await ext_repo.link_match(
            poi_id=poi.id,
            external_poi_id=epoi.id,
            separation_arcsec=2.0,
            confidence=0.9,
        )
        matches = await ext_repo.get_matches_for_poi(poi.id)
        assert len(matches) == 1
        assert matches[0].external_poi.name == "M2"
