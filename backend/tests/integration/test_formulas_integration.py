"""Tests d'intégration pour le module formulas avec vraie DB.

Cycle CRUD complet : création -> lecture -> modification -> vérification persistance.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import NotFoundError
from backend.core.models import UserRole
from backend.modules.formulas.service import FormulaService
from backend.shared.formula_repository import FormulaRepository

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _seed_formula(session: AsyncSession, key: str = "integ.test_formula") -> None:
    """Insère une formule de test dans la DB."""
    repo = FormulaRepository(session)
    await repo.create_formula(
        key=key,
        name="Integration Test Formula",
        description="Formule pour tests d'intégration",
        expression="a + b * 2",
        parameters={"a": {"default": 1}, "b": {"default": 3}},
        category="testing",
        is_system=False,
    )
    await session.commit()


# ---------------------------------------------------------------------------
# TestFormulaCRUD
# ---------------------------------------------------------------------------


class TestFormulaCRUD:
    """Cycle CRUD complet avec vraie DB (via test_session de conftest.py)."""

    async def test_create_and_read(self, test_session: AsyncSession) -> None:
        """Créer une formule en DB via le service, puis la relire."""
        await _seed_formula(test_session)
        svc = FormulaService(test_session)
        formula = await svc.get_formula("integ.test_formula")
        assert formula.key == "integ.test_formula"
        assert formula.name == "Integration Test Formula"
        assert formula.expression == "a + b * 2"
        assert formula.version == 1

    async def test_update_persists(self, test_session: AsyncSession, user_id: uuid.UUID) -> None:
        """Modifier une formule et vérifier la persistance."""
        await _seed_formula(test_session)
        svc = FormulaService(test_session)

        from unittest.mock import MagicMock

        body = MagicMock()
        body.expression = "2 + 3 * 4"  # expression constante (valide sans variables)
        body.parameters = None
        body.latex = None
        body.name = "Updated Formula"
        body.description = None
        body.category = None
        body.validity_range_min = None
        body.validity_range_max = None
        body.source = None
        body.change_summary = "test update"

        updated = await svc.update_formula("integ.test_formula", body, user_id)
        assert updated.version == 2
        assert updated.name == "Updated Formula"
        assert updated.expression == "2 + 3 * 4"

        # Relecture pour confirmer la persistance
        reloaded = await svc.get_formula("integ.test_formula")
        assert reloaded.version == 2
        assert reloaded.expression == "2 + 3 * 4"

    async def test_version_history_after_update(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """Après une mise à jour, l'historique des versions contient le snapshot précédent."""
        await _seed_formula(test_session)
        svc = FormulaService(test_session)

        from unittest.mock import MagicMock

        body = MagicMock()
        body.expression = None  # ne change pas l'expression
        body.parameters = None
        body.latex = None
        body.name = "Version Test"
        body.description = None
        body.category = None
        body.validity_range_min = None
        body.validity_range_max = None
        body.source = None
        body.change_summary = "changed name"

        await svc.update_formula("integ.test_formula", body, user_id)
        formula, versions = await svc.list_versions("integ.test_formula")
        assert formula.version == 2
        assert len(versions) == 1
        assert versions[0].expression == "a + b * 2"  # snapshot de l'ancienne version

    async def test_preview_with_real_engine(self, test_session: AsyncSession) -> None:
        """Preview d'une formule avec le vrai FormulaEngine (pas de mock)."""
        await _seed_formula(test_session)
        svc = FormulaService(test_session)
        result, expr, _variables = await svc.preview_formula(
            "integ.test_formula", {"a": 5, "b": 10}, None, UserRole.USER
        )
        # expression = "a + b * 2" -> 5 + 10 * 2 = 25
        assert result == 25
        assert expr == "a + b * 2"

    async def test_get_nonexistent_raises(self, test_session: AsyncSession) -> None:
        """Lecture d'une formule inexistante -> NotFoundError."""
        svc = FormulaService(test_session)
        with pytest.raises(NotFoundError, match="Formula not found"):
            await svc.get_formula("nonexistent.key")

    async def test_revert_roundtrip(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """Update puis revert : l'expression revient à l'état initial."""
        await _seed_formula(test_session)
        svc = FormulaService(test_session)

        from unittest.mock import MagicMock

        body = MagicMock()
        body.expression = "100 + 200"  # expression constante (valide sans variables)
        body.parameters = None
        body.latex = None
        body.name = None
        body.description = None
        body.category = None
        body.validity_range_min = None
        body.validity_range_max = None
        body.source = None
        body.change_summary = "big change"

        await svc.update_formula("integ.test_formula", body, user_id)
        formula = await svc.get_formula("integ.test_formula")
        assert formula.expression == "100 + 200"
        assert formula.version == 2

        # Revert à la version 1
        reverted = await svc.revert_formula("integ.test_formula", 1, user_id)
        assert reverted.expression == "a + b * 2"
        assert reverted.version == 3  # revert incrémente la version


# ---------------------------------------------------------------------------
# TestUserOverridesIntegration
# ---------------------------------------------------------------------------


class TestUserOverridesIntegration:
    """Overrides utilisateur avec vraie DB."""

    async def test_upsert_and_read_override(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """Créer un override et le relire."""
        await _seed_formula(test_session)
        svc = FormulaService(test_session)
        override = await svc.upsert_user_override(
            user_id, "integ.test_formula", {"a": 42}
        )
        assert override.formula_key == "integ.test_formula"
        assert override.parameters == {"a": 42}

        # Relecture
        reloaded = await svc.get_user_override(user_id, "integ.test_formula")
        assert reloaded.parameters == {"a": 42}

    async def test_update_existing_override(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """Modifier un override existant."""
        await _seed_formula(test_session)
        svc = FormulaService(test_session)
        await svc.upsert_user_override(user_id, "integ.test_formula", {"a": 1})
        updated = await svc.upsert_user_override(
            user_id, "integ.test_formula", {"a": 999}
        )
        assert updated.parameters == {"a": 999}

    async def test_delete_override(
        self, test_session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        """Supprimer un override, puis vérifier qu'il n'existe plus."""
        await _seed_formula(test_session)
        svc = FormulaService(test_session)
        await svc.upsert_user_override(user_id, "integ.test_formula", {"a": 50})
        await svc.delete_user_override(user_id, "integ.test_formula")

        with pytest.raises(NotFoundError, match="No override found"):
            await svc.get_user_override(user_id, "integ.test_formula")
