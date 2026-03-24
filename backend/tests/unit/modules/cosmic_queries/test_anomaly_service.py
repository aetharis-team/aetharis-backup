"""Tests for AnomalyService -- anomaly detection with corrected Gaia formulas."""

import pandas as pd
import pytest

from backend.shared.anomaly import (
    Anomaly,
    AnomalyService,
    AnomalyType,
    compute_anomaly_score,
    get_severity,
    safe_source_id,
)

pytestmark = pytest.mark.unit

# -- Helpers -----------------------------------------------------------------


class TestSafeSourceId:
    def test_string_id(self):
        assert safe_source_id({"source_id": "Gaia DR3 123"}) == "Gaia DR3 123"

    def test_float_id(self):
        assert safe_source_id({"source_id": 123456.0}) == "123456"

    def test_nan_id(self):
        assert safe_source_id({"source_id": float("nan")}) == "unknown"

    def test_missing_id(self):
        assert safe_source_id({}) == "unknown"


class TestSeverity:
    def test_high(self):
        assert get_severity(5.0) == "high"
        assert get_severity(10.0) == "high"

    def test_medium(self):
        assert get_severity(3.0) == "medium"
        assert get_severity(4.9) == "medium"

    def test_low(self):
        assert get_severity(2.9) == "low"
        assert get_severity(0.5) == "low"


class TestAnomalyScore:
    def test_empty_list(self):
        assert compute_anomaly_score([]) == 0

    def test_single_photometric(self):
        a = Anomaly(
            source_id="s1",
            anomaly_type=AnomalyType.PHOTOMETRIC,
            severity="high",
            sigma=5.0,
            description="test",
            details={},
        )
        score = compute_anomaly_score([a])
        assert 0 < score <= 100

    def test_capped_at_100(self):
        anomalies = [
            Anomaly("s1", AnomalyType.PHOTOMETRIC, "high", 50.0, "x", {}),
            Anomaly("s1", AnomalyType.ASTROMETRIC, "high", 50.0, "x", {}),
            Anomaly("s1", AnomalyType.COLOR, "high", 50.0, "x", {}),
            Anomaly("s1", AnomalyType.MISSING, "high", 50.0, "x", {}),
        ]
        assert compute_anomaly_score(anomalies) == 100


# -- Photometric anomalies ---------------------------------------------------


