"""Abstract base class for Aetharis modules."""

import re
from abc import ABC, abstractmethod
from enum import StrEnum

from fastapi import APIRouter
from pydantic import BaseModel, field_validator


class ModuleTier(StrEnum):
    """Module access tier."""

    FREE = "free"
    PREMIUM = "premium"


class ModuleManifest(BaseModel):
    """Module metadata and configuration."""

    name: str
    display_name: str
    description: str
    version: str
    tier: ModuleTier
    public_endpoints: frozenset[str] = frozenset()

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v or not re.match(r"^[a-z][a-z0-9_]*$", v):
            msg = "name must be non-empty lowercase snake_case (letters, digits, underscores)"
            raise ValueError(msg)
        return v


class BaseModule(ABC):
    """Abstract base for all Aetharis modules."""

    manifest: ModuleManifest

    @abstractmethod
    def get_router(self) -> APIRouter:
        """Return the module's FastAPI router."""

    @property
    def prefix(self) -> str:
        """URL prefix derived from module name (snake_case -> kebab-case)."""
        return "/" + self.manifest.name.replace("_", "-")
