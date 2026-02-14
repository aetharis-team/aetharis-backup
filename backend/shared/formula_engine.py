"""Formula engine: dataclasses and asteval-based evaluator.

Moved from cosmic_queries/formulas.py and launch_risk/formulas.py
to eliminate duplication.  Enriched types added for Phase 4.
"""

from __future__ import annotations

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


# -- Nouveaux types pour Phase 4 --


@dataclass(frozen=True)
class ParameterSpec:
    """Metadata d'un parametre de formule."""

    default: float | int | list
    min: float | int | None = None
    max: float | int | None = None
    step: float | int | None = None
    unit: str = ""
    color: str = ""


@dataclass(frozen=True)
class EnrichedFormulaDefinition:
    """Formule enrichie avec parametres, LaTeX, categorie."""

    key: str
    name: str
    description: str
    expression: str
    parameters: dict[str, ParameterSpec]
    latex: str = ""
    category: str = ""
    validity_range: tuple[float, float] | None = None
    source: str = ""

    @property
    def module(self) -> str:
        return self.key.split(".")[0] if "." in self.key else ""

    def defaults_dict(self) -> dict[str, float | int | list]:
        return {k: v.default for k, v in self.parameters.items()}


MAX_EXPRESSION_LENGTH = 500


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
        interp = Interpreter(minimal=True)
        for name, val in variables.items():
            interp.symtable[name] = val
        interp.readonly_symbols = set(variables.keys())
        result = interp(expression)
        if interp.error:
            msgs = [err.get_error()[1] for err in interp.error]
            raise FormulaEvaluationError("; ".join(msgs))
        return result

    def validate_expression(self, expression: str) -> list[str]:
        """Dry-run pour verifier la syntaxe. Retourne les erreurs."""
        if len(expression) > MAX_EXPRESSION_LENGTH:
            return [
                f"Expression too long ({len(expression)} > {MAX_EXPRESSION_LENGTH})"
            ]
        interp = Interpreter(minimal=True)
        interp(expression)
        if interp.error:
            return [err.get_error()[1] for err in interp.error]
        return []

    def evaluate_formula(
        self,
        formula: EnrichedFormulaDefinition,
        *,
        overrides: dict[str, Any] | None = None,
        extra_vars: dict[str, Any] | None = None,
    ) -> float | Any:
        """Evalue une formule enrichie avec defaults + overrides + extra vars."""
        merged = formula.defaults_dict()
        if overrides:
            merged.update(overrides)
        if extra_vars:
            merged.update(extra_vars)
        return self.evaluate(formula.expression, merged)
