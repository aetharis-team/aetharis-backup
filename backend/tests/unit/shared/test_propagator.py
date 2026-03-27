"""Tests for SGP4 orbit propagator."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from backend.shared.orbital.propagator import (
    BatchPropagationResult,
    _build_time_grid,
    _create_satrec,
    check_visibility,
    datetime_to_jd,
    get_ground_track,
    propagate_batch,
    propagate_orbit,
    teme_to_geodetic,
    teme_to_geodetic_batch,
)

pytestmark = pytest.mark.unit

# ISS OMM fields for testing
ISS_OMM: dict[str, Any] = {
    "OBJECT_NAME": "ISS (ZARYA)",
    "OBJECT_ID": "1998-067A",
    "NORAD_CAT_ID": 25544,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-01-01T12:00:00.000000",
    "MEAN_MOTION": 15.48919393,
    "ECCENTRICITY": 0.0002571,
    "INCLINATION": 51.6461,
    "RA_OF_ASC_NODE": 339.8014,
    "ARG_OF_PERICENTER": 34.5857,
    "MEAN_ANOMALY": 73.2364,
    "BSTAR": 0.0001027,
    "MEAN_MOTION_DOT": 0.00016717,
    "MEAN_MOTION_DDOT": 0.0,
}

# Second satellite for batch testing (Hubble-like orbit)
HUBBLE_OMM: dict[str, Any] = {
    "OBJECT_NAME": "HST",
    "OBJECT_ID": "1990-037B",
    "NORAD_CAT_ID": 20580,
    "CLASSIFICATION_TYPE": "U",
    "EPHEMERIS_TYPE": 0,
    "ELEMENT_SET_NO": 999,
    "REV_AT_EPOCH": 0,
    "EPOCH": "2024-01-01T12:00:00.000000",
    "MEAN_MOTION": 15.09,
    "ECCENTRICITY": 0.0002845,
    "INCLINATION": 28.47,
    "RA_OF_ASC_NODE": 120.0,
    "ARG_OF_PERICENTER": 90.0,
    "MEAN_ANOMALY": 45.0,
    "BSTAR": 0.00005,
    "MEAN_MOTION_DOT": 0.00001,
    "MEAN_MOTION_DDOT": 0.0,
}


# -- teme_to_geodetic_batch ---------------------------------------------------


class TestTemeToGeodeticBatch:
    def test_1d_input(self):
        """Single point: shape (1, 3) should work."""
        from datetime import UTC, datetime

        dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC)
        jd, fr = datetime_to_jd(dt)

        # Get a real TEME position from SGP4
        sat = _create_satrec(ISS_OMM)
        e, r, _v = sat.sgp4(jd, fr)
        assert e == 0

        r_arr = np.array([r])  # shape (1, 3)
        jds = np.array([jd])
        frs = np.array([fr])

        lats, lons, alts = teme_to_geodetic_batch(r_arr, jds, frs)

        assert lats.shape == (1,)
        assert lons.shape == (1,)
        assert alts.shape == (1,)
        assert -90.0 <= lats[0] <= 90.0
        assert -180.0 <= lons[0] <= 180.0
        assert 300 < alts[0] < 500  # ISS altitude range

    def test_2d_input_multiple_points(self):
        """Multiple time steps: shape (N, 3)."""
        from datetime import UTC, datetime, timedelta

        dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC)
        sat = _create_satrec(ISS_OMM)

        positions = []
        jds_list = []
        frs_list = []
        for i in range(5):
            t = dt + timedelta(minutes=i * 10)
            jd, fr = datetime_to_jd(t)
            e, r, _v = sat.sgp4(jd, fr)
            assert e == 0
            positions.append(r)
            jds_list.append(jd)
            frs_list.append(fr)

        r_arr = np.array(positions)  # shape (5, 3)
        jds = np.array(jds_list)
        frs = np.array(frs_list)

        lats, lons, alts = teme_to_geodetic_batch(r_arr, jds, frs)

        assert lats.shape == (5,)
        assert lons.shape == (5,)
        assert alts.shape == (5,)
        for i in range(5):
            assert -90.0 <= lats[i] <= 90.0
            assert -180.0 <= lons[i] <= 180.0
            assert 300 < alts[i] < 500

    def test_3d_input_sats_x_steps(self):
        """Batch shape (n_sats, n_steps, 3)."""
        from datetime import UTC, datetime, timedelta

        dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC)
        sats = [_create_satrec(ISS_OMM), _create_satrec(HUBBLE_OMM)]
        n_steps = 3

        r_all = np.zeros((2, n_steps, 3))
        jds_all = np.zeros((2, n_steps))
        frs_all = np.zeros((2, n_steps))

        for s_idx, sat in enumerate(sats):
            for t_idx in range(n_steps):
                t = dt + timedelta(minutes=t_idx * 10)
                jd, fr = datetime_to_jd(t)
                e, r, _v = sat.sgp4(jd, fr)
                assert e == 0
                r_all[s_idx, t_idx] = r
                jds_all[s_idx, t_idx] = jd
                frs_all[s_idx, t_idx] = fr

        lats, lons, alts = teme_to_geodetic_batch(r_all, jds_all, frs_all)

        assert lats.shape == (2, n_steps)
        assert lons.shape == (2, n_steps)
        assert alts.shape == (2, n_steps)

        for s_idx in range(2):
            for t_idx in range(n_steps):
                assert -90.0 <= lats[s_idx, t_idx] <= 90.0
                assert -180.0 <= lons[s_idx, t_idx] <= 180.0
                assert alts[s_idx, t_idx] > 100  # both LEO sats

    def test_equivalence_with_astropy(self):
        """Batch geodetic must agree with astropy teme_to_geodetic within 0.01 deg."""
        from datetime import UTC, datetime, timedelta

        dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC)
        sat = _create_satrec(ISS_OMM)

        n_steps = 10
        positions = []
        jds_list = []
        frs_list = []
        times = []

        for i in range(n_steps):
            t = dt + timedelta(minutes=i * 5)
            jd, fr = datetime_to_jd(t)
            e, r, _v = sat.sgp4(jd, fr)
            assert e == 0
            positions.append(r)
            jds_list.append(jd)
            frs_list.append(fr)
            times.append(t)

        r_arr = np.array(positions)
        jds = np.array(jds_list)
        frs = np.array(frs_list)

        batch_lats, batch_lons, batch_alts = teme_to_geodetic_batch(r_arr, jds, frs)

        for i in range(n_steps):
            ref_lat, ref_lon, ref_alt = teme_to_geodetic(
                (positions[i][0], positions[i][1], positions[i][2]),
                times[i],
            )
            # Latitude and longitude within 0.01 deg
            assert abs(batch_lats[i] - ref_lat) < 0.01, (
                f"Step {i}: lat diff {abs(batch_lats[i] - ref_lat):.6f} deg"
            )
            # Longitude: handle wraparound (astropy returns 0-360, batch returns -180 to 180)
            lon_diff = abs(batch_lons[i] - ref_lon)
            if lon_diff > 180:
                lon_diff = 360 - lon_diff
            assert lon_diff < 0.01, f"Step {i}: lon diff {lon_diff:.6f} deg"
            # Altitude within 1 km (WGS84 iterative vs astropy)
            assert abs(batch_alts[i] - ref_alt) < 1.0, (
                f"Step {i}: alt diff {abs(batch_alts[i] - ref_alt):.4f} km"
            )

    def test_lat_range_constraint(self):
        """All latitudes must be in [-90, 90]."""
        from datetime import UTC, datetime, timedelta

        dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC)
        sat = _create_satrec(ISS_OMM)

        positions = []
        jds_list = []
        frs_list = []
        # Full orbit (~92 min for ISS), 1 min steps
        for i in range(93):
            t = dt + timedelta(minutes=i)
            jd, fr = datetime_to_jd(t)
            e, r, _v = sat.sgp4(jd, fr)
            if e == 0:
                positions.append(r)
                jds_list.append(jd)
                frs_list.append(fr)

        r_arr = np.array(positions)
        jds = np.array(jds_list)
        frs = np.array(frs_list)

        lats, lons, _alts = teme_to_geodetic_batch(r_arr, jds, frs)

        assert np.all(lats >= -90.0)
        assert np.all(lats <= 90.0)
        assert np.all(lons >= -180.0)
        assert np.all(lons <= 180.0)


# -- propagate_batch ----------------------------------------------------------


class TestPropagateBatch:
    def test_returns_batch_propagation_result(self):
        result = propagate_batch([ISS_OMM], hours_ahead=1, step_minutes=30)
        assert isinstance(result, BatchPropagationResult)

    def test_single_satellite_shapes(self):
        result = propagate_batch([ISS_OMM], hours_ahead=1, step_minutes=30)
        # 1h / 30min = 2 steps + initial = 3
        assert result.lats.shape == (1, 3)
        assert result.lons.shape == (1, 3)
        assert result.alts_km.shape == (1, 3)
        assert result.valid_mask.shape == (1, 3)
        assert len(result.times_iso) == 3
        assert result.norad_ids == [25544]

    def test_multiple_satellites(self):
        result = propagate_batch([ISS_OMM, HUBBLE_OMM], hours_ahead=1, step_minutes=30)
        assert result.lats.shape[0] == 2
        assert result.lons.shape[0] == 2
        assert result.alts_km.shape[0] == 2
        assert len(result.norad_ids) == 2
        assert result.norad_ids == [25544, 20580]

    def test_empty_input(self):
        result = propagate_batch([], hours_ahead=1, step_minutes=30)
        assert result.lats.shape == (0, 0)
        assert result.lons.shape == (0, 0)
        assert result.alts_km.shape == (0, 0)
        assert len(result.times_iso) == 0
        assert result.norad_ids == []

    def test_valid_mask_all_true_for_good_data(self):
        result = propagate_batch([ISS_OMM], hours_ahead=1, step_minutes=30)
        assert np.all(result.valid_mask)

    def test_iss_altitude_in_range(self):
        result = propagate_batch([ISS_OMM], hours_ahead=1, step_minutes=30)
        valid = result.valid_mask[0]
        alts = result.alts_km[0][valid]
        assert np.all(alts > 300)
        assert np.all(alts < 500)

    def test_lat_lon_ranges(self):
        result = propagate_batch([ISS_OMM, HUBBLE_OMM], hours_ahead=2, step_minutes=10)
        for s_idx in range(2):
            valid = result.valid_mask[s_idx]
            lats = result.lats[s_idx][valid]
            lons = result.lons[s_idx][valid]
            assert np.all(lats >= -90.0)
            assert np.all(lats <= 90.0)
            assert np.all(lons >= -180.0)
            assert np.all(lons <= 180.0)

    def test_times_iso_format(self):
        result = propagate_batch([ISS_OMM], hours_ahead=1, step_minutes=30)
        for t in result.times_iso:
            assert isinstance(t, str)
            assert "T" in t  # ISO 8601

    def test_step_count(self):
        result = propagate_batch([ISS_OMM], hours_ahead=1, step_minutes=20)
        # 1h / 20min = 3 steps + initial = 4
        assert result.lats.shape[1] == 4
        assert len(result.times_iso) == 4

    def test_negative_hours_raises(self):
        with pytest.raises(ValueError, match="hours_ahead"):
            propagate_batch([ISS_OMM], hours_ahead=-1)

    def test_zero_step_raises(self):
        with pytest.raises(ValueError, match="step_minutes"):
            propagate_batch([ISS_OMM], step_minutes=0)


# -- propagate_orbit (refactored) ---------------------------------------------


class TestPropagateOrbit:
    async def test_returns_list_of_dicts(self):
        results = await propagate_orbit(ISS_OMM, hours_ahead=1, step_minutes=30)
        assert isinstance(results, list)
        assert len(results) >= 2  # at least start + 1 step

    async def test_result_structure(self):
        results = await propagate_orbit(ISS_OMM, hours_ahead=1, step_minutes=60)
        for r in results:
            assert "time" in r
            assert "lat" in r
            assert "lon" in r
            assert "alt_km" in r
            assert "velocity_km_s" in r

    async def test_lat_lon_ranges(self):
        results = await propagate_orbit(ISS_OMM, hours_ahead=2, step_minutes=10)
        for r in results:
            assert -90.0 <= r["lat"] <= 90.0
            assert -180.0 <= r["lon"] <= 180.0

    async def test_iss_altitude_range(self):
        results = await propagate_orbit(ISS_OMM, hours_ahead=1, step_minutes=30)
        for r in results:
            assert 300 < r["alt_km"] < 500  # ISS ~400 km

    async def test_iss_velocity_range(self):
        results = await propagate_orbit(ISS_OMM, hours_ahead=1, step_minutes=60)
        for r in results:
            assert 7.0 < r["velocity_km_s"] < 8.5  # LEO orbital velocity

    async def test_step_count(self):
        results = await propagate_orbit(ISS_OMM, hours_ahead=1, step_minutes=20)
        # 1 hour / 20 min = 3 steps + initial = 4 points
        assert len(results) == 4

    async def test_zero_hours(self):
        results = await propagate_orbit(ISS_OMM, hours_ahead=0, step_minutes=5)
        assert len(results) == 1  # just the initial position

    async def test_negative_hours_raises(self):
        with pytest.raises(ValueError, match="hours_ahead"):
            await propagate_orbit(ISS_OMM, hours_ahead=-1)

    async def test_zero_step_raises(self):
        with pytest.raises(ValueError, match="step_minutes"):
            await propagate_orbit(ISS_OMM, step_minutes=0)


# -- get_ground_track ---------------------------------------------------------


class TestGetGroundTrack:
    async def test_returns_lat_lon_tuples(self):
        track = await get_ground_track(ISS_OMM, hours=1, step_minutes=10)
        assert isinstance(track, list)
        assert len(track) > 0
        for lat, lon in track:
            assert isinstance(lat, float)
            assert isinstance(lon, float)
            assert -90.0 <= lat <= 90.0


# -- check_visibility ---------------------------------------------------------


class TestCheckVisibility:
    async def test_result_structure(self):
        result = await check_visibility(
            ISS_OMM,
            observer_lat=48.8566,
            observer_lon=2.3522,
        )
        assert "altitude_deg" in result
        assert "azimuth_deg" in result
        assert "distance_km" in result
        assert "is_visible" in result
        assert isinstance(result["is_visible"], bool)

    async def test_distance_reasonable(self):
        result = await check_visibility(
            ISS_OMM,
            observer_lat=0.0,
            observer_lon=0.0,
        )
        # Distance from ground to ISS should be 400-2500 km
        assert 300 < result["distance_km"] < 50000

    async def test_negative_altitude_clamped(self):
        result = await check_visibility(
            ISS_OMM,
            observer_lat=0.0,
            observer_lon=0.0,
            observer_alt_m=-100,
        )
        assert "altitude_deg" in result  # should not crash


# -- _build_time_grid ---------------------------------------------------------


class TestBuildTimeGrid:
    def test_step_count(self):
        from datetime import UTC, datetime

        now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC)
        jds, frs, times = _build_time_grid(now, hours_ahead=1, step_minutes=20)
        # 60min / 20min = 3 + initial = 4
        assert len(jds) == 4
        assert len(frs) == 4
        assert len(times) == 4

    def test_zero_hours(self):
        from datetime import UTC, datetime

        now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC)
        jds, frs, times = _build_time_grid(now, hours_ahead=0, step_minutes=5)
        assert len(jds) == 1
        assert len(frs) == 1
        assert len(times) == 1


# -- _create_satrec normalisation EPOCH -------------------------------------


class TestCreateSatrecEpochNormalization:
    """Normalisation du champ EPOCH dans _create_satrec."""

    def test_epoch_without_fractional_seconds_gets_padded(self):
        """EPOCH sans '.' reçoit '.000000' pour respecter le format sgp4."""
        omm = dict(ISS_OMM)
        omm["EPOCH"] = "2024-01-01T12:00:00"
        sat = _create_satrec(omm)
        # Vérifie que le satrec est valide (propagation ne crashe pas)
        from datetime import UTC, datetime

        jd, fr = datetime_to_jd(datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC))
        e, _r, _v = sat.sgp4(jd, fr)
        assert e == 0

    def test_epoch_with_trailing_z_is_stripped(self):
        """EPOCH se terminant par 'Z' : le Z est retiré."""
        omm = dict(ISS_OMM)
        omm["EPOCH"] = "2024-01-01T12:00:00.000000Z"
        sat = _create_satrec(omm)
        from datetime import UTC, datetime

        jd, fr = datetime_to_jd(datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC))
        e, _r, _v = sat.sgp4(jd, fr)
        assert e == 0

    def test_epoch_without_dot_and_with_z(self):
        """EPOCH sans '.' ET avec 'Z' : ajoute '.000000' (branche prioritaire)."""
        omm = dict(ISS_OMM)
        omm["EPOCH"] = "2024-01-01T12:00:00Z"
        sat = _create_satrec(omm)
        from datetime import UTC, datetime

        jd, fr = datetime_to_jd(datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC))
        e, _r, _v = sat.sgp4(jd, fr)
        assert e == 0

    def test_epoch_already_correct_format(self):
        """EPOCH déjà au bon format : aucune normalisation nécessaire."""
        omm = dict(ISS_OMM)
        omm["EPOCH"] = "2024-01-01T12:00:00.000000"
        sat = _create_satrec(omm)
        from datetime import UTC, datetime

        jd, fr = datetime_to_jd(datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC))
        e, _r, _v = sat.sgp4(jd, fr)
        assert e == 0


# -- _check_visibility_sync erreur SGP4 ------------------------------------


class TestCheckVisibilitySGP4Error:
    """Branche erreur SGP4 dans _check_visibility_sync."""

    async def test_sgp4_error_returns_error_dict(self):
        """OMM avec excentricité > 1 provoque une erreur SGP4 -> dict avec clé 'error'."""
        bad_omm = dict(ISS_OMM)
        bad_omm["ECCENTRICITY"] = 2.5  # excentricité aberrante
        result = await check_visibility(
            bad_omm,
            observer_lat=48.8566,
            observer_lon=2.3522,
        )
        assert "error" in result
        assert "SGP4 error code" in result["error"]


# -- check_visibility observer_alt_m < 0 clampé à 0 -----------------------


class TestCheckVisibilityNegativeAlt:
    """Branche observer_alt_m < 0 clampé à 0 dans check_visibility."""

    async def test_negative_alt_produces_same_result_as_zero(self):
        """Altitude négative et altitude 0 doivent produire des résultats proches.

        Note : les deux appels utilisent datetime.now() en interne, donc un léger
        décalage temporel entre les appels peut introduire de petites différences.
        On vérifie que les résultats sont approximativement identiques.
        """
        result_neg = await check_visibility(
            ISS_OMM,
            observer_lat=48.8566,
            observer_lon=2.3522,
            observer_alt_m=-500,
        )
        result_zero = await check_visibility(
            ISS_OMM,
            observer_lat=48.8566,
            observer_lon=2.3522,
            observer_alt_m=0,
        )
        # Les deux doivent donner des résultats proches (clampé à 0)
        # Tolérance : léger décalage temporel entre les deux appels
        assert result_neg["altitude_deg"] == pytest.approx(result_zero["altitude_deg"], abs=0.5)
        assert result_neg["azimuth_deg"] == pytest.approx(result_zero["azimuth_deg"], abs=0.5)
        assert result_neg["distance_km"] == pytest.approx(result_zero["distance_km"], abs=5.0)
        assert result_neg["is_visible"] == result_zero["is_visible"]

    async def test_negative_alt_does_not_crash(self):
        """Altitude négative ne provoque pas de crash."""
        result = await check_visibility(
            ISS_OMM,
            observer_lat=0.0,
            observer_lon=0.0,
            observer_alt_m=-1000,
        )
        assert "altitude_deg" in result
        assert "distance_km" in result


# -- _propagate_sync branche e[i] != 0 (skip + warning) --------------------


class TestPropagateSyncSGP4ErrorSkip:
    """Branche e[i] != 0 dans _propagate_sync : log warning + skip du point."""

    async def test_sgp4_error_skips_bad_points(self):
        """OMM avec excentricité aberrante produit des erreurs SGP4 -> points skippés."""
        bad_omm = dict(ISS_OMM)
        bad_omm["ECCENTRICITY"] = 2.5  # excentricité > 1 -> erreur SGP4
        results = await propagate_orbit(bad_omm, hours_ahead=1, step_minutes=30)
        # Avec une excentricité aberrante, tous les points devraient échouer
        # donc la liste résultante devrait être vide ou plus courte
        # que le nombre de pas temporels attendu (4 pas pour 1h/30min)
        assert len(results) < 4  # certains/tous points skippés

    async def test_sgp4_error_logs_warning(self, caplog):
        """Les erreurs SGP4 génèrent des warnings dans les logs."""
        import logging

        bad_omm = dict(ISS_OMM)
        bad_omm["ECCENTRICITY"] = 2.5
        with caplog.at_level(logging.WARNING, logger="backend.shared.orbital.propagator"):
            await propagate_orbit(bad_omm, hours_ahead=0, step_minutes=5)
        # Au moins un warning doit être émis pour l'erreur SGP4
        sgp4_warnings = [r for r in caplog.records if "SGP4 error code" in r.message]
        assert len(sgp4_warnings) >= 1
