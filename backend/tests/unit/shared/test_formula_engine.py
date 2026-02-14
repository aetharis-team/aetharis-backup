"""Tests for FormulaEngine and associated dataclasses (backend.shared.formula_engine)."""

from __future__ import annotations

import math

import pytest

from backend.shared.formula_engine import (
    EnrichedFormulaDefinition,
    FormulaDefinition,
    FormulaEngine,
    FormulaEvaluationError,
    MAX_EXPRESSION_LENGTH,
    ParameterSpec,
)


# ---------------------------------------------------------------------------
# FormulaDefinition (deplace depuis cosmic_queries/formulas.py)
# ---------------------------------------------------------------------------


class TestFormulaDefinition:
    """FormulaDefinition dataclass basique."""

    def test_creation_all_fields(self) -> None:
        fd = FormulaDefinition(
            key="orbit.period",
            name="Orbital Period",
            description="Kepler third law",
            expression="2 * pi * sqrt(a**3 / mu)",
            coefficients={"mu": 398600.4418},
            validity_range=(200.0, 36000.0),
            source="Kepler",
        )
        assert fd.key == "orbit.period"
        assert fd.name == "Orbital Period"
        assert fd.description == "Kepler third law"
        assert fd.expression == "2 * pi * sqrt(a**3 / mu)"
        assert fd.coefficients == {"mu": 398600.4418}
        assert fd.validity_range == (200.0, 36000.0)
        assert fd.source == "Kepler"

    def test_frozen(self) -> None:
        fd = FormulaDefinition(
            key="k", name="n", description="d", expression="1"
        )
        with pytest.raises(AttributeError):
            fd.key = "other"  # type: ignore[misc]

    def test_defaults(self) -> None:
        fd = FormulaDefinition(
            key="k", name="n", description="d", expression="1"
        )
        assert fd.coefficients == {}
        assert fd.validity_range is None
        assert fd.source == ""


# ---------------------------------------------------------------------------
# ParameterSpec
# ---------------------------------------------------------------------------


class TestParameterSpec:
    """ParameterSpec metadata."""

    def test_creation_all_fields(self) -> None:
        ps = ParameterSpec(
            default=1.0, min=0.0, max=10.0, step=0.1, unit="km", color="#ff0000"
        )
        assert ps.default == 1.0
        assert ps.min == 0.0
        assert ps.max == 10.0
        assert ps.step == 0.1
        assert ps.unit == "km"
        assert ps.color == "#ff0000"

    def test_defaults(self) -> None:
        ps = ParameterSpec(default=5)
        assert ps.min is None
        assert ps.max is None
        assert ps.step is None
        assert ps.unit == ""
        assert ps.color == ""

    def test_frozen(self) -> None:
        ps = ParameterSpec(default=1.0)
        with pytest.raises(AttributeError):
            ps.default = 2.0  # type: ignore[misc]


# ---------------------------------------------------------------------------
# EnrichedFormulaDefinition
# ---------------------------------------------------------------------------


class TestEnrichedFormulaDefinition:
    """EnrichedFormulaDefinition with parameters, latex, category."""

    @pytest.fixture
    def enriched(self) -> EnrichedFormulaDefinition:
        return EnrichedFormulaDefinition(
            key="orbit.velocity",
            name="Orbital Velocity",
            description="Vis-viva equation",
            expression="sqrt(mu * (2/r - 1/a))",
            parameters={
                "mu": ParameterSpec(default=398600.4418, unit="km3/s2"),
                "r": ParameterSpec(default=6778.0, min=6378.0, unit="km"),
                "a": ParameterSpec(default=6778.0, min=6378.0, unit="km"),
            },
            latex=r"v = \sqrt{\mu \left(\frac{2}{r} - \frac{1}{a}\right)}",
            category="orbital_mechanics",
        )

    def test_creation(self, enriched: EnrichedFormulaDefinition) -> None:
        assert enriched.key == "orbit.velocity"
        assert len(enriched.parameters) == 3
        assert enriched.latex != ""
        assert enriched.category == "orbital_mechanics"

    def test_module_property_with_dot(self, enriched: EnrichedFormulaDefinition) -> None:
        assert enriched.module == "orbit"

    def test_module_property_without_dot(self) -> None:
        efd = EnrichedFormulaDefinition(
            key="simple",
            name="n",
            description="d",
            expression="1",
            parameters={},
        )
        assert efd.module == ""

    def test_defaults_dict(self, enriched: EnrichedFormulaDefinition) -> None:
        d = enriched.defaults_dict()
        assert d == {
            "mu": 398600.4418,
            "r": 6778.0,
            "a": 6778.0,
        }


# ---------------------------------------------------------------------------
# FormulaEngine.evaluate -- arithmetique et fonctions
# ---------------------------------------------------------------------------


class TestFormulaEngineEvaluate:
    """FormulaEngine.evaluate : calculs et fonctions math."""

    @pytest.fixture
    def engine(self) -> FormulaEngine:
        return FormulaEngine()

    def test_simple_arithmetic(self, engine: FormulaEngine) -> None:
        assert engine.evaluate("2 + 3", {}) == 5

    def test_variables(self, engine: FormulaEngine) -> None:
        assert engine.evaluate("x * 2", {"x": 5}) == 10

    def test_sin_zero(self, engine: FormulaEngine) -> None:
        result = engine.evaluate("sin(0)", {})
        assert result == pytest.approx(0.0)

    def test_sqrt(self, engine: FormulaEngine) -> None:
        result = engine.evaluate("sqrt(4)", {})
        assert result == pytest.approx(2.0)

    def test_log(self, engine: FormulaEngine) -> None:
        result = engine.evaluate("log(1)", {})
        assert result == pytest.approx(0.0)

    def test_min_max(self, engine: FormulaEngine) -> None:
        assert engine.evaluate("min(a, b)", {"a": 3, "b": 7}) == 3
        assert engine.evaluate("max(a, b)", {"a": 3, "b": 7}) == 7

    def test_abs(self, engine: FormulaEngine) -> None:
        assert engine.evaluate("abs(-5)", {}) == 5

    def test_pi_available(self, engine: FormulaEngine) -> None:
        result = engine.evaluate("pi", {})
        assert result == pytest.approx(math.pi)


