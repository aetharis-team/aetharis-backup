"""Tests unitaires pour FormulaService (backend.modules.formulas.service).

Teste la logique métier du service avec des mocks (pas de vraie DB).
Les tests API (router) sont dans backend/tests/unit/api/test_formulas.py.
"""

from __future__ import annotations

import uuid
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.core.exceptions import DomainValidationError, ForbiddenError, NotFoundError
from backend.core.models import UserRole
from backend.modules.formulas.service import FormulaService

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _fake_formula(**overrides: Any) -> MagicMock:
    """Crée un faux objet Formula avec des valeurs par défaut."""
    defaults = {
        "id": uuid.uuid4(),
        "key": "test.formula",
        "name": "Test Formula",
        "expression": "x + y",
        "parameters": {"x": {"default": 1}, "y": {"default": 2}},
        "version": 1,
        "module": "test",
        "category": "testing",
        "is_system": False,
    }
    defaults.update(overrides)
    formula = MagicMock()
    for k, v in defaults.items():
        setattr(formula, k, v)
    return formula


def _make_service(repo_mock: AsyncMock | None = None) -> tuple[FormulaService, AsyncMock, AsyncMock]:
    """Crée un FormulaService avec un repo et une session mockés.

    Retourne (service, repo_mock, db_mock).
    """
    db_mock = AsyncMock()
    svc = FormulaService(db_mock)
    if repo_mock is None:
        repo_mock = AsyncMock()
    svc._repo = repo_mock
    return svc, repo_mock, db_mock


# ---------------------------------------------------------------------------
# TestGetFormulaOrRaise
# ---------------------------------------------------------------------------


class TestGetFormulaOrRaise:
    """Helper _get_formula_or_raise : NotFoundError si la clé n'existe pas."""

    async def test_raises_not_found_when_missing(self) -> None:
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = None
        with pytest.raises(NotFoundError, match="Formula not found"):
            await svc._get_formula_or_raise("nonexistent.key")

    async def test_returns_formula_when_found(self) -> None:
        formula = _fake_formula()
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula
        result = await svc._get_formula_or_raise("test.formula")
        assert result is formula


# ---------------------------------------------------------------------------
# TestListFormulas
# ---------------------------------------------------------------------------


class TestListFormulas:
    """FormulaService.list_formulas délègue au repository."""

    async def test_delegates_to_repo(self) -> None:
        formulas = [_fake_formula(), _fake_formula(key="test.other")]
        svc, repo, _db = _make_service()
        repo.list_all.return_value = (formulas, 2)
        result, total = await svc.list_formulas(
            module="test", category="testing", offset=0, limit=50
        )
        assert len(result) == 2
        assert total == 2
        repo.list_all.assert_awaited_once_with(
            module="test", category="testing", offset=0, limit=50
        )


# ---------------------------------------------------------------------------
# TestGetFormula
# ---------------------------------------------------------------------------


class TestGetFormula:
    """FormulaService.get_formula : retourne la formule ou raise NotFoundError."""

    async def test_returns_formula(self) -> None:
        formula = _fake_formula()
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula
        result = await svc.get_formula("test.formula")
        assert result is formula

    async def test_raises_not_found(self) -> None:
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = None
        with pytest.raises(NotFoundError):
            await svc.get_formula("nonexistent")


# ---------------------------------------------------------------------------
# TestListVersions
# ---------------------------------------------------------------------------


class TestListVersions:
    """FormulaService.list_versions : retourne la formule et ses versions."""

    async def test_returns_formula_and_versions(self) -> None:
        formula = _fake_formula()
        versions = [MagicMock(version=1), MagicMock(version=2)]
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula
        repo.get_versions.return_value = versions
        f, v = await svc.list_versions("test.formula")
        assert f is formula
        assert len(v) == 2

    async def test_raises_not_found_for_missing_key(self) -> None:
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = None
        with pytest.raises(NotFoundError):
            await svc.list_versions("nonexistent")


# ---------------------------------------------------------------------------
# TestPreviewFormula
# ---------------------------------------------------------------------------


class TestPreviewFormula:
    """FormulaService.preview_formula : évaluation et contrôle d'accès."""

    async def test_preview_with_defaults(self) -> None:
        """Évaluation réussie avec paramètres par défaut + variables fournies."""
        formula = _fake_formula(expression="x + y", parameters={"x": {"default": 1}, "y": {"default": 2}})
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula

        result, expr, _variables = await svc.preview_formula(
            "test.formula", {"x": 3, "y": 4}, None, UserRole.USER
        )
        assert result == 7
        assert expr == "x + y"

    async def test_expression_override_admin_only(self) -> None:
        """expression_override nécessite le rôle admin."""
        formula = _fake_formula()
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula

        with pytest.raises(ForbiddenError, match="admin role"):
            await svc.preview_formula(
                "test.formula", {"x": 1}, "x * 2", UserRole.USER
            )

    async def test_expression_override_allowed_for_admin(self) -> None:
        """Admin peut utiliser expression_override."""
        formula = _fake_formula(expression="x + y", parameters={})
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula

        result, expr, _variables = await svc.preview_formula(
            "test.formula", {"x": 5}, "x * 2", UserRole.ADMIN
        )
        assert result == 10
        assert expr == "x * 2"

    async def test_invalid_expression_raises_domain_error(self) -> None:
        """Expression invalide -> DomainValidationError."""
        formula = _fake_formula(expression="for i in range(10): pass", parameters={})
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula

        with pytest.raises(DomainValidationError, match="Formula evaluation failed"):
            await svc.preview_formula(
                "test.formula", {}, None, UserRole.ADMIN
            )

    async def test_defaults_merged_with_variables(self) -> None:
        """Les valeurs par défaut des paramètres sont fusionnées avec les variables fournies."""
        formula = _fake_formula(
            expression="x + y",
            parameters={"x": {"default": 10}, "y": {"default": 20}},
        )
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula

        result, _expr, resolved = await svc.preview_formula(
            "test.formula", {"x": 5}, None, UserRole.USER
        )
        # x=5 (fourni), y=20 (défaut) -> 25
        assert result == 25
        assert resolved["x"] == 5
        assert resolved["y"] == 20


