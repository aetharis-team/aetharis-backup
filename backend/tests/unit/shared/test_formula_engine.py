"""Tests for FormulaEngine and associated dataclasses (backend.shared.formula_engine)."""

from __future__ import annotations

import math

import pytest

from backend.shared.formula_engine import (
    MAX_EXPONENT_VALUE,
    MAX_EXPRESSION_LENGTH,
    FormulaDefinition,
    FormulaEngine,
    FormulaEvaluationError,
)

pytestmark = pytest.mark.unit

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
        fd = FormulaDefinition(key="k", name="n", description="d", expression="1")
        with pytest.raises(AttributeError):
            fd.key = "other"  # type: ignore[misc]

    def test_defaults(self) -> None:
        fd = FormulaDefinition(key="k", name="n", description="d", expression="1")
        assert fd.coefficients == {}
        assert fd.validity_range is None
        assert fd.source == ""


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

    def test_regression_F173_large_exponent_rejected(self, engine: FormulaEngine) -> None:
        """F-173: expressions with exponent literals > MAX_EXPONENT_VALUE are rejected."""
        with pytest.raises(FormulaEvaluationError, match="Exponent too large"):
            engine.evaluate("2**9999999", {})

    def test_regression_F173_small_exponent_allowed(self, engine: FormulaEngine) -> None:
        """F-173: exponents within bounds still work."""
        result = engine.evaluate("2**10", {})
        assert result == 1024

    def test_regression_F173_exponent_at_limit(self, engine: FormulaEngine) -> None:
        """F-173: exponent exactly at MAX_EXPONENT_VALUE is allowed."""
        result = engine.evaluate(f"2**{MAX_EXPONENT_VALUE}", {})
        assert result == 2**MAX_EXPONENT_VALUE

    def test_regression_F173_exponent_above_limit(self, engine: FormulaEngine) -> None:
        """F-173: exponent just above MAX_EXPONENT_VALUE is rejected."""
        with pytest.raises(FormulaEvaluationError, match="Exponent too large"):
            engine.evaluate(f"2**{MAX_EXPONENT_VALUE + 1}", {})

    def test_regression_F264_pow_large_exponent_bounded(self, engine: FormulaEngine) -> None:
        """F-264: pow(base, huge_exp) must be rejected before computation starts."""
        with pytest.raises(FormulaEvaluationError, match="Exponent too large"):
            engine.evaluate(f"pow(2, {MAX_EXPONENT_VALUE + 1})", {})

    def test_regression_F264_pow_normal_use_allowed(self, engine: FormulaEngine) -> None:
        """F-264: pow() with reasonable exponents still works."""
        result = engine.evaluate("pow(2, 10)", {})
        assert result == 1024

    def test_regression_F264_pow_at_limit(self, engine: FormulaEngine) -> None:
        """F-264: pow() at exactly MAX_EXPONENT_VALUE is allowed."""
        result = engine.evaluate(f"pow(2, {MAX_EXPONENT_VALUE})", {})
        assert result == 2**MAX_EXPONENT_VALUE

    def test_regression_F312_variable_exponent_bounded(self, engine: FormulaEngine) -> None:
        """F-312: ** operator with variable exponent > MAX_EXPONENT_VALUE must be rejected."""
        with pytest.raises(FormulaEvaluationError, match="Exponent too large"):
            engine.evaluate("x**y", {"x": 2, "y": MAX_EXPONENT_VALUE + 1})

    def test_regression_F312_variable_exponent_at_limit_allowed(
        self, engine: FormulaEngine
    ) -> None:
        """F-312: ** operator with variable exponent at limit must be allowed."""
        result = engine.evaluate("x**y", {"x": 2, "y": 10})
        assert result == 1024

    def test_regression_F312_threadpool_no_block_on_timeout(self, engine: FormulaEngine) -> None:
        """F-312: evaluate must return promptly on timeout, not block on pool shutdown."""
        import time
        from unittest.mock import patch

        with patch("backend.shared.formula_engine.EVAL_TIMEOUT_SECONDS", 0.1):
            start = time.monotonic()
            with pytest.raises(FormulaEvaluationError, match="timed out"):
                engine.evaluate("sum(range(10**9))", {})
            elapsed = time.monotonic() - start
        assert elapsed < 5.0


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

    def test_regression_F173_validate_large_exponent(self, engine: FormulaEngine) -> None:
        """F-173: validate_expression also catches large exponents."""
        errors = engine.validate_expression("2**9999999")
        assert len(errors) == 1
        assert "exponent too large" in errors[0].lower()

    def test_regression_F184_validate_timeout(self, engine: FormulaEngine) -> None:
        """F-184: validate_expression must timeout on slow expressions."""
        from unittest.mock import patch

        with patch("backend.shared.formula_engine.EVAL_TIMEOUT_SECONDS", 0.5):
            errors = engine.validate_expression("sum(range(10**9))")
        assert len(errors) == 1
        assert "timed out" in errors[0].lower()


