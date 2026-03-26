"""VizieR astronomical catalog queries with async Redis caching.

Ported from App-RefactorV3/src/services/data_sources/vizier.py.
Key changes: async, RedisCache injection, no threading locks.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from functools import partial
from typing import TYPE_CHECKING, Any

import astropy.units as u
import numpy as np
import pandas as pd
from astropy.coordinates import SkyCoord, match_coordinates_sky
from astroquery.simbad import Simbad
from astroquery.vizier import Vizier

from backend.core.exceptions import ServiceUnavailableError
from backend.shared.data_sources.vizier_catalogs import (
    CATALOG_CONFIGS,
    CATALOG_INFO,
    CATALOGS,
)

if TYPE_CHECKING:
    from backend.shared.cache import RedisCache

logger = logging.getLogger(__name__)

Vizier.TIMEOUT = 60
Simbad.TIMEOUT = 60

CACHE_SOURCE = "vizier"
CACHE_SOURCE_SIMBAD = "simbad"
DEFAULT_RADIUS_DEG = 0.1
DEFAULT_ROW_LIMIT = 1000
DEFAULT_CACHE_TTL = 86400  # 24h in seconds


def _catalog_config_hash(catalog: str) -> str:
    """Short hash of a catalog's config for cache key versioning."""
    config = CATALOG_CONFIGS.get(catalog, {})
    raw = json.dumps(config, sort_keys=True, default=str).encode()
    return hashlib.md5(raw).hexdigest()[:8]


_CATALOG_CONFIG_HASHES: dict[str, str] = {k: _catalog_config_hash(k) for k in CATALOG_CONFIGS}


