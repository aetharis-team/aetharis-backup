"""VizieR astronomical catalog queries with async Redis caching.

Ported from App-RefactorV3/src/services/data_sources/vizier.py.
Key changes: async, RedisCache injection, no threading locks.
"""

from __future__ import annotations

import asyncio
import logging
from functools import partial
from typing import TYPE_CHECKING, Any

import astropy.units as u
import numpy as np
import pandas as pd
from astropy.coordinates import SkyCoord, match_coordinates_sky
from astroquery.simbad import Simbad
from astroquery.vizier import Vizier

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

Vizier.TIMEOUT = 60
Simbad.TIMEOUT = 60

CACHE_SOURCE = "vizier"
DEFAULT_RADIUS_DEG = 0.1
DEFAULT_ROW_LIMIT = 1000
DEFAULT_CACHE_TTL = 86400  # 24h in seconds

CATALOGS = {
    "gaia": "I/355/gaiadr3",
    "2mass": "II/246/out",
    "sdss": "V/154/sdss16",
    "allwise": "II/328/allwise",
    "panstarrs": "II/349/ps1",
    "hipparcos": "I/239/hip_main",
    "apass": "II/336/apass9",
    "galex": "II/335/galex_ais",
    "rosat": "IX/10A/1rxs",
}

CATALOG_INFO: dict[str, dict[str, Any]] = {
    "gaia": {
        "name": "Gaia DR3",
        "description": "ESA Gaia - positions, parallaxes, proper motions, photometry",
        "bands": ["G", "BP", "RP"],
        "wavelength": "optical",
        "coverage": "all-sky",
    },
    "2mass": {
        "name": "2MASS",
        "description": "Two Micron All Sky Survey - near-infrared photometry",
        "bands": ["J", "H", "K"],
        "wavelength": "near-infrared (1.2-2.2 um)",
        "coverage": "all-sky",
    },
    "sdss": {
        "name": "SDSS DR16",
        "description": "Sloan Digital Sky Survey - optical photometry",
        "bands": ["u", "g", "r", "i", "z"],
        "wavelength": "optical",
        "coverage": "northern sky (14,555 sq deg)",
    },
    "allwise": {
        "name": "AllWISE",
        "description": "Wide-field Infrared Survey Explorer - mid-infrared",
        "bands": ["W1", "W2", "W3", "W4"],
        "wavelength": "mid-infrared (3.4-22 um)",
        "coverage": "all-sky",
    },
    "panstarrs": {
        "name": "Pan-STARRS DR1",
        "description": "Panoramic Survey Telescope - optical photometry",
        "bands": ["g", "r", "i", "z", "y"],
        "wavelength": "optical",
        "coverage": "dec > -30 deg",
    },
    "hipparcos": {
        "name": "Hipparcos",
        "description": "ESA Hipparcos - high precision astrometry for bright stars",
        "bands": ["Hp", "BT", "VT"],
        "wavelength": "optical",
        "coverage": "all-sky (bright stars)",
    },
    "apass": {
        "name": "APASS DR9",
        "description": "AAVSO Photometric All-Sky Survey",
        "bands": ["B", "V", "g", "r", "i"],
        "wavelength": "optical",
        "coverage": "all-sky",
    },
    "galex": {
        "name": "GALEX AIS",
        "description": "Galaxy Evolution Explorer - UV photometry",
        "bands": ["FUV", "NUV"],
        "wavelength": "ultraviolet",
        "coverage": "all-sky",
    },
    "rosat": {
        "name": "ROSAT",
        "description": "ROSAT All-Sky Survey - X-ray sources",
        "bands": ["X-ray"],
        "wavelength": "X-ray",
        "coverage": "all-sky",
    },
}


def get_available_catalogs() -> dict[str, dict[str, Any]]:
    """Return catalog metadata."""
    return CATALOG_INFO


class SimbadError(Exception):
    """SIMBAD API error (network, timeout, etc.)."""


