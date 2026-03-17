"""Formula engine: dataclasses and asteval-based evaluator.

Moved from cosmic_queries/formulas.py and launch_risk/formulas.py
to eliminate duplication.  Enriched types added for Phase 4.
"""

from __future__ import annotations

import math
import re
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
from typing import Any

from asteval import Interpreter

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
    """pow() wrapper that rejects exponents above MAX_EXPONENT_VALUE."""
    if abs(exp) > MAX_EXPONENT_VALUE:
        raise ValueError(f"Exponent too large ({int(exp)} > {MAX_EXPONENT_VALUE})")
    return float(pow(base, exp))


def _check_exponent_bounds(expression: str) -> str | None:
    """Return an error message if an exponent literal exceeds MAX_EXPONENT_VALUE."""
    for match in _EXPONENT_RE.finditer(expression):
        value = int(match.group(1))
        if value > MAX_EXPONENT_VALUE:
            return f"Exponent too large ({value} > {MAX_EXPONENT_VALUE})"
    return None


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

        interp = Interpreter(minimal=True)
        interp.symtable["pow"] = _bounded_pow
        for name, val in variables.items():
            interp.symtable[name] = val
        interp.readonly_symbols = set(variables.keys())

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(interp, expression)
            try:
                result = future.result(timeout=EVAL_TIMEOUT_SECONDS)
            except FuturesTimeoutError as exc:
                raise FormulaEvaluationError("Expression evaluation timed out") from exc

        if interp.error:
            msgs = [err.get_error()[1] for err in interp.error]
            raise FormulaEvaluationError("; ".join(msgs))

        # Guard against ** operator bypassing _bounded_pow (F-312)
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
        interp = Interpreter(minimal=True)
        interp.symtable["pow"] = _bounded_pow
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(interp, expression)
            try:
                future.result(timeout=EVAL_TIMEOUT_SECONDS)
            except FuturesTimeoutError:
                return ["Expression validation timed out"]
        if interp.error:
            return [err.get_error()[1] for err in interp.error]
        return []