# ---------------------------------------------------------------------------
# FormulaEngine.evaluate -- expressions ternaires (with_ifexp)
# ---------------------------------------------------------------------------


class TestFormulaEngineIfExp:
    """Regression: les expressions ternaires (IfExp) doivent fonctionner.

    Le formula engine utilise asteval en mode minimal. Le flag with_ifexp=True
    active le support des ternaires Python (a if cond else b), necessaire pour
    les formules launch_risk. Retirer ce flag casserait ces tests.
    """

    @pytest.fixture
    def engine(self) -> FormulaEngine:
        return FormulaEngine()

    def test_regression_F285_simple_ternary(self, engine: FormulaEngine) -> None:
        """F-285: simple ternary expression (true and false branches)."""
        assert engine.evaluate("x * 1.5 if x > 10 else x", {"x": 20}) == pytest.approx(30.0)
        assert engine.evaluate("x * 1.5 if x > 10 else x", {"x": 5}) == 5

    def test_regression_F285_chained_ternary_launch_risk(self, engine: FormulaEngine) -> None:
        """F-285: chained ternaries matching launch_risk.risk_level_thresholds pattern."""
        expr = "v1 if score < t1 else v2 if score < t2 else v3 if score < t3 else v4"
        variables = {"t1": 30, "t2": 60, "t3": 80, "v1": 1, "v2": 2, "v3": 3, "v4": 4}

        assert engine.evaluate(expr, {**variables, "score": 15}) == 1   # score < t1
        assert engine.evaluate(expr, {**variables, "score": 45}) == 2   # t1 <= score < t2
        assert engine.evaluate(expr, {**variables, "score": 70}) == 3   # t2 <= score < t3
        assert engine.evaluate(expr, {**variables, "score": 95}) == 4   # score >= t3

    def test_regression_F285_ternary_with_math_functions(self, engine: FormulaEngine) -> None:
        """F-285: ternary combined with math functions (sqrt)."""
        assert engine.evaluate("sqrt(x) if x >= 0 else 0", {"x": 16}) == pytest.approx(4.0)
        assert engine.evaluate("sqrt(x) if x >= 0 else 0", {"x": -4}) == 0

    def test_regression_F285_ifexp_disabled_rejects_ternary(self) -> None:
        """F-285: disabling with_ifexp must cause ternary expressions to fail.

        Tests _eval_in_sandbox directly (in-process) because FormulaEngine.evaluate
        runs in a subprocess where unittest.mock patches cannot reach.
        """
        from unittest.mock import patch

        from asteval import Interpreter as RealInterpreter

        from backend.shared.formula_engine import _eval_in_sandbox

        def interpreter_without_ifexp(**kwargs: object) -> RealInterpreter:
            kwargs.pop("with_ifexp", None)
            return RealInterpreter(**kwargs)

        with patch("backend.shared.formula_engine.Interpreter", interpreter_without_ifexp):
            _result, errors = _eval_in_sandbox("1 if True else 0", {})

        assert errors, "Ternary expression should fail when with_ifexp is disabled"
