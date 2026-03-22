"""Domain dataclasses for the Discovery Engine rule system.

Shared by rule_evaluator and rules_service -- extracted to break the
import cycle between the two modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from backend.modules.discovery_engine.schemas import RulePriority


@dataclass
class RuleCondition:
    """A single condition for rule evaluation."""

    field: str
    operator: str
    value: float | str | list[float] | bool | None = None
    catalog: str | None = None


@dataclass
class DiscoveryRule:
    """A discovery rule with conditions and metadata."""

    id: str
    name: str
    description: str
    conditions: list[RuleCondition]
    priority: RulePriority = RulePriority.MEDIUM
    enabled: bool = True
    is_preset: bool = False
    tags: list[str] = field(default_factory=list)


@dataclass
class POIResult:
    """Result of rule evaluation for a single source."""

    source_id: str
    rule_id: str
    rule_name: str
    score: float
    ra: float
    dec: float
    source_data: dict[str, Any]
    anomalies: list[dict[str, Any]]
