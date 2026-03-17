"""Tests for launch_risk config -- launch sites and target orbits."""

from backend.modules.launch_risk.config import (
    LAUNCH_SITES,
    TARGET_ORBITS,
    get_orbit_details,
    get_site_details,
    resolve_orbit_details,
)


class TestLaunchSites:
    """LAUNCH_SITES static data."""

    def test_not_empty(self):
        assert len(LAUNCH_SITES) > 0

    def test_has_10_sites(self):
        assert len(LAUNCH_SITES) == 10

    def test_coords_valid(self):
        for name, site in LAUNCH_SITES.items():
            assert -90 <= site["lat"] <= 90, f"{name} lat out of range"
            assert -180 <= site["lon"] <= 180, f"{name} lon out of range"

    def test_get_site_details_found(self):
        result = get_site_details("Cape Canaveral")
        assert result is not None
        assert result["name"] == "Cape Canaveral"
        assert result["lat"] == 28.396

    def test_get_site_details_not_found(self):
        assert get_site_details("Nonexistent") is None


class TestTargetOrbits:
    """TARGET_ORBITS static data."""

    def test_not_empty(self):
        assert len(TARGET_ORBITS) > 0

    def test_has_6_orbits(self):
        assert len(TARGET_ORBITS) == 6

    def test_get_orbit_details_found(self):
        result = get_orbit_details("LEO (400km)")
        assert result is not None
        assert result["name"] == "LEO (400km)"
        assert result["alt_min"] == 350
        assert result["alt_max"] == 450

    def test_get_orbit_details_not_found(self):
        assert get_orbit_details("Nonexistent") is None


class TestResolveOrbitDetails:
    """resolve_orbit_details -- named + custom orbits."""

    def test_named_orbit(self):
        result = resolve_orbit_details("LEO (400km)")
        assert result is not None
        assert result["name"] == "LEO (400km)"
        assert result["alt_min"] == 350

    def test_custom_orbit(self):
        result = resolve_orbit_details("custom", 800.0, 98.7)
        assert result is not None
        assert result["name"] == "custom"
        assert result["alt_min"] == 750
        assert result["alt_max"] == 850
        assert result["typical_inc"] == 98.7
        assert "800" in result["description"]

    def test_custom_missing_params(self):
        assert resolve_orbit_details("custom") is None
        assert resolve_orbit_details("custom", 800.0, None) is None
        assert resolve_orbit_details("custom", None, 98.7) is None

    def test_unknown_orbit(self):
        assert resolve_orbit_details("Nonexistent") is None