# ---------------------------------------------------------------------------
# FormulaEngine.evaluate -- securite (sandbox)
# ---------------------------------------------------------------------------


class TestFormulaEngineSecurity:
    """FormulaEngine.evaluate : sandbox restrictions."""

    @pytest.fixture
    def engine(self) -> FormulaEngine:
        return FormulaEngine()

    def test_import_blocked(self, engine: FormulaEngine) -> None:
        with pytest.raises(FormulaEvaluationError):
            engine.evaluate("import os", {})

    def test_loop_blocked(self, engine: FormulaEngine) -> None:
        with pytest.raises(FormulaEvaluationError):
            engine.evaluate("for i in range(10): pass", {})

    def test_def_blocked(self, engine: FormulaEngine) -> None:
        with pytest.raises(FormulaEvaluationError):
            engine.evaluate("def f(): pass", {})

    def test_expression_too_long(self, engine: FormulaEngine) -> None:
        long_expr = "x + " * 200  # well over 500 chars
        with pytest.raises(FormulaEvaluationError):
            engine.evaluate(long_expr, {"x": 1})

    def test_readonly_variables(self, engine: FormulaEngine) -> None:
        with pytest.raises(FormulaEvaluationError):
            engine.evaluate("x = 99", {"x": 1})


# ---------------------------------------------------------------------------
# FormulaEngine.evaluate -- erreurs
# ---------------------------------------------------------------------------


class TestFormulaEngineErrors:
    """FormulaEngine.evaluate : error handling."""

    @pytest.fixture
    def engine(self) -> FormulaEngine:
        return FormulaEngine()

    def test_division_by_zero(self, engine: FormulaEngine) -> None:
        with pytest.raises(FormulaEvaluationError):
            engine.evaluate("1 / 0", {})

    def test_undefined_variable(self, engine: FormulaEngine) -> None:
        with pytest.raises(FormulaEvaluationError):
            engine.evaluate("x + 1", {})

    def test_invalid_syntax(self, engine: FormulaEngine) -> None:
        with pytest.raises(FormulaEvaluationError):
            engine.evaluate("2 +* 3", {})


# ---------------------------------------------------------------------------
# FormulaEngine.validate_expression
# ---------------------------------------------------------------------------


class TestFormulaEngineValidate:
    """FormulaEngine.validate_expression : dry-run syntax check."""

    @pytest.fixture
    def engine(self) -> FormulaEngine:
        return FormulaEngine()

    def test_valid_expression(self, engine: FormulaEngine) -> None:
        errors = engine.validate_expression("2 + 3")
        assert errors == []

    def test_invalid_expression(self, engine: FormulaEngine) -> None:
        errors = engine.validate_expression("2 +* 3")
        assert len(errors) > 0

    def test_too_long_expression(self, engine: FormulaEngine) -> None:
        errors = engine.validate_expression("x" * (MAX_EXPRESSION_LENGTH + 1))
        assert len(errors) == 1
        assert "too long" in errors[0].lower()


# ---------------------------------------------------------------------------
# FormulaEngine.evaluate_formula
# ---------------------------------------------------------------------------


class TestFormulaEngineEvaluateFormula:
    """FormulaEngine.evaluate_formula : enriched formula evaluation."""

    @pytest.fixture
    def engine(self) -> FormulaEngine:
        return FormulaEngine()

    @pytest.fixture
    def formula(self) -> EnrichedFormulaDefinition:
        return EnrichedFormulaDefinition(
            key="test.linear",
            name="Linear",
            description="Simple linear formula",
            expression="a * x + b",
            parameters={
                "a": ParameterSpec(default=2),
                "b": ParameterSpec(default=3),
            },
        )

    def test_defaults_only(
        self, engine: FormulaEngine, formula: EnrichedFormulaDefinition
    ) -> None:
        # a=2, b=3, need x as extra_var
        result = engine.evaluate_formula(formula, extra_vars={"x": 5})
        assert result == 13  # 2*5 + 3

    def test_with_overrides(
        self, engine: FormulaEngine, formula: EnrichedFormulaDefinition
    ) -> None:
        result = engine.evaluate_formula(
            formula, overrides={"a": 10}, extra_vars={"x": 1}
        )
        assert result == 13  # 10*1 + 3

    def test_with_extra_vars(
        self, engine: FormulaEngine, formula: EnrichedFormulaDefinition
    ) -> None:
        result = engine.evaluate_formula(formula, extra_vars={"x": 0})
        assert result == 3  # 2*0 + 3

    def test_overrides_and_extra_vars_combined(
        self, engine: FormulaEngine, formula: EnrichedFormulaDefinition
    ) -> None:
        result = engine.evaluate_formula(
            formula, overrides={"a": 4, "b": 1}, extra_vars={"x": 2}
        )
        assert result == 9  # 4*2 + 1

    def test_extra_vars_override_if_conflict(
        self, engine: FormulaEngine, formula: EnrichedFormulaDefinition
    ) -> None:
        # extra_vars ecrase overrides si meme cle
        result = engine.evaluate_formula(
            formula, overrides={"a": 10, "x": 100}, extra_vars={"x": 1}
        )
        # merged: a=10, b=3, x=1 (extra_vars wins over overrides for x)
        assert result == 13  # 10*1 + 3
