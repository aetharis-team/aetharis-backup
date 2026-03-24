"""Seed formulas for discovery_engine module (7 formulas -- 6 preset rules + POI scoring)."""

from __future__ import annotations

from typing import Any

DISCOVERY_ENGINE_FORMULAS: list[dict[str, Any]] = [
    {
        "key": "discovery_engine.white_dwarf_hunt",
        "name": "White Dwarf Hunt thresholds",
        "description": "Parallax, color, and magnitude cuts for nearby WD candidates",
        "expression": "parallax > parallax_min AND bp_rp < bp_rp_max AND g_mag > g_mag_min",
        "parameters": {
            "parallax_min": {"default": 20, "min": 5, "max": 100, "step": 5, "unit": "mas"},
            "bp_rp_max": {"default": 0.5, "min": -1.0, "max": 2.0, "step": 0.1, "unit": "mag"},
            "g_mag_min": {"default": 10, "min": 5, "max": 20, "step": 1, "unit": "mag"},
        },
        "category": "preset_rules",
        "source": "Gaia DR3 WD selection criteria",
        "module": "discovery_engine",
        "is_system": True,
    },
    {
        "key": "discovery_engine.red_outliers",
        "name": "Red Outliers threshold",
        "description": "Extremely red objects beyond normal stellar locus",
        "expression": "bp_rp > bp_rp_min",
        "parameters": {
            "bp_rp_min": {"default": 4.5, "min": 2.0, "max": 8.0, "step": 0.5, "unit": "mag"},
        },
        "category": "preset_rules",
        "source": "Gaia DR3 color distribution tail",
        "module": "discovery_engine",
        "is_system": True,
    },
    {
        "key": "discovery_engine.photometric_mismatch",
        "name": "Photometric Mismatch threshold",
        "description": "Cross-catalog photometric discrepancy significance",
        "expression": "photometric_sigma > sigma_threshold",
        "parameters": {
            "sigma_threshold": {"default": 5, "min": 2, "max": 10, "step": 0.5, "unit": "sigma"},
        },
        "category": "preset_rules",
        "source": "EDR3 photometric transformation residuals",
        "module": "discovery_engine",
        "is_system": True,
    },
    {
        "key": "discovery_engine.missing_crossmatch",
        "name": "Missing Crossmatch thresholds",
        "description": "Bright Gaia source expected to have 2MASS counterpart",
        "expression": "g_mag < g_mag_max AND j_mag IS NULL",
        "parameters": {
            "g_mag_max": {"default": 14, "min": 10, "max": 20, "step": 1, "unit": "mag"},
        },
        "category": "preset_rules",
        "source": "2MASS completeness limit",
        "module": "discovery_engine",
        "is_system": True,
    },
    {
        "key": "discovery_engine.high_proper_motion",
        "name": "High Proper Motion threshold",
        "description": "Total proper motion cut for fast-moving stars",
        "expression": "sqrt(pmra^2 + pmdec^2) > pm_total_min",
        "parameters": {
            "pm_total_min": {"default": 200, "min": 50, "max": 1000, "step": 50, "unit": "mas/yr"},
        },
        "category": "preset_rules",
        "source": "Luyten/NLTT proper motion catalogs",
        "module": "discovery_engine",
        "is_system": True,
    },
    {
        "key": "discovery_engine.color_outliers",
        "name": "Color Outliers range",
        "description": "Objects outside normal BP-RP color range",
        "expression": "bp_rp < bp_rp_min OR bp_rp > bp_rp_max",
        "parameters": {
            "bp_rp_min": {"default": -0.5, "min": -2.0, "max": 0.0, "step": 0.1, "unit": "mag"},
            "bp_rp_max": {"default": 5.0, "min": 2.0, "max": 10.0, "step": 0.1, "unit": "mag"},
        },
        "category": "preset_rules",
        "source": "Gaia DR3 color distribution limits",
        "module": "discovery_engine",
        "is_system": True,
    },
    {
        "key": "discovery_engine.poi_score_components",
        "name": "POI score component weights",
        "description": "Scoring weights for POI interest score (0-100)",
        "expression": "priority_base + sigma_score + rarity_score + freshness_score",
        "parameters": {
            "low": {"default": 20, "min": 0, "max": 50, "step": 5, "unit": "pts"},
            "medium": {"default": 30, "min": 0, "max": 50, "step": 5, "unit": "pts"},
            "high": {"default": 35, "min": 0, "max": 50, "step": 5, "unit": "pts"},
            "critical": {"default": 40, "min": 0, "max": 50, "step": 5, "unit": "pts"},
            "sigma_max": {"default": 30, "min": 10, "max": 50, "step": 5, "unit": "pts"},
            "rarity_max": {"default": 20, "min": 5, "max": 50, "step": 5, "unit": "pts"},
            "freshness_max": {"default": 10, "min": 0, "max": 30, "step": 5, "unit": "pts"},
            "freshness_decay_hours": {"default": 24, "min": 6, "max": 72, "step": 6, "unit": "h"},
        },
        "category": "scoring",
        "module": "discovery_engine",
        "is_system": True,
    },
]
