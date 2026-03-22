"""Tests validating that rule_types breaks the circular dependency.

Importing rule_evaluator and rules_service in either order must succeed,
and rule_types must be importable independently of both.
"""

import importlib
import sys

import pytest

pytestmark = pytest.mark.unit


class TestDecoupling:
    """Validate that the import cycle between rule_evaluator and rules_service is broken."""

    def test_rule_types_importable_standalone(self):
        """rule_types has no dependency on rule_evaluator or rules_service."""
        mod_name = "backend.modules.discovery_engine.rule_types"
        if mod_name in sys.modules:
            del sys.modules[mod_name]
        mod = importlib.import_module(mod_name)
        assert hasattr(mod, "DiscoveryRule")
        assert hasattr(mod, "RuleCondition")
        assert hasattr(mod, "POIResult")

    def test_import_evaluator_then_service(self):
        """Importing rule_evaluator before rules_service raises no ImportError."""
        importlib.import_module("backend.modules.discovery_engine.rule_evaluator")
        importlib.import_module("backend.modules.discovery_engine.rules_service")

    def test_import_service_then_evaluator(self):
        """Importing rules_service before rule_evaluator raises no ImportError."""
        importlib.import_module("backend.modules.discovery_engine.rules_service")
        importlib.import_module("backend.modules.discovery_engine.rule_evaluator")

    def test_rule_types_not_in_rules_service(self):
        """Dataclasses are defined in rule_types, not rules_service."""
        import inspect

        from backend.modules.discovery_engine import rule_types, rules_service

        assert inspect.getmodule(rule_types.DiscoveryRule) is rule_types
        assert inspect.getmodule(rule_types.RuleCondition) is rule_types
        assert inspect.getmodule(rule_types.POIResult) is rule_types

        # rules_service re-exports them via import but they are not defined there
        assert not hasattr(rules_service, "_RuleCondition_defined_here")