# ---------------------------------------------------------------------------
# TestUpdateFormula
# ---------------------------------------------------------------------------


class TestUpdateFormula:
    """FormulaService.update_formula : validation expression + délégation repo."""

    async def test_validates_expression_before_update(self) -> None:
        """Expression invalide -> DomainValidationError avant la mise à jour."""
        formula = _fake_formula()
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula

        body = MagicMock()
        body.expression = "import os"
        body.parameters = None
        body.latex = None
        body.name = None
        body.description = None
        body.category = None
        body.validity_range_min = None
        body.validity_range_max = None
        body.source = None
        body.change_summary = "test"

        with pytest.raises(DomainValidationError, match="Invalid expression"):
            await svc.update_formula("test.formula", body, uuid.uuid4())

    async def test_successful_update_commits(self) -> None:
        """Mise à jour réussie : commit + refresh."""
        formula = _fake_formula()
        svc, repo, db = _make_service()
        repo.get_by_key.return_value = formula
        repo.update_formula.return_value = formula

        body = MagicMock()
        body.expression = None
        body.parameters = None
        body.latex = None
        body.name = "New Name"
        body.description = None
        body.category = None
        body.validity_range_min = None
        body.validity_range_max = None
        body.source = None
        body.change_summary = "renamed"

        await svc.update_formula("test.formula", body, uuid.uuid4())
        db.commit.assert_awaited_once()
        db.refresh.assert_awaited_once_with(formula)


# ---------------------------------------------------------------------------
# TestRevertFormula
# ---------------------------------------------------------------------------


class TestRevertFormula:
    """FormulaService.revert_formula : revert + gestion d'erreur."""

    async def test_revert_success(self) -> None:
        """Revert réussi : commit + refresh."""
        formula = _fake_formula()
        svc, repo, db = _make_service()
        repo.get_by_key.return_value = formula
        repo.revert_to_version.return_value = formula

        await svc.revert_formula("test.formula", 1, uuid.uuid4())
        db.commit.assert_awaited_once()
        db.refresh.assert_awaited_once_with(formula)

    async def test_revert_invalid_version_raises_not_found(self) -> None:
        """Version cible inexistante -> NotFoundError."""
        formula = _fake_formula()
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula
        repo.revert_to_version.side_effect = ValueError("Version 999 not found")

        with pytest.raises(NotFoundError, match="Target version not found"):
            await svc.revert_formula("test.formula", 999, uuid.uuid4())

    async def test_revert_missing_formula_raises_not_found(self) -> None:
        """Formule inexistante -> NotFoundError."""
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = None

        with pytest.raises(NotFoundError):
            await svc.revert_formula("nonexistent", 1, uuid.uuid4())


# ---------------------------------------------------------------------------
# TestUserOverrides
# ---------------------------------------------------------------------------


class TestUserOverrides:
    """FormulaService : opérations sur les overrides utilisateur."""

    async def test_list_user_overrides(self) -> None:
        overrides = [MagicMock(), MagicMock()]
        svc, repo, _db = _make_service()
        repo.get_user_overrides.return_value = overrides
        result = await svc.list_user_overrides(uuid.uuid4())
        assert len(result) == 2

    async def test_get_user_override_found(self) -> None:
        override = MagicMock()
        formula = _fake_formula()
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula
        repo.get_user_override.return_value = override
        result = await svc.get_user_override(uuid.uuid4(), "test.formula")
        assert result is override

    async def test_get_user_override_not_found(self) -> None:
        formula = _fake_formula()
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = formula
        repo.get_user_override.return_value = None
        with pytest.raises(NotFoundError, match="No override found"):
            await svc.get_user_override(uuid.uuid4(), "test.formula")

    async def test_get_user_override_formula_not_found(self) -> None:
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = None
        with pytest.raises(NotFoundError, match="Formula not found"):
            await svc.get_user_override(uuid.uuid4(), "nonexistent")

    async def test_upsert_user_override(self) -> None:
        formula = _fake_formula()
        override = MagicMock()
        svc, repo, db = _make_service()
        repo.get_by_key.return_value = formula
        repo.upsert_user_override.return_value = override
        await svc.upsert_user_override(uuid.uuid4(), "test.formula", {"x": 99})
        db.commit.assert_awaited_once()
        db.refresh.assert_awaited_once_with(override)

    async def test_upsert_override_formula_not_found(self) -> None:
        svc, repo, _db = _make_service()
        repo.get_by_key.return_value = None
        with pytest.raises(NotFoundError):
            await svc.upsert_user_override(uuid.uuid4(), "nonexistent", {"x": 1})

    async def test_delete_user_override_success(self) -> None:
        formula = _fake_formula()
        svc, repo, db = _make_service()
        repo.get_by_key.return_value = formula
        repo.delete_user_override.return_value = True
        await svc.delete_user_override(uuid.uuid4(), "test.formula")
        db.commit.assert_awaited_once()

    async def test_delete_user_override_not_deleted(self) -> None:
        """Si delete_user_override retourne False, pas de commit."""
        formula = _fake_formula()
        svc, repo, db = _make_service()
        repo.get_by_key.return_value = formula
        repo.delete_user_override.return_value = False
        await svc.delete_user_override(uuid.uuid4(), "test.formula")
        db.commit.assert_not_awaited()
