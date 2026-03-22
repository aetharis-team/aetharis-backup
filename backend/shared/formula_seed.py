"""Seed data for the 27 shared formulas (15 launch_risk, 12 others).

Default values match EXACTLY the magic numbers currently hardcoded in:
- backend/shared/anomaly_service.py
- backend/modules/launch_risk/service.py
- backend/modules/discovery_engine/rules_service.py

NOTE(F-412): This file is intentionally long (~570 lines) because it contains
inline formula definitions as structured data. Extracting to JSON/YAML would
lose type checking and IDE navigation with no readability gain.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from backend.shared.formula_repository import FormulaRepository

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

SEED_FORMULAS: list[dict[str, Any]] = [
    # =========================================================================
    # cosmic_queries (5 formulas)
    # =========================================================================
    {
        "key": "cosmic_queries.gaia_sdss_photometric",
        "name": "Gaia G vs SDSS g transform",
        "description": "EDR3 Table 5.6: G = g + c0 + c1*(BP-RP) + c2*(BP-RP)^2 + c3*(BP-RP)^3",
        "expression": "g + c0 + c1*x + c2*x**2 + c3*x**3",
        "parameters": {
            "c0": {
                "default": 0.2199,
                "min": 0.0,
                "max": 1.0,
                "step": 0.001,
                "unit": "mag",
                "color": "#2196F3",
            },
            "c1": {
                "default": -0.6365,
                "min": -2.0,
                "max": 0.0,
                "step": 0.001,
                "unit": "mag",
                "color": "#4CAF50",
            },
            "c2": {
                "default": -0.1548,
                "min": -1.0,
                "max": 0.0,
                "step": 0.001,
                "unit": "mag",
                "color": "#FF9800",
            },
            "c3": {
                "default": 0.0064,
                "min": -0.1,
                "max": 0.1,
                "step": 0.0001,
                "unit": "mag",
                "color": "#9C27B0",
            },
            "rms": {
                "default": 0.0745,
                "min": 0.01,
                "max": 0.5,
                "step": 0.001,
                "unit": "mag",
                "color": "#F44336",
            },
        },
        "latex": r"G = g_{\mathrm{SDSS}} + {\color{#2196F3}0.2199} {\color{#4CAF50}-0.6365}\,(BP{-}RP) {\color{#FF9800}-0.1548}\,(BP{-}RP)^2 + {\color{#9C27B0}0.0064}\,(BP{-}RP)^3",
        "category": "photometric_transform",
        "validity_range_min": 0.3,
        "validity_range_max": 3.0,
        "source": "Gaia EDR3 Documentation, Table 5.6",
        "module": "cosmic_queries",
        "is_system": True,
    },
    {
        "key": "cosmic_queries.gaia_2mass_photometric",
        "name": "Gaia G-Ks vs BP-RP transform",
        "description": "EDR3 Table 5.7: G-Ks = c0 + c1*(BP-RP) + c2*(BP-RP)^2",
        "expression": "c0 + c1*x + c2*x**2",
        "parameters": {
            "c0": {
                "default": -0.0981,
                "min": -1.0,
                "max": 1.0,
                "step": 0.001,
                "unit": "mag",
                "color": "#2196F3",
            },
            "c1": {
                "default": 2.089,
                "min": 0.0,
                "max": 5.0,
                "step": 0.001,
                "unit": "mag",
                "color": "#4CAF50",
            },
            "c2": {
                "default": -0.1579,
                "min": -1.0,
                "max": 0.0,
                "step": 0.001,
                "unit": "mag",
                "color": "#FF9800",
            },
            "rms": {
                "default": 0.0855,
                "min": 0.01,
                "max": 0.5,
                "step": 0.001,
                "unit": "mag",
                "color": "#F44336",
            },
        },
        "latex": r"G - K_s = {\color{#2196F3}-0.0981} + {\color{#4CAF50}2.089}\,(BP{-}RP) {\color{#FF9800}-0.1579}\,(BP{-}RP)^2",
        "category": "photometric_transform",
        "validity_range_min": -0.5,
        "validity_range_max": 2.5,
        "source": "Gaia EDR3 Documentation, Table 5.7",
        "module": "cosmic_queries",
        "is_system": True,
    },
    {
        "key": "cosmic_queries.anomaly_score_weights",
        "name": "Anomaly type scoring weights",
        "description": "Weight per anomaly type for composite score (sum=100)",
        "expression": "sum(weight_i * min(sigma_i/3, 3))",
        "parameters": {
            "photometric": {
                "default": 30,
                "min": 0,
                "max": 100,
                "step": 5,
                "unit": "pts",
                "color": "#2196F3",
            },
            "astrometric": {
                "default": 25,
                "min": 0,
                "max": 100,
                "step": 5,
                "unit": "pts",
                "color": "#4CAF50",
            },
            "color": {
                "default": 20,
                "min": 0,
                "max": 100,
                "step": 5,
                "unit": "pts",
                "color": "#FF9800",
            },
            "missing": {
                "default": 25,
                "min": 0,
                "max": 100,
                "step": 5,
                "unit": "pts",
                "color": "#9C27B0",
            },
        },
        "latex": r"S = \sum_i w_i \cdot \min\!\left(\frac{\sigma_i}{3},\, 3\right)",
        "category": "anomaly_detection",
        "source": "",
        "module": "cosmic_queries",
        "is_system": True,
    },
    {
        "key": "cosmic_queries.sigma_severity_thresholds",
        "name": "Sigma-based severity classification",
        "description": "Thresholds for high/medium/low severity",
        "expression": "high if sigma >= high_t else medium if sigma >= medium_t else low",
        "parameters": {
            "high": {"default": 5, "min": 1, "max": 10, "step": 0.5, "unit": "sigma"},
            "medium": {"default": 3, "min": 1, "max": 10, "step": 0.5, "unit": "sigma"},
        },
        "category": "anomaly_detection",
        "module": "cosmic_queries",
        "is_system": True,
    },
    {
        "key": "cosmic_queries.color_range_limits",
        "name": "BP-RP color validity range",
        "description": "Valid range for stellar BP-RP color index",
        "expression": "bp_rp_min <= bp_rp <= bp_rp_max",
        "parameters": {
            "bp_rp_min": {"default": -0.5, "min": -2.0, "max": 0.0, "step": 0.1, "unit": "mag"},
            "bp_rp_max": {"default": 5.0, "min": 2.0, "max": 10.0, "step": 0.1, "unit": "mag"},
        },
        "category": "anomaly_detection",
        "module": "cosmic_queries",
        "is_system": True,
    },
    # =========================================================================
    # launch_risk (14 formulas)
    # =========================================================================
    {
        "key": "launch_risk.debris_density_scale",
        "name": "Debris density risk scaling",
        "description": "Converts density (objects/1000km^3 in observation band incl. margin) to 0-25 risk score",
        "expression": "min(density * k, max_score)",
        "parameters": {
            "k": {
                "default": 10000,
                "min": 100,
                "max": 50000,
                "step": 100,
                "unit": "",
                "color": "#F44336",
            },
            "max_score": {
                "default": 25,
                "min": 5,
                "max": 50,
                "step": 1,
                "unit": "pts",
                "color": "#2196F3",
            },
        },
        "latex": r"\mathrm{score} = \min\!\left(d \cdot {\color{#F44336}10000},\, {\color{#2196F3}25}\right)",
        "category": "risk_model",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.collision_prob_scale_log",
        "name": "Collision probability log scaling (NASA CARA)",
        "description": "Log-scale Pc scoring: score = min(max(0, 30 + log10(max(prob, floor)) * k), max)",
        "expression": "min(max(0, max_score + log10(max(prob, floor)) * k), max_score)",
        "parameters": {
            "k": {"default": 3, "min": 1, "max": 10, "step": 0.5, "unit": "", "color": "#F44336"},
            "floor": {"default": 1e-10, "min": 1e-15, "max": 1e-5, "step": 1e-10, "unit": ""},
            "max_score": {
                "default": 30,
                "min": 10,
                "max": 50,
                "step": 1,
                "unit": "pts",
                "color": "#2196F3",
            },
        },
        "latex": r"\mathrm{score} = \min\!\left(\max\!\left(0,\, {\color{#2196F3}30} + \log_{10}(P_c) \cdot {\color{#F44336}3}\right),\, {\color{#2196F3}30}\right)",
        "category": "risk_model",
        "source": "NASA Conjunction Assessment Risk Analysis (CARA) thresholds",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.conjunction_events_scale",
        "name": "Conjunction events risk scaling",
        "description": "Converts close approach count to 0-20 risk score",
        "expression": "min(count * k, max_score)",
        "parameters": {
            "k": {"default": 2, "min": 1, "max": 10, "step": 0.5, "unit": ""},
            "max_score": {"default": 20, "min": 5, "max": 50, "step": 1, "unit": "pts"},
        },
        "category": "risk_model",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.orbital_congestion_scale",
        "name": "Orbital congestion risk scaling",
        "description": "Converts total tracked objects to 0-15 risk score",
        "expression": "min(total_objects / divisor, max_score)",
        "parameters": {
            "divisor": {"default": 10, "min": 1, "max": 100, "step": 1, "unit": ""},
            "max_score": {"default": 15, "min": 5, "max": 50, "step": 1, "unit": "pts"},
        },
        "category": "risk_model",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.temporal_factor",
        "name": "Temporal risk heuristic",
        "description": "Day/night activity factor (6-18 UTC = peak)",
        "expression": "day if start <= hour <= end else night",
        "parameters": {
            "day": {"default": 6, "min": 0, "max": 10, "step": 1, "unit": "pts"},
            "night": {"default": 3, "min": 0, "max": 10, "step": 1, "unit": "pts"},
            "start": {"default": 6, "min": 0, "max": 12, "step": 1, "unit": "h"},
            "end": {"default": 18, "min": 12, "max": 23, "step": 1, "unit": "h"},
        },
        "category": "risk_model",
        "source": "Operational heuristic (no published reference)",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.risk_level_thresholds",
        "name": "Risk level classification",
        "description": "Score thresholds for Low/Medium/High/Critical",
        "expression": "Low if score < low else Medium if score < medium else High if score < high else Critical",
        "parameters": {
            "low": {
                "default": 20,
                "min": 5,
                "max": 40,
                "step": 5,
                "unit": "pts",
                "color": "#4CAF50",
            },
            "medium": {
                "default": 40,
                "min": 20,
                "max": 60,
                "step": 5,
                "unit": "pts",
                "color": "#FF9800",
            },
            "high": {
                "default": 60,
                "min": 40,
                "max": 80,
                "step": 5,
                "unit": "pts",
                "color": "#F44336",
            },
        },
        "latex": r"\begin{cases} \text{Low} & s < {\color{#4CAF50}20} \\ \text{Medium} & s < {\color{#FF9800}40} \\ \text{High} & s < {\color{#F44336}60} \\ \text{Critical} & \text{otherwise} \end{cases}",
        "category": "risk_model",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.success_probability_cap",
        "name": "Success probability calculation",
        "description": "Derives success probability from risk score with reliability factor",
        "expression": "max(min((100 - score) * factor, cap), floor)",
        "parameters": {
            "cap": {"default": 99.5, "min": 90.0, "max": 100.0, "step": 0.5, "unit": "%"},
            "factor": {"default": 0.98, "min": 0.5, "max": 1.0, "step": 0.01, "unit": ""},
            "floor": {"default": 50, "min": 0, "max": 80, "step": 5, "unit": "%"},
        },
        "category": "risk_model",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.conjunction_threshold_km",
        "name": "Conjunction distance threshold",
        "description": "Maximum distance (km) for close approach detection",
        "expression": "distance < threshold",
        "parameters": {
            "threshold": {"default": 20.0, "min": 1.0, "max": 100.0, "step": 1.0, "unit": "km"},
        },
        "category": "risk_model",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.trajectory_points",
        "name": "Trajectory discretization",
        "description": "Simplified ascent profile with exponential altitude model",
        "expression": "alt = target_alt * (1 - exp(-3*t)), downrange = t * downrange_km",
        "parameters": {
            "num_points": {"default": 30, "min": 10, "max": 100, "step": 5, "unit": ""},
            "downrange_km": {"default": 500, "min": 100, "max": 2000, "step": 50, "unit": "km"},
            "ascent_time_s": {"default": 600, "min": 300, "max": 1800, "step": 60, "unit": "s"},
        },
        "category": "trajectory",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.density_risk_thresholds",
        "name": "Density risk classification",
        "description": "Density thresholds for orbital shell risk levels",
        "expression": "low if d < low else moderate if d < mod else elevated if d < elev else high",
        "parameters": {
            "low": {
                "default": 0.001,
                "min": 0.0001,
                "max": 0.01,
                "step": 0.0001,
                "unit": "obj/1000km3",
            },
            "mod": {
                "default": 0.01,
                "min": 0.001,
                "max": 0.1,
                "step": 0.001,
                "unit": "obj/1000km3",
            },
            "elev": {"default": 0.1, "min": 0.01, "max": 1.0, "step": 0.01, "unit": "obj/1000km3"},
        },
        "category": "risk_model",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.close_approach_risk",
        "name": "Close approach risk classification",
        "description": "Distance-based risk level for individual approaches",
        "expression": "critical if d < critical else high if d < high_t else moderate",
        "parameters": {
            "critical": {"default": 1, "min": 0.1, "max": 5, "step": 0.1, "unit": "km"},
            "high": {"default": 5, "min": 1, "max": 20, "step": 1, "unit": "km"},
        },
        "category": "risk_model",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.rec_thresholds",
        "name": "Recommendation triggers",
        "description": "Thresholds that activate specific safety recommendations",
        "expression": "conditional checks on factors/counts",
        "parameters": {
            "debris": {"default": 15, "min": 5, "max": 25, "step": 1, "unit": "pts"},
            "conj": {"default": 5, "min": 1, "max": 20, "step": 1, "unit": "count"},
            "coll": {"default": 10, "min": 1, "max": 30, "step": 1, "unit": "pts"},
            "count": {"default": 50, "min": 10, "max": 200, "step": 10, "unit": "count"},
        },
        "category": "recommendations",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.window_factors",
        "name": "Optimal window parameters",
        "description": "Risk variation factors for 72h launch window forecast",
        "expression": "risk * hour_factor * day_factor * (1 + amp * sin(i * 0.5))",
        "parameters": {
            "day": {"default": 1.1, "min": 0.5, "max": 2.0, "step": 0.05, "unit": ""},
            "night": {"default": 0.9, "min": 0.5, "max": 2.0, "step": 0.05, "unit": ""},
            "offset": {"default": 0.02, "min": 0.0, "max": 0.1, "step": 0.005, "unit": ""},
            "amp": {"default": 0.15, "min": 0.0, "max": 0.5, "step": 0.01, "unit": ""},
        },
        "category": "trajectory",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.earth_constants",
        "name": "Earth physical constants",
        "description": "WGS84 Earth radius and gravitational parameter",
        "expression": "R_earth, mu_earth",
        "parameters": {
            "R": {"default": 6371.0, "unit": "km"},
            "mu": {"default": 398600.4418, "unit": "km3/s2"},
        },
        "category": "constants",
        "source": "WGS84",
        "module": "launch_risk",
        "is_system": True,
    },
    {
        "key": "launch_risk.lat_distance_km",
        "name": "Latitude/longitude to km conversion",
        "description": "Approximate degree-to-km conversion for distance calculations",
        "expression": "lat_km = lat_deg * lat_factor, lon_km = lon_deg * lon_base * cos(lat)",
        "parameters": {
            "lat": {"default": 111, "unit": "km/deg"},
            "lon_base": {"default": 111, "unit": "km/deg"},
        },
        "category": "constants",
        "module": "launch_risk",
        "is_system": True,
    },
    # =========================================================================
    # discovery_engine (7 formulas -- 6 preset rules + POI scoring)
    # =========================================================================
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


async def seed_formulas(db: AsyncSession) -> int:
    """Insert seed formulas into DB (idempotent)."""
    repo = FormulaRepository(db)
    count = await repo.upsert_seed(SEED_FORMULAS)
    await db.commit()
    return count
