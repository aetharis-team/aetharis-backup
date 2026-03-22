"""Tests for sed_calculator -- pure SED computation functions."""

import math

import pytest

from backend.modules.cosmic_queries.sed_calculator import (
    _SED_ZERO_POINTS,
    LN10,
    _blackbody_curve,
    compute_sed,
)

pytestmark = pytest.mark.unit


class TestComputeSED:
    """Tests for compute_sed pure function."""

    def test_single_band(self):
        magnitudes = [{"band": "phot_g_mean_mag", "value": 10.0}]
        result = compute_sed(magnitudes)
        assert len(result["wavelengths_um"]) == 1
        assert len(result["fluxes_jy"]) == 1
        assert result["bands"] == ["phot_g_mean_mag"]
        assert result["errors_jy"] == [None]

    def test_multiple_bands(self):
        magnitudes = [
            {"band": "phot_g_mean_mag", "value": 10.0},
            {"band": "j_mag", "value": 9.0},
            {"band": "k_mag", "value": 8.5},
        ]
        result = compute_sed(magnitudes)
        assert len(result["wavelengths_um"]) == 3
        assert len(result["fluxes_jy"]) == 3
        assert result["bands"] == ["phot_g_mean_mag", "j_mag", "k_mag"]

    def test_unknown_band_skipped(self):
        magnitudes = [
            {"band": "phot_g_mean_mag", "value": 10.0},
            {"band": "nonexistent_band", "value": 5.0},
        ]
        result = compute_sed(magnitudes)
        assert len(result["wavelengths_um"]) == 1
        assert result["bands"] == ["phot_g_mean_mag"]

    def test_error_propagation(self):
        magnitudes = [{"band": "phot_g_mean_mag", "value": 10.0, "error": 0.05}]
        result = compute_sed(magnitudes)
        assert result["errors_jy"][0] is not None
        assert result["errors_jy"][0] > 0

    def test_error_formula_correct(self):
        """Verify error = flux * 0.4 * ln(10) * |mag_err|."""
        magnitudes = [{"band": "phot_g_mean_mag", "value": 10.0, "error": 0.1}]
        result = compute_sed(magnitudes)
        flux = result["fluxes_jy"][0]
        expected_err = flux * 0.4 * LN10 * 0.1
        assert result["errors_jy"][0] == pytest.approx(expected_err)

    def test_flux_calculation_correct(self):
        """Verify flux = F0 * 10^(-0.4 * mag)."""
        mag = 10.0
        f0, wl = _SED_ZERO_POINTS["phot_g_mean_mag"]
        expected_flux = f0 * math.pow(10, -0.4 * mag)
        result = compute_sed([{"band": "phot_g_mean_mag", "value": mag}])
        assert result["fluxes_jy"][0] == pytest.approx(expected_flux)
        assert result["wavelengths_um"][0] == wl

    def test_empty_input(self):
        result = compute_sed([])
        assert result["wavelengths_um"] == []
        assert result["fluxes_jy"] == []
        assert result["errors_jy"] == []
        assert result["bands"] == []

    def test_all_unknown_bands(self):
        magnitudes = [
            {"band": "fake_a", "value": 10.0},
            {"band": "fake_b", "value": 5.0},
        ]
        result = compute_sed(magnitudes)
        assert result["wavelengths_um"] == []

    def test_no_blackbody_without_teff(self):
        magnitudes = [
            {"band": "phot_g_mean_mag", "value": 10.0},
            {"band": "j_mag", "value": 9.0},
        ]
        result = compute_sed(magnitudes)
        assert "blackbody_wavelengths_um" not in result

    def test_blackbody_with_teff(self):
        magnitudes = [
            {"band": "phot_g_mean_mag", "value": 10.0},
            {"band": "j_mag", "value": 9.0},
        ]
        result = compute_sed(magnitudes, teff=5800.0)
        assert "blackbody_wavelengths_um" in result
        assert "blackbody_fluxes_jy" in result
        assert len(result["blackbody_wavelengths_um"]) > 0
        assert len(result["blackbody_fluxes_jy"]) == len(result["blackbody_wavelengths_um"])

    def test_no_blackbody_with_single_point(self):
        """Need >= 2 wavelengths for blackbody fit."""
        magnitudes = [{"band": "phot_g_mean_mag", "value": 10.0}]
        result = compute_sed(magnitudes, teff=5800.0)
        assert "blackbody_wavelengths_um" not in result


class TestBlackbodyCurve:
    """Tests for _blackbody_curve pure function."""

    def test_returns_wavelengths_and_fluxes(self):
        obs_wl = [0.623, 1.235]
        obs_flux = [100.0, 200.0]
        bb_wl, bb_fl = _blackbody_curve(obs_wl, obs_flux, teff=5800.0)
        assert len(bb_wl) > 0
        assert len(bb_wl) == len(bb_fl)

    def test_wavelength_range_extended(self):
        """Output range should extend beyond input range."""
        obs_wl = [0.623, 1.235]
        obs_flux = [100.0, 200.0]
        bb_wl, _bb_fl = _blackbody_curve(obs_wl, obs_flux, teff=5800.0)
        assert min(bb_wl) < min(obs_wl)
        assert max(bb_wl) > max(obs_wl)

    def test_custom_n_points(self):
        obs_wl = [0.623, 1.235]
        obs_flux = [100.0, 200.0]
        bb_wl, _bb_fl = _blackbody_curve(obs_wl, obs_flux, teff=5800.0, n_points=50)
        # May be slightly less than 50 if some points have fl=0
        assert len(bb_wl) <= 50

    def test_all_fluxes_positive(self):
        obs_wl = [0.623, 1.235]
        obs_flux = [100.0, 200.0]
        _bb_wl, bb_fl = _blackbody_curve(obs_wl, obs_flux, teff=5800.0)
        assert all(f > 0 for f in bb_fl)


class TestConstants:
    """Tests for SED constants."""

    def test_ln10_value(self):
        assert pytest.approx(math.log(10)) == LN10

    def test_zero_points_gaia_bands(self):
        assert "phot_g_mean_mag" in _SED_ZERO_POINTS
        assert "phot_bp_mean_mag" in _SED_ZERO_POINTS
        assert "phot_rp_mean_mag" in _SED_ZERO_POINTS

    def test_zero_points_2mass_bands(self):
        assert "j_mag" in _SED_ZERO_POINTS
        assert "h_mag" in _SED_ZERO_POINTS
        assert "k_mag" in _SED_ZERO_POINTS

    def test_zero_points_tuple_format(self):
        for band, (f0, wl) in _SED_ZERO_POINTS.items():
            assert f0 > 0, f"Zero flux for {band} must be positive"
            assert wl > 0, f"Wavelength for {band} must be positive"