class SimbadError(ServiceUnavailableError):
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
        ver = _CATALOG_CONFIG_HASHES.get(catalog, "")
        return f"{catalog}:{ra}:{dec}:{radius}:{limit}:{ver}"

    # -- Caching ---------------------------------------------------------------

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

        cached = await self._cache.get(CACHE_SOURCE, key)
        if cached is not None:
            return pd.DataFrame(cached)

        if self._use_mock_data:
            return _generate_mock_data(catalog, ra, dec, limit)

        return await self._execute_and_cache(catalog, key, query_func)

    async def _execute_and_cache(
        self,
        catalog: str,
        key: str,
        query_func: partial[pd.DataFrame],
    ) -> pd.DataFrame:
        """Run the VizieR query, cache on success, fall back to stale on error."""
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
            logger.error("action=vizier_query catalog=%s error=%s", catalog, e)
            stale = await self._cache.get(CACHE_SOURCE, key, allow_stale=True)
            if stale is not None:
                logger.warning("action=vizier_stale_fallback catalog=%s", catalog)
                return pd.DataFrame(stale)
            raise ServiceUnavailableError(
                f"VizieR temporarily unavailable for catalog '{catalog}'"
            ) from e

    async def _query_vizier(self, query_func: partial[pd.DataFrame]) -> pd.DataFrame:
        """Run a sync astroquery call in a thread."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, query_func)

    # -- Catalog query methods ------------------------------------------------

    def _build_catalog_query(
        self,
        catalog_key: str,
        ra: float,
        dec: float,
        radius_deg: float,
        limit: int,
    ) -> partial[pd.DataFrame]:
        """Build a sync query function for the given catalog configuration."""
        config = CATALOG_CONFIGS[catalog_key]
        columns = config["columns"]
        rename_map = config["rename"]
        post_fn = config.get("post_process")
        vizier_catalog = CATALOGS[catalog_key]

        def _impl() -> pd.DataFrame:
            coord = SkyCoord(ra=ra, dec=dec, unit=(u.deg, u.deg), frame="icrs")
            v = Vizier(columns=columns, row_limit=limit)
            result = v.query_region(coord, radius=radius_deg * u.deg, catalog=vizier_catalog)
            if not result:
                return pd.DataFrame()
            df = result[0].to_pandas()
            if post_fn:
                df = post_fn(df)
            df = df.rename(columns=rename_map)
            df["catalog"] = catalog_key
            return df

        return partial(_impl)

    async def _query_single_catalog(
        self,
        catalog_key: str,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        """Query a single catalog using the shared configuration."""
        query_func = self._build_catalog_query(catalog_key, ra, dec, radius_deg, limit)
        return await self._cached_query(catalog_key, query_func, ra, dec, radius_deg, limit)

    # -- Routing / multi-catalog -----------------------------------------------

    async def query_catalog(
        self,
        catalog_name: str,
        ra: float,
        dec: float,
        radius_deg: float = DEFAULT_RADIUS_DEG,
        limit: int = DEFAULT_ROW_LIMIT,
    ) -> pd.DataFrame:
        key = catalog_name.lower()
        if key not in CATALOGS:
            return pd.DataFrame()
        return await self._query_single_catalog(key, ra, dec, radius_deg, limit)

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
        """Resolve an object name to RA/Dec via SIMBAD (cached, TTL 24h)."""
        cache_key = f"resolve:{name.strip().lower()}"

        async def _fetch() -> dict[str, Any] | None:
            loop = asyncio.get_running_loop()
            try:
                result = await loop.run_in_executor(None, Simbad.query_object, name)
                if result is not None and len(result) > 0:
                    if "ra" not in result.columns or "dec" not in result.columns:
                        return None
                    return {
                        "ra": float(result["ra"][0]),
                        "dec": float(result["dec"][0]),
                        "name": name,
                    }
                return None
            except (ConnectionError, TimeoutError) as e:
                raise SimbadError(f"SIMBAD service unavailable: {e}") from e
            except Exception as e:
                error_msg = str(e).lower()
                if "connection" in error_msg or "timeout" in error_msg or "refused" in error_msg:
                    raise SimbadError(f"SIMBAD service unavailable: {e}") from e
                return None

        result: dict[str, Any] | None = await self._cache.get_or_set(
            CACHE_SOURCE_SIMBAD,
            cache_key,
            _fetch,
            ttl=DEFAULT_CACHE_TTL,
            allow_stale=True,
        )
        return result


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
    catalog_prefix: str | None = None,
    keep_columns: list[str] | None = None,
) -> pd.DataFrame:
    """Cross-match two catalogs by sky position.

    When ``catalog_prefix`` is provided, colliding columns are suffixed with
    ``_{catalog_prefix}`` instead of the generic ``suffix``, and the distance
    column becomes ``xmatch_dist_{catalog_prefix}_arcsec``.  This avoids
    column collisions when chaining multiple crossmatches.

    When ``catalog_prefix`` is ``None`` (default), the legacy ``suffix``
    behaviour is preserved for backward compatibility.

    When ``keep_columns`` is provided, only columns from ``df2`` that appear
    in the list are added to the result.  Collision columns (ra, dec, catalog)
    not in the list are naturally skipped.  Distance columns
    (``xmatch_dist_*_arcsec``) are added before this loop and are unaffected.
    Pass ``None`` (default) to keep all columns from ``df2``.
    """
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
        raise ServiceUnavailableError(
            "scipy is required for coordinate crossmatching. Install it with: pip install scipy"
        ) from None

    dist_col = f"xmatch_dist_{catalog_prefix}_arcsec" if catalog_prefix else "xmatch_dist_arcsec"

    result = valid1.copy()
    result["xmatch_idx"] = idx
    result[dist_col] = sep.arcsec

    valid_match = sep.arcsec < max_sep_arcsec

    for col in valid2.columns:
        if keep_columns is not None and col not in keep_columns:
            continue

        if catalog_prefix is not None:
            # Prefix mode: collision columns get _{catalog_prefix} suffix,
            # unique columns keep their original name.
            collision_cols = {ra2, dec2, "catalog"}
            if col in collision_cols or col in result.columns:
                new_col = f"{col}_{catalog_prefix}"
            else:
                new_col = col
        else:
            # Legacy mode: ra/dec coords and existing columns get generic suffix.
            new_col = col + suffix if col in [ra2, dec2] or col in result.columns else col

        matched_vals = valid2.iloc[idx[valid_match]][col].values
        is_string_col = pd.api.types.is_string_dtype(valid2[col])
        result[new_col] = None if is_string_col else np.nan
        if is_string_col:
            matched_vals = np.asarray(matched_vals, dtype=object)
        result.loc[valid_match, new_col] = matched_vals

    result.loc[~valid_match, dist_col] = np.nan

    # GH-424: Always produce canonical "xmatch_dist_arcsec" so downstream
    # consumers (e.g. detect_astrometric_anomalies) find it regardless of
    # catalog_prefix.
    if catalog_prefix:
        canonical = "xmatch_dist_arcsec"
        if canonical in result.columns:
            # Chained crossmatch: keep element-wise minimum distance.
            result[canonical] = result[[canonical, dist_col]].min(axis=1)
        else:
            result[canonical] = result[dist_col].copy()

    result = result.drop(columns=["xmatch_idx"])
    return result


# -- Mock data fallback -------------------------------------------------------


def _generate_mock_data(catalog: str, ra: float, dec: float, limit: int) -> pd.DataFrame:
    """Generate mock data matching the real catalog schema.

    Uses CATALOG_INFO column metadata to produce a DataFrame with the correct
    columns and dtypes for each known catalog.  Falls back to minimal
    ``ra``/``dec``/``catalog`` for unknown catalogs.
    """
    rng = np.random.default_rng(seed=42)
    n = min(limit, 10)

    info = CATALOG_INFO.get(catalog)
    if info is None or not info.columns:
        return pd.DataFrame(
            {
                "ra": ra + rng.normal(0, 0.01, n),
                "dec": dec + rng.normal(0, 0.01, n),
                "catalog": catalog,
            }
        )

    data: dict[str, Any] = {}
    for col_name, meta in info.columns.items():
        if col_name == "ra":
            data[col_name] = ra + rng.normal(0, 0.01, n)
        elif col_name == "dec":
            data[col_name] = dec + rng.normal(0, 0.01, n)
        elif meta.dtype == "str":
            data[col_name] = [f"{catalog}_{col_name}_{i}" for i in range(n)]
        else:
            data[col_name] = rng.uniform(0.1, 20.0, n)
    data["catalog"] = catalog
    return pd.DataFrame(data)
