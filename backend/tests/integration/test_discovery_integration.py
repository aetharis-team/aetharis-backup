"""Tests d'intégration pour le module Discovery Engine avec vraie DB.

Flux simple : créer une règle, instancier le service, vérifier list_pois et get_stats.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.discovery_engine.models import DiscoveryRule
from backend.modules.discovery_engine.service import DiscoveryService

pytestmark = pytest.mark.integration


class TestDiscoveryServiceIntegration:
    """Flux d'intégration basique avec vraie DB (via test_session de conftest.py)."""

    async def test_list_pois_empty_and_get_stats(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """Créer une règle en DB, puis vérifier que list_pois est vide et get_stats retourne des compteurs à 0."""
        # 1. Créer une DiscoveryRule directement en DB
        rule = DiscoveryRule(
            name="integ_test_rule",
            conditions=[{"field": "pmra", "operator": ">", "value": 50.0}],
            priority="medium",
            user_id=user_id,
        )
        test_session.add(rule)
        await test_session.commit()
        await test_session.refresh(rule)

        # 2. Instancier le service avec la session de test
        svc = DiscoveryService(db=test_session)

        # 3. list_pois doit retourner vide
        result = await svc.list_pois(user_id)
        assert result.total == 0
        assert result.pois == []

        # 4. get_stats doit retourner des compteurs à 0
        stats = await svc.get_stats(user_id)
        assert stats["total"] == 0
        assert "rules" in stats
