"""Tests for backend.core.module_registry -- TDD: written before implementation."""

import pytest
from fastapi import APIRouter, FastAPI

from backend.core.base_module import BaseModule, ModuleManifest, ModuleTier
from backend.core.module_registry import ModuleRegistry


def _make_module(name: str, tier: ModuleTier = ModuleTier.FREE) -> BaseModule:
    """Helper to create a concrete test module."""

    class TestModule(BaseModule):
        manifest = ModuleManifest(
            name=name,
            display_name=name.replace("_", " ").title(),
            description=f"Test module {name}",
            version="0.1.0",
            tier=tier,
        )

        def get_router(self) -> APIRouter:
            router = APIRouter()

            @router.get("/status")
            async def status() -> dict:
                return {"module": name}

            return router

    return TestModule()


class TestRegistration:
    """Module registration."""

    def test_register_module(self) -> None:
        registry = ModuleRegistry()
        mod = _make_module("test_mod")
        registry.register(mod)
        assert registry.get("test_mod") is mod

    def test_register_duplicate_raises(self) -> None:
        registry = ModuleRegistry()
        registry.register(_make_module("dup_mod"))
        with pytest.raises(ValueError, match="already registered"):
            registry.register(_make_module("dup_mod"))

    def test_get_unregistered_returns_none(self) -> None:
        registry = ModuleRegistry()
        assert registry.get("nonexistent") is None


class TestListing:
    """Module listing and filtering."""

    def test_list_all_modules(self) -> None:
        registry = ModuleRegistry()
        registry.register(_make_module("mod_a"))
        registry.register(_make_module("mod_b"))
        manifests = registry.list_modules()
        assert len(manifests) == 2
        names = {m.name for m in manifests}
        assert names == {"mod_a", "mod_b"}

    def test_list_by_tier(self) -> None:
        registry = ModuleRegistry()
        registry.register(_make_module("free_mod", ModuleTier.FREE))
        registry.register(_make_module("premium_mod", ModuleTier.PREMIUM))
        free = registry.list_modules(tier=ModuleTier.FREE)
        assert len(free) == 1
        assert free[0].name == "free_mod"

    def test_list_empty_registry(self) -> None:
        registry = ModuleRegistry()
        assert registry.list_modules() == []


class TestMountRoutes:
    """Route mounting on FastAPI app."""

    def test_mount_routes_adds_prefixed_routes(self) -> None:
        registry = ModuleRegistry()
        registry.register(_make_module("my_mod"))
        app = FastAPI()
        registry.mount_routes(app, prefix="/api/v1/modules")
        paths = [r.path for r in app.routes if hasattr(r, "path")]
        assert any("/api/v1/modules/my-mod/status" in p for p in paths)

    def test_mount_multiple_modules(self) -> None:
        registry = ModuleRegistry()
        registry.register(_make_module("mod_a"))
        registry.register(_make_module("mod_b"))
        app = FastAPI()
        registry.mount_routes(app, prefix="/api/v1/modules")
        paths = [r.path for r in app.routes if hasattr(r, "path")]
        assert any("/api/v1/modules/mod-a/status" in p for p in paths)
        assert any("/api/v1/modules/mod-b/status" in p for p in paths)
