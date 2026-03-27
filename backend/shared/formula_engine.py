"""Formula engine: dataclasses and asteval-based evaluator.

Moved from cosmic_queries/formulas.py and launch_risk/formulas.py
to eliminate duplication.  Enriched types added for Phase 4.
"""

from __future__ import annotations

import ast
import math
import multiprocessing
import re
from dataclasses import dataclass, field
from typing import Any

from asteval import Interpreter
from asteval.astutils import OPERATORS

# -- Deplace depuis cosmic_queries/formulas.py (supprime duplication launch_risk) --


@dataclass(frozen=True)
class FormulaDefinition:
    """Formule avec coefficients (format existant, conserve pour compat seed)."""

    key: str
    name: str
    description: str
    expression: str
    coefficients: dict[str, Any] = field(default_factory=dict)
    validity_range: tuple[float, float] | None = None
    source: str = ""


MAX_EXPRESSION_LENGTH = 500
MAX_EXPONENT_VALUE = 1000
EVAL_TIMEOUT_SECONDS = 2.0

_EXPONENT_RE = re.compile(r"\*\*\s*\(?(-?\d+)\)?")


def _bounded_pow(base: float, exp: float) -> float:
    """pow()/** wrapper that rejects exponents above MAX_EXPONENT_VALUE."""
    if abs(exp) > MAX_EXPONENT_VALUE:
        raise ValueError(f"Exponent too large ({int(exp)} > {MAX_EXPONENT_VALUE})")
    return base**exp  # type: ignore[no-any-return]  # asteval passes int|float, result matches input types


# Override asteval's ** operator to enforce our exponent limit (F-312)
OPERATORS[ast.Pow] = _bounded_pow


def _check_exponent_bounds(expression: str) -> str | None:
    """Return an error message if an exponent literal exceeds MAX_EXPONENT_VALUE."""
    for match in _EXPONENT_RE.finditer(expression):
        value = int(match.group(1))
        if value > MAX_EXPONENT_VALUE:
            return f"Exponent too large ({value} > {MAX_EXPONENT_VALUE})"
    return None


def _eval_in_sandbox(expression: str, variables: dict[str, Any]) -> tuple[Any, list[str]]:
    """Run asteval in a separate process to avoid GIL-blocking on timeout."""
    # Security sandbox: minimal=True disables dangerous AST nodes (imports,
    # loops, function/class defs, lambdas, comprehensions, try/except).
    # Only arithmetic, comparisons, variable access, and function calls remain.
    # with_ifexp=True re-enables ternary expressions (e.g. "Low" if x < 30 else "High")
    # needed by classification formulas. See asteval.asteval.MINIMAL_CONFIG for the full node list.
    interp = Interpreter(minimal=True, with_ifexp=True)
    interp.symtable["pow"] = _bounded_pow
    for name, val in variables.items():
        interp.symtable[name] = val
    interp.readonly_symbols = set(variables.keys())
    result = interp(expression)
    errors = [err.get_error()[1] for err in interp.error] if interp.error else []
    return result, errors


def _eval_worker(expression: str, variables: dict[str, Any], q: multiprocessing.Queue) -> None:  # type: ignore[type-arg]  # Queue generic not supported at runtime
    """Worker that evaluates in an isolated process and sends result via Queue."""
    try:
        result, errors = _eval_in_sandbox(expression, variables)
        q.put((result, errors))
    except Exception as exc:
        q.put((None, [str(exc)]))


class FormulaEvaluationError(Exception):
    """Erreur d'evaluation de formule."""


class FormulaEngine:
    """Evaluateur asteval sandboxe (sans boucles, imports, definitions)."""

    def evaluate(self, expression: str, variables: dict[str, Any]) -> float | Any:
        """Evalue une expression avec les variables donnees."""
        if len(expression) > MAX_EXPRESSION_LENGTH:
            raise FormulaEvaluationError(
                f"Expression too long ({len(expression)} > {MAX_EXPRESSION_LENGTH})"
            )
        exp_err = _check_exponent_bounds(expression)
        if exp_err:
            raise FormulaEvaluationError(exp_err)

        ctx = multiprocessing.get_context("spawn")
        q = ctx.Queue()
        p = ctx.Process(target=_eval_worker, args=(expression, variables, q))
        p.start()
        p.join(timeout=EVAL_TIMEOUT_SECONDS)
        if p.is_alive():
            p.kill()
            p.join()
            raise FormulaEvaluationError("Expression evaluation timed out")
        if p.exitcode != 0:
            raise FormulaEvaluationError("Sandbox process crashed")

        result, errors = q.get_nowait()

        if errors:
            raise FormulaEvaluationError("; ".join(errors))

        if isinstance(result, float) and (math.isinf(result) or math.isnan(result)):
            raise FormulaEvaluationError("Result is infinite or NaN")
        return result

    def validate_expression(self, expression: str) -> list[str]:
        """Dry-run pour verifier la syntaxe. Retourne les erreurs."""
        if len(expression) > MAX_EXPRESSION_LENGTH:
            return [f"Expression too long ({len(expression)} > {MAX_EXPRESSION_LENGTH})"]
        exp_err = _check_exponent_bounds(expression)
        if exp_err:
            return [exp_err]

        ctx = multiprocessing.get_context("spawn")
        q = ctx.Queue()
        p = ctx.Process(target=_eval_worker, args=(expression, {}, q))
        p.start()
        p.join(timeout=EVAL_TIMEOUT_SECONDS)
        if p.is_alive():
            p.kill()
            p.join()
            return ["Expression validation timed out"]
        if p.exitcode != 0:
            return ["Sandbox process crashed"]

        _, errors = q.get_nowait()
        errs: list[str] = errors
        return errs if errs else []