class TestPhotometricAnomalies:
    def test_gaia_sdss_anomaly_detected(self):
        """Corrected EDR3 formula: G = g + 0.2199 - 0.6365*(BP-RP) - 0.1548*(BP-RP)^2 + 0.0064*(BP-RP)^3"""
        bp_rp = 1.0
        sdss_g = 15.0
        sdss_r = 14.5
        expected_g = sdss_g + 0.2199 - 0.6365 * bp_rp - 0.1548 * bp_rp**2 + 0.0064 * bp_rp**3
        # Set Gaia G very different from expected
        gaia_g = expected_g + 2.0  # 2 mag off

        df = pd.DataFrame(
            {
                "source_id": ["s1"],
                "phot_g_mean_mag": [gaia_g],
                "bp_rp": [bp_rp],
                "sdss_g": [sdss_g],
                "sdss_r": [sdss_r],
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_photometric_anomalies(df, sigma_threshold=3.0)
        assert len(anomalies) >= 1
        assert anomalies[0].anomaly_type == AnomalyType.PHOTOMETRIC

    def test_gaia_2mass_anomaly_detected(self):
        """Corrected EDR3: G-Ks = -0.0981 + 2.089*(BP-RP) - 0.1579*(BP-RP)^2"""
        bp_rp = 1.5
        gaia_g = 12.0
        k_mag = 8.0
        # actual G-K = 4.0, expected ~ 2.78, delta ~ 1.22, sigma ~ 1.22/0.0855 ~ 14.3

        df = pd.DataFrame(
            {
                "source_id": ["s1"],
                "phot_g_mean_mag": [gaia_g],
                "bp_rp": [bp_rp],
                "k_mag": [k_mag],
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_photometric_anomalies(df, sigma_threshold=3.0)
        assert len(anomalies) >= 1

    def test_no_photometric_data(self):
        df = pd.DataFrame({"source_id": ["s1"], "ra": [10.0]})
        svc = AnomalyService()
        anomalies = svc.detect_photometric_anomalies(df)
        assert len(anomalies) == 0


# -- Astrometric anomalies ---------------------------------------------------


class TestAstrometricAnomalies:
    def test_astrometric_vectorized(self):
        """Large positional discrepancy should be detected."""
        n = 10
        df = pd.DataFrame(
            {
                "source_id": [f"s{i}" for i in range(n)],
                "ra": [10.0] * n,
                "dec": [41.0] * n,
                "pmra": [0.0] * n,
                "pmdec": [0.0] * n,
                "xmatch_dist_arcsec": [0.1] * 8 + [5.0, 8.0],  # 2 outliers
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_astrometric_anomalies(df, sigma_threshold=3.0)
        assert len(anomalies) >= 1

    def test_no_pm_data(self):
        df = pd.DataFrame({"source_id": ["s1"], "ra": [10.0]})
        svc = AnomalyService()
        anomalies = svc.detect_astrometric_anomalies(df)
        assert len(anomalies) == 0

    def test_astrometric_with_prefixed_crossmatch(self):
        """GH-424: data produced by crossmatch with catalog_prefix must include
        xmatch_dist_arcsec so the detector finds it."""
        from backend.shared.data_sources.vizier import crossmatch_catalogs

        # Each source at a unique position so match_coordinates_sky pairs them 1:1.
        # 8 close matches (~0.25 arcsec) + 2 outliers (~25 arcsec).
        base_ra = [10.0 + i * 0.1 for i in range(10)]
        base_dec = [41.0] * 10
        cat_ra = [r + 0.00005 for r in base_ra[:8]] + [base_ra[8] + 0.007, base_ra[9] + 0.007]
        cat_dec = [41.00005] * 8 + [41.007, 41.007]

        base = pd.DataFrame(
            {
                "source_id": [f"s{i}" for i in range(10)],
                "ra": base_ra,
                "dec": base_dec,
                "pmra": [0.0] * 10,
                "pmdec": [0.0] * 10,
            }
        )
        cat2 = pd.DataFrame(
            {
                "ra": cat_ra,
                "dec": cat_dec,
                "j_mag": [14.0] * 10,
            }
        )
        merged = crossmatch_catalogs(
            base,
            cat2,
            max_sep_arcsec=60.0,
            catalog_prefix="2mass",
        )
        # The canonical column must exist
        assert "xmatch_dist_arcsec" in merged.columns
        # Detector should find anomalies in the outlier rows
        svc = AnomalyService()
        anomalies = svc.detect_astrometric_anomalies(merged, sigma_threshold=3.0)
        assert len(anomalies) >= 1


# -- Color anomalies ---------------------------------------------------------


class TestColorAnomalies:
    def test_extreme_blue(self):
        """BP-RP < -0.5 should be flagged."""
        df = pd.DataFrame(
            {
                "source_id": ["blue_star"],
                "bp_rp": [-1.5],
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_color_anomalies(df, sigma_threshold=1.0)
        assert len(anomalies) == 1
        assert (
            "blue" in anomalies[0].description.lower()
            or "color" in anomalies[0].description.lower()
        )

    def test_extreme_red(self):
        """BP-RP > 5.0 should be flagged."""
        df = pd.DataFrame(
            {
                "source_id": ["red_star"],
                "bp_rp": [6.0],
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_color_anomalies(df, sigma_threshold=1.0)
        assert len(anomalies) == 1

    def test_normal_color(self):
        """BP-RP in [0, 3] is normal, should not be flagged."""
        df = pd.DataFrame(
            {
                "source_id": ["normal"],
                "bp_rp": [1.5],
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_color_anomalies(df, sigma_threshold=3.0)
        assert len(anomalies) == 0

    def test_inf_bp_rp_skipped(self):
        """Infinite BP-RP values should be skipped (BUG-10)."""
        df = pd.DataFrame(
            {
                "source_id": ["inf_star"],
                "bp_rp": [float("inf")],
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_color_anomalies(df, sigma_threshold=3.0)
        assert len(anomalies) == 0


# -- Missing crossmatch ------------------------------------------------------


class TestMissingCrossmatch:
    def test_bright_missing_2mass(self):
        """G < 16 without 2MASS should be flagged."""
        df = pd.DataFrame(
            {
                "source_id": ["bright"],
                "phot_g_mean_mag": [14.0],
                "k_mag": [float("nan")],
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_missing_crossmatch(df)
        assert len(anomalies) >= 1
        assert anomalies[0].anomaly_type == AnomalyType.MISSING

    def test_faint_no_flag(self):
        """G > 18 without SDSS should NOT be flagged."""
        df = pd.DataFrame(
            {
                "source_id": ["faint"],
                "phot_g_mean_mag": [19.0],
            }
        )
        svc = AnomalyService()
        anomalies = svc.detect_missing_crossmatch(df)
        assert len(anomalies) == 0


# -- Full pipeline -----------------------------------------------------------


class TestAnalyzeFullPipeline:
    def test_analyze_empty_data(self):
        svc = AnomalyService()
        result = svc.analyze_crossmatch_data([], sigma_threshold=3.0)
        assert result["total_sources"] == 0
        assert result["total_anomalies"] == 0

    def test_analyze_with_data(self):
        data = [
            {
                "source_id": "s1",
                "phot_g_mean_mag": 12.0,
                "bp_rp": -2.0,  # extreme blue
                "ra": 10.0,
                "dec": 41.0,
            },
            {
                "source_id": "s2",
                "phot_g_mean_mag": 14.0,
                "bp_rp": 1.5,
                "ra": 10.0,
                "dec": 41.0,
            },
        ]
        svc = AnomalyService()
        result = svc.analyze_crossmatch_data(data, sigma_threshold=2.0)
        assert result["total_sources"] == 2
        assert result["sources_with_anomalies"] >= 1

    def test_analyze_detector_flags(self):
        """Disabled detectors should not produce anomalies of that type."""
        data = [{"source_id": "s1", "bp_rp": -3.0, "phot_g_mean_mag": 12.0}]
        svc = AnomalyService()
        result = svc.analyze_crossmatch_data(
            data,
            sigma_threshold=1.0,
            detect_color=False,
        )
        # Color detection disabled, so count should be 0
        assert result["by_type"].get("color", 0) == 0

    def test_top_anomalies_sorted_by_score(self):
        data = []
        for i in range(5):
            data.append(
                {
                    "source_id": f"s{i}",
                    "phot_g_mean_mag": 12.0,
                    "bp_rp": -3.0 - i,  # increasingly extreme
                }
            )
        svc = AnomalyService()
        result = svc.analyze_crossmatch_data(data, sigma_threshold=1.0)
        if result["top_anomalies"]:
            scores = [a["score"] for a in result["top_anomalies"]]
            assert scores == sorted(scores, reverse=True)


# -- Anomaly.to_dict ---------------------------------------------------------


class TestAnomalyToDict:
    def test_to_dict(self):
        a = Anomaly(
            source_id="s1",
            anomaly_type=AnomalyType.PHOTOMETRIC,
            severity="high",
            sigma=5.123456,
            description="Test anomaly",
            details={"delta_mag": 0.5},
        )
        d = a.to_dict()
        assert d["source_id"] == "s1"
        assert d["anomaly_type"] == "photometric"
        assert d["sigma"] == 5.12  # rounded to 2 decimals
        assert d["delta_mag"] == 0.5