class VizierSource:
    """Async VizieR catalog query service with Redis caching."""

    def __init__(
        self,
        cache: RedisCache,
        use_mock_data: bool = False,
    ) -> None:
        self._cache = cache
        self._use_mock_data = use_mock_data

    def _cache_key(self, catalog: str, ra: float, dec: float, radius: float, limit: int) -> str:
        return f"{catalog}:{ra}:{dec}:{radius}:{limit}"

    async def _cached_query(
        self,
        catalog: str,
        query_func: partial[pd.DataFrame],
        ra: float,
        dec: float,
        radius: float,
        limit: int,
    ) -> pd.DataFrame:
        """Execute a VizieR query with Redis caching and stale fallback."""
        key = self._cache_key(catalog, ra, dec, radius, limit)

        # Check cache
        cached = await self._cache.get(CACHE_SOURCE, key)
        if cached is not None:
            return pd.DataFrame(cached)

        # Mock data mode
        if self._use_mock_data:
            return _generate_mock_data(catalog, ra, dec, limit)

        # Query VizieR (astroquery is sync, run in thread)
        try:
            result = await self._query_vizier(query_func)

            if isinstance(result, pd.DataFrame) and not result.empty:
                await self._cache.set(
                    CACHE_SOURCE,
                    key,
                    result.to_dict(orient="records"),
                    ttl=DEFAULT_CACHE_TTL,
                )

            return result

        except Exception as e:
            logger.error(f"VizieR query failed for {catalog}: {e}")
            stale = await self._cache.get(CACHE_SOURCE, key, allow_stale=True)
            if stale is not None:
                logger.warning(f"Using stale cache for {catalog}")
                return pd.DataFrame(stale)
            from backend.core.exceptions import ServiceUnavailableError

            raise ServiceUnavailableError(
                f"VizieR temporarily unavailable for catalog '{catalog}'"
            ) from e

    async def _query_vizier(self, query_func: partial[pd.DataFrame]) -> pd.DataFrame:
        """Run a sync astroquery call in a thread."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, query_func)

    # -- Catalog query methods ------------------------------------------------

    async def query_gaia(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=[
                    "Source",
                    "RA_ICRS",
                    "DE_ICRS",
                    "Plx",
                    "e_Plx",
                    "pmRA",
                    "pmDE",
                    "Gmag",
                    "BPmag",
                    "RPmag",
                    "BP-RP",
                    "RV",
                    "Teff",
                    "logg",
                ],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["gaia"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            df = df.rename(
                columns={
                    "Source": "source_id",
                    "RA_ICRS": "ra",
                    "DE_ICRS": "dec",
                    "Plx": "parallax",
                    "e_Plx": "parallax_error",
                    "pmRA": "pmra",
                    "pmDE": "pmdec",
                    "Gmag": "phot_g_mean_mag",
                    "BPmag": "phot_bp_mean_mag",
                    "RPmag": "phot_rp_mean_mag",
                    "BP-RP": "bp_rp",
                    "RV": "radial_velocity",
                    "Teff": "teff_gspphot",
                    "logg": "logg_gspphot",
                }
            )
            df["catalog"] = "gaia"
            return df

        return await self._cached_query("gaia", partial(_impl), ra, dec, radius_deg, limit)

    async def query_2mass(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=[
                    "RAJ2000",
                    "DEJ2000",
                    "Jmag",
                    "e_Jmag",
                    "Hmag",
                    "e_Hmag",
                    "Kmag",
                    "e_Kmag",
                    "2MASS",
                ],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["2mass"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            df = df.rename(
                columns={
                    "RAJ2000": "ra",
                    "DEJ2000": "dec",
                    "Jmag": "j_mag",
                    "e_Jmag": "j_mag_err",
                    "Hmag": "h_mag",
                    "e_Hmag": "h_mag_err",
                    "Kmag": "k_mag",
                    "e_Kmag": "k_mag_err",
                    "2MASS": "tmass_id",
                }
            )
            df["catalog"] = "2mass"
            return df

        return await self._cached_query("2mass", partial(_impl), ra, dec, radius_deg, limit)

    async def query_sdss(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=[
                    "RA_ICRS",
                    "DE_ICRS",
                    "umag",
                    "gmag",
                    "rmag",
                    "imag",
                    "zmag",
                    "e_umag",
                    "e_gmag",
                    "e_rmag",
                    "e_imag",
                    "e_zmag",
                    "objID",
                ],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["sdss"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            df = df.rename(
                columns={
                    "RA_ICRS": "ra",
                    "DE_ICRS": "dec",
                    "umag": "sdss_u",
                    "gmag": "sdss_g",
                    "rmag": "sdss_r",
                    "imag": "sdss_i",
                    "zmag": "sdss_z",
                    "e_umag": "sdss_u_err",
                    "e_gmag": "sdss_g_err",
                    "e_rmag": "sdss_r_err",
                    "e_imag": "sdss_i_err",
                    "e_zmag": "sdss_z_err",
                    "objID": "sdss_id",
                }
            )
            df["catalog"] = "sdss"
            return df

        return await self._cached_query("sdss", partial(_impl), ra, dec, radius_deg, limit)

    async def query_allwise(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=[
                    "AllWISE",
                    "RAJ2000",
                    "DEJ2000",
                    "W1mag",
                    "e_W1mag",
                    "W2mag",
                    "e_W2mag",
                    "W3mag",
                    "e_W3mag",
                    "W4mag",
                    "e_W4mag",
                    "Jmag",
                    "Hmag",
                    "Kmag",
                ],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["allwise"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            df = df.rename(
                columns={
                    "AllWISE": "allwise_id",
                    "RAJ2000": "ra",
                    "DEJ2000": "dec",
                    "W1mag": "w1_mag",
                    "e_W1mag": "w1_mag_err",
                    "W2mag": "w2_mag",
                    "e_W2mag": "w2_mag_err",
                    "W3mag": "w3_mag",
                    "e_W3mag": "w3_mag_err",
                    "W4mag": "w4_mag",
                    "e_W4mag": "w4_mag_err",
                    "Jmag": "wise_j_mag",
                    "Hmag": "wise_h_mag",
                    "Kmag": "wise_k_mag",
                }
            )
            df["catalog"] = "allwise"
            return df

        return await self._cached_query("allwise", partial(_impl), ra, dec, radius_deg, limit)

    async def query_panstarrs(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=[
                    "objID",
                    "RAJ2000",
                    "DEJ2000",
                    "gmag",
                    "e_gmag",
                    "rmag",
                    "e_rmag",
                    "imag",
                    "e_imag",
                    "zmag",
                    "e_zmag",
                    "ymag",
                    "e_ymag",
                ],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["panstarrs"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            df = df.rename(
                columns={
                    "objID": "ps1_id",
                    "RAJ2000": "ra",
                    "DEJ2000": "dec",
                    "gmag": "ps_g",
                    "e_gmag": "ps_g_err",
                    "rmag": "ps_r",
                    "e_rmag": "ps_r_err",
                    "imag": "ps_i",
                    "e_imag": "ps_i_err",
                    "zmag": "ps_z",
                    "e_zmag": "ps_z_err",
                    "ymag": "ps_y",
                    "e_ymag": "ps_y_err",
                }
            )
            df["catalog"] = "panstarrs"
            return df

        return await self._cached_query("panstarrs", partial(_impl), ra, dec, radius_deg, limit)

    async def query_galex(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=["objID", "RAJ2000", "DEJ2000", "FUVmag", "e_FUVmag", "NUVmag", "e_NUVmag"],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["galex"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            df = df.rename(
                columns={
                    "objID": "galex_id",
                    "RAJ2000": "ra",
                    "DEJ2000": "dec",
                    "FUVmag": "fuv_mag",
                    "e_FUVmag": "fuv_mag_err",
                    "NUVmag": "nuv_mag",
                    "e_NUVmag": "nuv_mag_err",
                }
            )
            df["catalog"] = "galex"
            return df

        return await self._cached_query("galex", partial(_impl), ra, dec, radius_deg, limit)

    async def query_apass(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=[
                    "recno",
                    "RAJ2000",
                    "DEJ2000",
                    "Bmag",
                    "e_Bmag",
                    "Vmag",
                    "e_Vmag",
                    "g'mag",
                    "e_g'mag",
                    "r'mag",
                    "e_r'mag",
                    "i'mag",
                    "e_i'mag",
                ],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["apass"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            df = df.rename(
                columns={
                    "recno": "apass_id",
                    "RAJ2000": "ra",
                    "DEJ2000": "dec",
                    "Bmag": "apass_b",
                    "e_Bmag": "apass_b_err",
                    "Vmag": "apass_v",
                    "e_Vmag": "apass_v_err",
                    "g'mag": "apass_g",
                    "e_g'mag": "apass_g_err",
                    "r'mag": "apass_r",
                    "e_r'mag": "apass_r_err",
                    "i'mag": "apass_i",
                    "e_i'mag": "apass_i_err",
                }
            )
            df["catalog"] = "apass"
            return df

        return await self._cached_query("apass", partial(_impl), ra, dec, radius_deg, limit)

    async def query_hipparcos(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=[
                    "HIP",
                    "RAhms",
                    "DEdms",
                    "RArad",
                    "DErad",
                    "Vmag",
                    "Plx",
                    "e_Plx",
                    "pmRA",
                    "pmDE",
                    "B-V",
                    "SpType",
                ],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["hipparcos"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            if "RArad" in df.columns and "DErad" in df.columns:
                df["ra"] = np.degrees(df["RArad"])
                df["dec"] = np.degrees(df["DErad"])
            df = df.rename(
                columns={
                    "HIP": "hip_id",
                    "RAhms": "ra_hms",
                    "DEdms": "dec_dms",
                    "Vmag": "hip_vmag",
                    "Plx": "hip_parallax",
                    "e_Plx": "hip_parallax_err",
                    "pmRA": "hip_pmra",
                    "pmDE": "hip_pmdec",
                    "B-V": "hip_bv",
                    "SpType": "spectral_type",
                }
            )
            df["catalog"] = "hipparcos"
            return df

        return await self._cached_query("hipparcos", partial(_impl), ra, dec, radius_deg, limit)

    async def query_rosat(
        self,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(
                columns=["1RXS", "RAJ2000", "DEJ2000", "Count", "e_Count", "HR1", "HR2", "Extent"],
                row_limit=limit,
            )
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=CATALOGS["rosat"])
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            df = df.rename(
                columns={
                    "1RXS": "rosat_id",
                    "RAJ2000": "ra",
                    "DEJ2000": "dec",
                    "Count": "xray_count",
                    "e_Count": "xray_count_err",
                    "HR1": "hardness_ratio1",
                    "HR2": "hardness_ratio2",
                    "Extent": "extent",
                }
            )
            df["catalog"] = "rosat"
            return df

        return await self._cached_query("rosat", partial(_impl), ra, dec, radius_deg, limit)

    # -- Routing / multi-catalog -----------------------------------------------

    async def query_catalog(
        self,
        catalog_name: str,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        query_funcs = {
            "gaia": self.query_gaia,
            "2mass": self.query_2mass,
            "sdss": self.query_sdss,
            "allwise": self.query_allwise,
            "panstarrs": self.query_panstarrs,
            "galex": self.query_galex,
            "apass": self.query_apass,
            "hipparcos": self.query_hipparcos,
            "rosat": self.query_rosat,
        }
        func = query_funcs.get(catalog_name.lower())
        if func is None:
            return pd.DataFrame()
        return await func(ra, dec, radius_deg, limit)

    async def query_multiple_catalogs(
        self,
        catalogs: list[str],
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> dict[str, pd.DataFrame]:
        results = {}
        for cat in catalogs:
            df = await self.query_catalog(cat, ra, dec, radius_deg, limit)
            if not df.empty:
                results[cat] = df
        return results

    # -- SIMBAD ----------------------------------------------------------------

    async def resolve_object_name(self, name: str) -> dict[str, Any] | None:
        """Resolve an object name to RA/Dec via SIMBAD."""
        loop = asyncio.get_running_loop()
        try:
            result = await loop.run_in_executor(None, Simbad.query_object, name)
            if result is not None and len(result) > 0:
                if "ra" not in result.columns or "dec" not in result.columns:
                    return None
                return {"ra": float(result["ra"][0]), "dec": float(result["dec"][0]), "name": name}
            return None
        except (ConnectionError, TimeoutError) as e:
            raise SimbadError(f"SIMBAD service unavailable: {e}") from e
        except Exception as e:
            error_msg = str(e).lower()
            if "connection" in error_msg or "timeout" in error_msg or "refused" in error_msg:
                raise SimbadError(f"SIMBAD service unavailable: {e}") from e
            return None


# -- Crossmatch (sync, CPU-bound) --------------------------------------------


def crossmatch_catalogs(
    df1: pd.DataFrame,
    df2: pd.DataFrame,
    max_sep_arcsec: float = 2.0,
    ra1: str = "ra",
    dec1: str = "dec",
    ra2: str = "ra",
    dec2: str = "dec",
    suffix: str = "_2",
) -> pd.DataFrame:
    """Cross-match two catalogs by sky position."""
    if df1.empty or df2.empty:
        return df1

    valid1 = df1[df1[ra1].notna() & df1[dec1].notna()].copy()
    valid2 = df2[df2[ra2].notna() & df2[dec2].notna()].copy()

    if valid1.empty or valid2.empty:
        return df1

    valid1 = valid1.reset_index(drop=True)
    valid2 = valid2.reset_index(drop=True)

    coords1 = SkyCoord(ra=valid1[ra1].values * u.deg, dec=valid1[dec1].values * u.deg)
    coords2 = SkyCoord(ra=valid2[ra2].values * u.deg, dec=valid2[dec2].values * u.deg)

    try:
        idx, sep, _ = match_coordinates_sky(coords1, coords2)
    except ModuleNotFoundError:
        raise RuntimeError(
            "scipy is required for coordinate crossmatching. Install it with: pip install scipy"
        ) from None

    result = valid1.copy()
    result["xmatch_idx"] = idx
    result["xmatch_dist_arcsec"] = sep.arcsec

    valid_match = sep.arcsec < max_sep_arcsec

    for col in valid2.columns:
        new_col = col + suffix if col in [ra2, dec2] or col in result.columns else col
        matched_vals = valid2.iloc[idx[valid_match]][col].values
        is_string_col = pd.api.types.is_string_dtype(valid2[col])
        if is_string_col:
            result[new_col] = None
            matched_vals = np.asarray(matched_vals, dtype=object)
        else:
            result[new_col] = np.nan
        result.loc[valid_match, new_col] = matched_vals

    result.loc[~valid_match, "xmatch_dist_arcsec"] = np.nan
    result = result.drop(columns=["xmatch_idx"])
    return result


# -- Mock data fallback -------------------------------------------------------


def _generate_mock_data(catalog: str, ra: float, dec: float, limit: int) -> pd.DataFrame:
    """Generate minimal mock data when VizieR is unavailable."""
    rng = np.random.default_rng(seed=42)
    n = min(limit, 10)
    return pd.DataFrame(
        {
            "ra": ra + rng.normal(0, 0.01, n),
            "dec": dec + rng.normal(0, 0.01, n),
            "catalog": catalog,
        }
    )
