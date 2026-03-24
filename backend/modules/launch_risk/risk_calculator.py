"""Pure risk calculation functions -- 5-factor model, trajectory, collision, recommendations.

Extracted from RiskService (F-329, F-331).
All functions are stateless (no I/O, no DB, no cache).

This module is a re-export facade: the actual implementations live in
_helpers, density, trajectory, and scoring sub-modules.
"""

from backend.modules.launch_risk._helpers import (  # noqa: F401
    _fc,
    _safe_float,
    get_risk_level,
)
from backend.modules.launch_risk.density import (  # noqa: F401
    _classify_density_risk,
    _count_object_types,
    _empty_density_result,
    calculate_orbital_density,
)
from backend.modules.launch_risk.scoring import (  # noqa: F401
    RiskFactors,
    _collision_rec,
    _conjunction_rec,
    _debris_rec,
    _high_debris_rec,
    assess_launch_risk,
    calculate_risk_factors,
    categorize_window_risk,
    check_threshold_recommendations,
    format_day_label,
    generate_optimal_windows,
    generate_recommendations,
    get_risk_level_recommendation,
)
from backend.modules.launch_risk.trajectory import (  # noqa: F401
    _approaches_to_probability,
    _dedup_by_norad,
    _filter_valid_objects,
    calculate_collision_probability,
    calculate_keplerian_conjunction,
    generate_trajectory_points,
)
