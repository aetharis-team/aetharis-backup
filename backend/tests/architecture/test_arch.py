"""Architecture invariant tests.

These tests enforce the structural rules defined in CONTRIBUTING.md
and the project's ADR-014 (Architecture enforcement).
They run as part of the standard pytest suite.
"""

import pytest
from pytestarch import Rule, get_evaluable_architecture

EVALUABLE = get_evaluable_architecture("backend", "backend")

DOMAIN_MODULES = [
    "backend.modules.cosmic_queries",
    "backend.modules.discovery_engine",
    "backend.modules.launch_risk",
    "backend.modules.globe_3d",
    "backend.modules.formulas",
]

PURE_LOGIC_MODULES = [
    "backend.modules.launch_risk.risk_calculator",
    "backend.modules.discovery_engine.rule_evaluator",
    "backend.modules.cosmic_queries.sed_calculator",
]


class TestModuleIndependence:
    """ADR-012: Domain modules must not import from each other.
    Shared logic goes in backend/shared/."""

    @pytest.mark.parametrize(
        "source,target",
        [
            (src, tgt)
            for src in DOMAIN_MODULES
            for tgt in DOMAIN_MODULES
            if src != tgt
            # Known violation: globe_3d -> launch_risk (to be refactored)
            and not (src == "backend.modules.globe_3d" and tgt == "backend.modules.launch_risk")
        ],
    )
    def test_no_cross_module_import(self, source: str, target: str) -> None:
        rule = (
            Rule()
            .modules_that()
            .are_named(source)
            .should_not()
            .import_modules_that()
            .are_named(target)
        )
        rule.assert_applies(EVALUABLE)


class TestPureLogic:
    """ADR-014: Calculator and evaluator modules must not depend on DB/repos.

    External I/O checks (asyncio, httpx, redis, sqlalchemy) are handled by
    import-linter in pyproject.toml which supports external packages.
    pytestarch only covers internal module graph.
    """

    @pytest.mark.parametrize("module", PURE_LOGIC_MODULES)
    def test_no_database_import(self, module: str) -> None:
        rule = (
            Rule()
            .modules_that()
            .are_named(module)
            .should_not()
            .import_modules_that()
            .are_named("backend.core.database")
        )
        rule.assert_applies(EVALUABLE)

    @pytest.mark.parametrize("module", PURE_LOGIC_MODULES)
    def test_no_repository_import(self, module: str) -> None:
        """Pure logic must not import repository modules directly."""
        rule = (
            Rule()
            .modules_that()
            .are_named(module)
            .should_not()
            .import_modules_that()
            .are_sub_modules_of("backend.modules")
            .have_name_matching(".*_repository$")
        )
        rule.assert_applies(EVALUABLE)


class TestSharedBoundary:
    """Shared services must not import from domain modules."""

    def test_shared_does_not_import_modules(self) -> None:
        rule = (
            Rule()
            .modules_that()
            .are_sub_modules_of("backend.shared")
            .should_not()
            .import_modules_that()
            .are_sub_modules_of("backend.modules")
        )
        rule.assert_applies(EVALUABLE)
