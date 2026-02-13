"""Tests for backend.core.base_module -- TDD: written before implementation."""

import pytest
from fastapi import APIRouter
from pydantic import ValidationError

from backend.core.base_module import BaseModule, ModuleManifest, ModuleTier


class TestModuleTier:
    """ModuleTier enum values."""

    def test_tier_values(self) -> None:
        assert ModuleTier.FREE == "free"
        assert ModuleTier.PREMIUM == "premium"


class TestModuleManifest:
    """ModuleManifest validation."""

    def test_valid_manifest(self) -> None:
        m = ModuleManifest(
            name="cosmic_queries",
            display_name="Cosmic Queries",
            description="Astronomical catalog search and anomaly detection",
            version="0.1.0",
            tier=ModuleTier.FREE,
        )
        assert m.name == "cosmic_queries"
        assert m.tier == ModuleTier.FREE

    def test_manifest_missing_name_raises(self) -> None:
        with pytest.raises(ValidationError):
            ModuleManifest(
                name="",
                display_name="Test",
                description="desc",
                version="0.1.0",
                tier=ModuleTier.FREE,
            )

    def test_manifest_invalid_name_raises(self) -> None:
        with pytest.raises(ValidationError):
            ModuleManifest(
                name="Invalid Name!",
                display_name="Test",
                description="desc",
                version="0.1.0",
                tier=ModuleTier.FREE,
            )

    def test_manifest_valid_snake_case_name(self) -> None:
        m = ModuleManifest(
            name="my_module_v2",
            display_name="My Module",
            description="desc",
            version="1.0.0",
            tier=ModuleTier.PREMIUM,
        )
        assert m.name == "my_module_v2"


class TestBaseModule:
    """BaseModule abstract interface."""

    def test_cannot_instantiate_base_module(self) -> None:
        with pytest.raises(TypeError):
            BaseModule()  # type: ignore[abstract]

    def test_concrete_module_has_manifest(self) -> None:
        class TestMod(BaseModule):
            manifest = ModuleManifest(
                name="test_mod",
                display_name="Test Module",
                description="A test module",
                version="0.1.0",
                tier=ModuleTier.FREE,
            )

            def get_router(self) -> APIRouter:
                return APIRouter()

        mod = TestMod()
        assert mod.manifest.name == "test_mod"

    def test_concrete_module_returns_router(self) -> None:
        class TestMod(BaseModule):
            manifest = ModuleManifest(
                name="test_mod",
                display_name="Test",
                description="desc",
                version="0.1.0",
                tier=ModuleTier.FREE,
            )

            def get_router(self) -> APIRouter:
                router = APIRouter()

                @router.get("/hello")
                async def hello() -> dict:
                    return {"msg": "hello"}

                return router

        mod = TestMod()
        router = mod.get_router()
        assert isinstance(router, APIRouter)
        assert len(router.routes) > 0

    def test_module_prefix_from_name(self) -> None:
        class TestMod(BaseModule):
            manifest = ModuleManifest(
                name="cosmic_queries",
                display_name="Cosmic Queries",
                description="desc",
                version="0.1.0",
                tier=ModuleTier.FREE,
            )

            def get_router(self) -> APIRouter:
                return APIRouter()

        mod = TestMod()
        assert mod.prefix == "/cosmic-queries"
