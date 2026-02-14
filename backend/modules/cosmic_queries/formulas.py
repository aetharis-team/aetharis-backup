"""Formula definitions for Cosmic Queries anomaly detection.

Placeholder for Phase 4 formula_engine DB migration. Currently defines
formulas as dataclasses with coefficients and validity ranges.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class FormulaDefinition:
    """A named formula with coefficients and metadata."""

    key: str
    name: str
    description: str
    expression: str
    coefficients: dict[str, Any] = field(default_factory=dict)
    validity_range: tuple[float, float] | None = None
    source: str = ""


FORMULAS: list[FormulaDefinition] = [
    FormulaDefinition(
        key="cosmic_queries.gaia_sdss_photometric",
        name="Gaia G vs SDSS g transform",
        description="EDR3 Table 5.6: G = g + c0 + c1*(BP-RP) + c2*(BP-RP)^2 + c3*(BP-RP)^3",
        expression="g + c0 + c1*x + c2*x**2 + c3*x**3",
        coefficients={"c0": 0.2199, "c1": -0.6365, "c2": -0.1548, "c3": 0.0064, "rms": 0.0745},
        validity_range=(0.3, 3.0),
        source="Gaia EDR3 Documentation, Table 5.6",
    ),
    FormulaDefinition(
        key="cosmic_queries.gaia_2mass_photometric",
        name="Gaia G-Ks vs BP-RP transform",
        description="EDR3 Table 5.7: G-Ks = c0 + c1*(BP-RP) + c2*(BP-RP)^2",
        expression="c0 + c1*x + c2*x**2",
        coefficients={"c0": -0.0981, "c1": 2.089, "c2": -0.1579, "rms": 0.0855},
        validity_range=(-0.5, 2.5),
        source="Gaia EDR3 Documentation, Table 5.7",
    ),
    FormulaDefinition(
        key="cosmic_queries.anomaly_score_weights",
        name="Anomaly type scoring weights",
        description="Weight per anomaly type for composite score (sum=100)",
        expression="sum(weight_i * min(sigma_i/3, 3))",
        coefficients={
            "photometric": 30,
            "astrometric": 25,
            "color": 20,
            "missing": 25,
        },
    ),
    FormulaDefinition(
        key="cosmic_queries.sigma_severity_thresholds",
        name="Sigma-based severity classification",
        description="Thresholds for high/medium/low severity",
        expression="high if sigma >= 5 else medium if sigma >= 3 else low",
        coefficients={"high": 5, "medium": 3},
    ),
    FormulaDefinition(
        key="cosmic_queries.color_range_limits",
        name="BP-RP color validity range",
        description="Valid range for stellar BP-RP color index",
        expression="bp_rp_min <= bp_rp <= bp_rp_max",
        coefficients={"bp_rp_min": -0.5, "bp_rp_max": 5.0},
    ),
]
