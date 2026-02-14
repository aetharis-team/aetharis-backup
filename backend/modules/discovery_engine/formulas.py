"""Formula definitions for Discovery Engine preset rules.

Placeholder for Phase 4 formula_engine DB migration. Currently defines
formulas as dataclasses with coefficients and validity ranges.
"""

from backend.modules.cosmic_queries.formulas import FormulaDefinition

FORMULAS: list[FormulaDefinition] = [
    FormulaDefinition(
        key="discovery_engine.white_dwarf_hunt",
        name="White Dwarf Hunt thresholds",
        description="Parallax, color, and magnitude cuts for nearby WD candidates",
        expression="parallax > parallax_min AND bp_rp < bp_rp_max AND g_mag > g_mag_min",
        coefficients={"parallax_min": 20, "bp_rp_max": 0.5, "g_mag_min": 10},
        source="Gaia DR3 WD selection criteria",
    ),
    FormulaDefinition(
        key="discovery_engine.red_outliers",
        name="Red Outliers threshold",
        description="Extremely red objects beyond normal stellar locus",
        expression="bp_rp > bp_rp_min",
        coefficients={"bp_rp_min": 4.5},
        source="Gaia DR3 color distribution tail",
    ),
    FormulaDefinition(
        key="discovery_engine.photometric_mismatch",
        name="Photometric Mismatch threshold",
        description="Cross-catalog photometric discrepancy significance",
        expression="photometric_sigma > sigma_threshold",
        coefficients={"sigma_threshold": 5},
        source="EDR3 photometric transformation residuals",
    ),
    FormulaDefinition(
        key="discovery_engine.missing_crossmatch",
        name="Missing Crossmatch thresholds",
        description="Bright Gaia source expected to have 2MASS counterpart",
        expression="g_mag < g_mag_max AND j_mag IS NULL",
        coefficients={"g_mag_max": 14},
        source="2MASS completeness limit",
    ),
    FormulaDefinition(
        key="discovery_engine.high_proper_motion",
        name="High Proper Motion threshold",
        description="Total proper motion cut for fast-moving stars",
        expression="sqrt(pmra^2 + pmdec^2) > pm_total_min",
        coefficients={"pm_total_min": 200},
        source="Luyten/NLTT proper motion catalogs",
    ),
    FormulaDefinition(
        key="discovery_engine.color_outliers",
        name="Color Outliers range",
        description="Objects outside normal BP-RP color range",
        expression="bp_rp < bp_rp_range[0] OR bp_rp > bp_rp_range[1]",
        coefficients={"bp_rp_range": [-0.5, 5.0]},
        source="Gaia DR3 color distribution limits",
    ),
]
