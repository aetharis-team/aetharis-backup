"""Module registry for dynamic module management."""

from fastapi import FastAPI

from backend.core.base_module import BaseModule


class ModuleRegistry:
    """Registers, lists, and mounts Aetharis modules."""

    def __init__(self) -> None:
        self._modules: dict[str, BaseModule] = {}

    def register(self, module: BaseModule) -> None:
        """Register a module. Raises ValueError on duplicate name."""
        name = module.manifest.name
        if name in self._modules:
            msg = f"Module '{name}' already registered"
            raise ValueError(msg)
        self._modules[name] = module

    def get(self, name: str) -> BaseModule | None:
        """Get a module by name, or None if not found."""
        return self._modules.get(name)

    def mount_routes(self, app: FastAPI, *, prefix: str = "/api/v1/modules") -> None:
        """Mount all registered module routers on the app."""
        for module in self._modules.values():
            app.include_router(
                module.get_router(),
                prefix=f"{prefix}{module.prefix}",
                tags=[module.manifest.display_name],
            )
