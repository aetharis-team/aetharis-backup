"""VizieR catalog configurations and metadata.

Extracted from vizier.py to separate declarative catalog data
from query/caching behavior.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    import pandas as pd


class ColumnMeta(BaseModel):
    """IVOA-compliant metadata for a single catalog column."""

    ucd: str = Field(
        description="IVOA Unified Content Descriptor identifying the physical quantity of the column"
    )
    unit: str = Field(
        description="Physical unit of the column values (VOUnit-compliant string, empty string if dimensionless)"
    )
    description: str = Field(description="Human-readable description of the column content")
    dtype: str = Field(description="Data type of the column values (e.g. 'float', 'str', 'int')")


class CatalogInfoSchema(BaseModel):
    """Metadata for a single astronomical catalog."""

    name: str = Field(description="Human-readable catalog name (e.g. 'Gaia DR3', '2MASS')")
    description: str = Field(
        description="Short description of the catalog's content, survey type and scientific scope"
    )
    bands: list[str] = Field(
        description="List of photometric bands available in this catalog (e.g. ['G', 'BP', 'RP'])"
    )
    wavelength: str = Field(
        description="Wavelength regime covered by the catalog (e.g. 'optical', 'near-infrared')"
    )
    coverage: str = Field(
        description="Sky coverage of the catalog (e.g. 'all-sky', 'dec > -30 deg')"
    )
    columns: dict[str, ColumnMeta] = Field(
        default_factory=dict,
        description="IVOA-compliant column metadata keyed by column name as returned by the VizieR query",
    )


# -- Catalog identifiers (key -> VizieR catalog ID) ---------------------------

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

# -- Catalog metadata (for UI / documentation) --------------------------------

CATALOG_INFO: dict[str, CatalogInfoSchema] = {
    "gaia": CatalogInfoSchema(
        name="Gaia DR3",
        description="ESA Gaia - positions, parallaxes, proper motions, photometry",
        bands=["G", "BP", "RP"],
        wavelength="optical",
        coverage="all-sky",
        columns={
            "source_id": ColumnMeta(
                ucd="meta.id;meta.main",
                unit="",
                description="Unique source identifier",
                dtype="str",
            ),
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (ICRS, epoch 2016.0)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (ICRS, epoch 2016.0)",
                dtype="float",
            ),
            "parallax": ColumnMeta(
                ucd="pos.parallax.trig",
                unit="mas",
                description="Trigonometric parallax",
                dtype="float",
            ),
            "parallax_error": ColumnMeta(
                ucd="stat.error;pos.parallax.trig",
                unit="mas",
                description="Standard error of parallax",
                dtype="float",
            ),
            "pmra": ColumnMeta(
                ucd="pos.pm;pos.eq.ra",
                unit="mas/yr",
                description="Proper motion in RA direction",
                dtype="float",
            ),
            "pmdec": ColumnMeta(
                ucd="pos.pm;pos.eq.dec",
                unit="mas/yr",
                description="Proper motion in Dec direction",
                dtype="float",
            ),
            "pmra_error": ColumnMeta(
                ucd="stat.error;pos.pm;pos.eq.ra",
                unit="mas/yr",
                description="Standard error of pmra",
                dtype="float",
            ),
            "pmdec_error": ColumnMeta(
                ucd="stat.error;pos.pm;pos.eq.dec",
                unit="mas/yr",
                description="Standard error of pmdec",
                dtype="float",
            ),
            "phot_g_mean_mag": ColumnMeta(
                ucd="phot.mag;em.opt",
                unit="mag",
                description="G-band mean magnitude",
                dtype="float",
            ),
            "phot_bp_mean_mag": ColumnMeta(
                ucd="phot.mag;em.opt.B",
                unit="mag",
                description="BP-band mean magnitude",
                dtype="float",
            ),
            "phot_rp_mean_mag": ColumnMeta(
                ucd="phot.mag;em.opt.R",
                unit="mag",
                description="RP-band mean magnitude",
                dtype="float",
            ),
            "bp_rp": ColumnMeta(
                ucd="phot.color", unit="mag", description="BP-RP colour index", dtype="float"
            ),
            "radial_velocity": ColumnMeta(
                ucd="spect.dopplerVeloc.opt",
                unit="km/s",
                description="Spectroscopic radial velocity",
                dtype="float",
            ),
            "teff_gspphot": ColumnMeta(
                ucd="phys.temperature.effective",
                unit="K",
                description="Effective temperature from GSP-Phot",
                dtype="float",
            ),
            "logg_gspphot": ColumnMeta(
                ucd="phys.gravity",
                unit="log(cm/s2)",
                description="Surface gravity from GSP-Phot",
                dtype="float",
            ),
        },
    ),
    "2mass": CatalogInfoSchema(
        name="2MASS",
        description="Two Micron All Sky Survey - near-infrared photometry",
        bands=["J", "H", "K"],
        wavelength="near-infrared (1.2-2.2 um)",
        coverage="all-sky",
        columns={
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (J2000)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (J2000)",
                dtype="float",
            ),
            "j_mag": ColumnMeta(
                ucd="phot.mag;em.IR.J", unit="mag", description="J-band magnitude", dtype="float"
            ),
            "j_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.IR.J",
                unit="mag",
                description="J-band magnitude uncertainty",
                dtype="float",
            ),
            "h_mag": ColumnMeta(
                ucd="phot.mag;em.IR.H", unit="mag", description="H-band magnitude", dtype="float"
            ),
            "h_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.IR.H",
                unit="mag",
                description="H-band magnitude uncertainty",
                dtype="float",
            ),
            "k_mag": ColumnMeta(
                ucd="phot.mag;em.IR.K", unit="mag", description="K-band magnitude", dtype="float"
            ),
            "k_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.IR.K",
                unit="mag",
                description="K-band magnitude uncertainty",
                dtype="float",
            ),
            "tmass_id": ColumnMeta(
                ucd="meta.id", unit="", description="2MASS source designation", dtype="str"
            ),
        },
    ),
    "sdss": CatalogInfoSchema(
        name="SDSS DR16",
        description="Sloan Digital Sky Survey - optical photometry",
        bands=["u", "g", "r", "i", "z"],
        wavelength="optical",
        coverage="northern sky (14,555 sq deg)",
        columns={
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (ICRS)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (ICRS)",
                dtype="float",
            ),
            "sdss_u": ColumnMeta(
                ucd="phot.mag;em.opt.U",
                unit="mag",
                description="u-band PSF magnitude",
                dtype="float",
            ),
            "sdss_g": ColumnMeta(
                ucd="phot.mag;em.opt.B",
                unit="mag",
                description="g-band PSF magnitude",
                dtype="float",
            ),
            "sdss_r": ColumnMeta(
                ucd="phot.mag;em.opt.R",
                unit="mag",
                description="r-band PSF magnitude",
                dtype="float",
            ),
            "sdss_i": ColumnMeta(
                ucd="phot.mag;em.opt.I",
                unit="mag",
                description="i-band PSF magnitude",
                dtype="float",
            ),
            "sdss_z": ColumnMeta(
                ucd="phot.mag;em.opt",
                unit="mag",
                description="z-band PSF magnitude",
                dtype="float",
            ),
            "sdss_u_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.U",
                unit="mag",
                description="u-band magnitude uncertainty",
                dtype="float",
            ),
            "sdss_g_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.B",
                unit="mag",
                description="g-band magnitude uncertainty",
                dtype="float",
            ),
            "sdss_r_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.R",
                unit="mag",
                description="r-band magnitude uncertainty",
                dtype="float",
            ),
            "sdss_i_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.I",
                unit="mag",
                description="i-band magnitude uncertainty",
                dtype="float",
            ),
            "sdss_z_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt",
                unit="mag",
                description="z-band magnitude uncertainty",
                dtype="float",
            ),
            "sdss_id": ColumnMeta(
                ucd="meta.id", unit="", description="SDSS object identifier", dtype="str"
            ),
        },
    ),
    "allwise": CatalogInfoSchema(
        name="AllWISE",
        description="Wide-field Infrared Survey Explorer - mid-infrared",
        bands=["W1", "W2", "W3", "W4"],
        wavelength="mid-infrared (3.4-22 um)",
        coverage="all-sky",
        columns={
            "allwise_id": ColumnMeta(
                ucd="meta.id;meta.main",
                unit="",
                description="AllWISE source designation",
                dtype="str",
            ),
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (J2000)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (J2000)",
                dtype="float",
            ),
            "w1_mag": ColumnMeta(
                ucd="phot.mag;em.IR.3-4um",
                unit="mag",
                description="W1 magnitude (3.4 um)",
                dtype="float",
            ),
            "w1_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.IR.3-4um",
                unit="mag",
                description="W1 magnitude uncertainty",
                dtype="float",
            ),
            "w2_mag": ColumnMeta(
                ucd="phot.mag;em.IR.4-8um",
                unit="mag",
                description="W2 magnitude (4.6 um)",
                dtype="float",
            ),
            "w2_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.IR.4-8um",
                unit="mag",
                description="W2 magnitude uncertainty",
                dtype="float",
            ),
            "w3_mag": ColumnMeta(
                ucd="phot.mag;em.IR.8-15um",
                unit="mag",
                description="W3 magnitude (12 um)",
                dtype="float",
            ),
            "w3_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.IR.8-15um",
                unit="mag",
                description="W3 magnitude uncertainty",
                dtype="float",
            ),
            "w4_mag": ColumnMeta(
                ucd="phot.mag;em.IR.15-30um",
                unit="mag",
                description="W4 magnitude (22 um)",
                dtype="float",
            ),
            "w4_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.IR.15-30um",
                unit="mag",
                description="W4 magnitude uncertainty",
                dtype="float",
            ),
            "wise_j_mag": ColumnMeta(
                ucd="phot.mag;em.IR.J",
                unit="mag",
                description="J-band magnitude (from 2MASS)",
                dtype="float",
            ),
            "wise_h_mag": ColumnMeta(
                ucd="phot.mag;em.IR.H",
                unit="mag",
                description="H-band magnitude (from 2MASS)",
                dtype="float",
            ),
            "wise_k_mag": ColumnMeta(
                ucd="phot.mag;em.IR.K",
                unit="mag",
                description="K-band magnitude (from 2MASS)",
                dtype="float",
            ),
        },
    ),
    "panstarrs": CatalogInfoSchema(
        name="Pan-STARRS DR1",
        description="Panoramic Survey Telescope - optical photometry",
        bands=["g", "r", "i", "z", "y"],
        wavelength="optical",
        coverage="dec > -30 deg",
        columns={
            "ps1_id": ColumnMeta(
                ucd="meta.id;meta.main",
                unit="",
                description="Pan-STARRS object identifier",
                dtype="str",
            ),
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (J2000)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (J2000)",
                dtype="float",
            ),
            "ps_g": ColumnMeta(
                ucd="phot.mag;em.opt.B",
                unit="mag",
                description="g-band PSF magnitude",
                dtype="float",
            ),
            "ps_g_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.B",
                unit="mag",
                description="g-band magnitude uncertainty",
                dtype="float",
            ),
            "ps_r": ColumnMeta(
                ucd="phot.mag;em.opt.R",
                unit="mag",
                description="r-band PSF magnitude",
                dtype="float",
            ),
            "ps_r_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.R",
                unit="mag",
                description="r-band magnitude uncertainty",
                dtype="float",
            ),
            "ps_i": ColumnMeta(
                ucd="phot.mag;em.opt.I",
                unit="mag",
                description="i-band PSF magnitude",
                dtype="float",
            ),
            "ps_i_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.I",
                unit="mag",
                description="i-band magnitude uncertainty",
                dtype="float",
            ),
            "ps_z": ColumnMeta(
                ucd="phot.mag;em.opt",
                unit="mag",
                description="z-band PSF magnitude",
                dtype="float",
            ),
            "ps_z_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt",
                unit="mag",
                description="z-band magnitude uncertainty",
                dtype="float",
            ),
            "ps_y": ColumnMeta(
                ucd="phot.mag;em.opt.I",
                unit="mag",
                description="y-band PSF magnitude",
                dtype="float",
            ),
            "ps_y_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.I",
                unit="mag",
                description="y-band magnitude uncertainty",
                dtype="float",
            ),
        },
    ),
    "hipparcos": CatalogInfoSchema(
        name="Hipparcos",
        description="ESA Hipparcos - high precision astrometry for bright stars",
        bands=["Hp", "BT", "VT"],
        wavelength="optical",
        coverage="all-sky (bright stars)",
        columns={
            "hip_id": ColumnMeta(
                ucd="meta.id;meta.main", unit="", description="Hipparcos identifier", dtype="str"
            ),
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (derived)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (derived)",
                dtype="float",
            ),
            "hip_vmag": ColumnMeta(
                ucd="phot.mag;em.opt.V",
                unit="mag",
                description="Johnson V magnitude",
                dtype="float",
            ),
            "hip_parallax": ColumnMeta(
                ucd="pos.parallax.trig",
                unit="mas",
                description="Trigonometric parallax",
                dtype="float",
            ),
            "hip_parallax_err": ColumnMeta(
                ucd="stat.error;pos.parallax.trig",
                unit="mas",
                description="Parallax standard error",
                dtype="float",
            ),
            "hip_pmra": ColumnMeta(
                ucd="pos.pm;pos.eq.ra",
                unit="mas/yr",
                description="Proper motion in RA",
                dtype="float",
            ),
            "hip_pmdec": ColumnMeta(
                ucd="pos.pm;pos.eq.dec",
                unit="mas/yr",
                description="Proper motion in Dec",
                dtype="float",
            ),
            "hip_bv": ColumnMeta(
                ucd="phot.color;em.opt.B;em.opt.V",
                unit="mag",
                description="B-V colour index",
                dtype="float",
            ),
            "spectral_type": ColumnMeta(
                ucd="src.spType", unit="", description="MK spectral type", dtype="str"
            ),
        },
    ),
    "apass": CatalogInfoSchema(
        name="APASS DR9",
        description="AAVSO Photometric All-Sky Survey",
        bands=["B", "V", "g", "r", "i"],
        wavelength="optical",
        coverage="all-sky",
        columns={
            "apass_id": ColumnMeta(
                ucd="meta.id;meta.main", unit="", description="APASS record number", dtype="str"
            ),
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (J2000)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (J2000)",
                dtype="float",
            ),
            "apass_b": ColumnMeta(
                ucd="phot.mag;em.opt.B",
                unit="mag",
                description="Johnson B magnitude",
                dtype="float",
            ),
            "apass_b_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.B",
                unit="mag",
                description="B magnitude uncertainty",
                dtype="float",
            ),
            "apass_v": ColumnMeta(
                ucd="phot.mag;em.opt.V",
                unit="mag",
                description="Johnson V magnitude",
                dtype="float",
            ),
            "apass_v_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.V",
                unit="mag",
                description="V magnitude uncertainty",
                dtype="float",
            ),
            "apass_g": ColumnMeta(
                ucd="phot.mag;em.opt.B", unit="mag", description="Sloan g' magnitude", dtype="float"
            ),
            "apass_g_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.B",
                unit="mag",
                description="g' magnitude uncertainty",
                dtype="float",
            ),
            "apass_r": ColumnMeta(
                ucd="phot.mag;em.opt.R", unit="mag", description="Sloan r' magnitude", dtype="float"
            ),
            "apass_r_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.R",
                unit="mag",
                description="r' magnitude uncertainty",
                dtype="float",
            ),
            "apass_i": ColumnMeta(
                ucd="phot.mag;em.opt.I", unit="mag", description="Sloan i' magnitude", dtype="float"
            ),
            "apass_i_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.opt.I",
                unit="mag",
                description="i' magnitude uncertainty",
                dtype="float",
            ),
        },
    ),
    "galex": CatalogInfoSchema(
        name="GALEX AIS",
        description="Galaxy Evolution Explorer - UV photometry",
        bands=["FUV", "NUV"],
        wavelength="ultraviolet",
        coverage="all-sky",
        columns={
            "galex_id": ColumnMeta(
                ucd="meta.id;meta.main", unit="", description="GALEX object identifier", dtype="str"
            ),
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (J2000)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (J2000)",
                dtype="float",
            ),
            "fuv_mag": ColumnMeta(
                ucd="phot.mag;em.UV.FUV",
                unit="mag",
                description="FUV-band magnitude",
                dtype="float",
            ),
            "fuv_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.UV.FUV",
                unit="mag",
                description="FUV magnitude uncertainty",
                dtype="float",
            ),
            "nuv_mag": ColumnMeta(
                ucd="phot.mag;em.UV.NUV",
                unit="mag",
                description="NUV-band magnitude",
                dtype="float",
            ),
            "nuv_mag_err": ColumnMeta(
                ucd="stat.error;phot.mag;em.UV.NUV",
                unit="mag",
                description="NUV magnitude uncertainty",
                dtype="float",
            ),
        },
    ),
    "rosat": CatalogInfoSchema(
        name="ROSAT",
        description="ROSAT All-Sky Survey - X-ray sources",
        bands=["X-ray"],
        wavelength="X-ray",
        coverage="all-sky",
        columns={
            "rosat_id": ColumnMeta(
                ucd="meta.id;meta.main", unit="", description="ROSAT source name", dtype="str"
            ),
            "ra": ColumnMeta(
                ucd="pos.eq.ra;meta.main",
                unit="deg",
                description="Right ascension (J2000)",
                dtype="float",
            ),
            "dec": ColumnMeta(
                ucd="pos.eq.dec;meta.main",
                unit="deg",
                description="Declination (J2000)",
                dtype="float",
            ),
            "xray_count": ColumnMeta(
                ucd="phot.count;em.X-ray", unit="ct/s", description="Count rate", dtype="float"
            ),
            "xray_count_err": ColumnMeta(
                ucd="stat.error;phot.count;em.X-ray",
                unit="ct/s",
                description="Count rate uncertainty",
                dtype="float",
            ),
            "hardness_ratio1": ColumnMeta(
                ucd="phot.flux.density;arith.ratio",
                unit="",
                description="Hardness ratio 1",
                dtype="float",
            ),
            "hardness_ratio2": ColumnMeta(
                ucd="phot.flux.density;arith.ratio",
                unit="",
                description="Hardness ratio 2",
                dtype="float",
            ),
            "extent": ColumnMeta(
                ucd="phys.angSize", unit="arcsec", description="Source extent", dtype="float"
            ),
        },
    ),
}


def get_available_catalogs() -> dict[str, CatalogInfoSchema]:
    """Return catalog metadata."""
    return CATALOG_INFO


# -- Post-processing functions ------------------------------------------------


def post_process_hipparcos(df: pd.DataFrame) -> pd.DataFrame:
    """Derive ra/dec (degrees) from Hipparcos coordinate columns.

    VizieR returns RAICRS/DEICRS (degrees) or RAhms/DEdms
    (sexagesimal strings).  We handle both cases so the downstream
    crossmatch always finds ``ra`` and ``dec`` columns.
    """
    if "RAICRS" in df.columns and "DEICRS" in df.columns:
        df["ra"] = df["RAICRS"]
        df["dec"] = df["DEICRS"]
        df = df.drop(columns=["RAICRS", "DEICRS"])
    elif "RAhms" in df.columns and "DEdms" in df.columns:
        import astropy.units as u
        from astropy.coordinates import SkyCoord

        coords = SkyCoord(
            df["RAhms"].values,
            df["DEdms"].values,
            unit=(u.hourangle, u.deg),
        )
        df["ra"] = coords.ra.deg
        df["dec"] = coords.dec.deg
    return df


# -- Per-catalog query configuration ------------------------------------------

CATALOG_CONFIGS: dict[str, dict[str, Any]] = {
    "gaia": {
        "columns": [
            "Source",
            "RA_ICRS",
            "DE_ICRS",
            "Plx",
            "e_Plx",
            "pmRA",
            "pmDE",
            "e_pmRA",
            "e_pmDE",
            "Gmag",
            "BPmag",
            "RPmag",
            "BP-RP",
            "RV",
            "Teff",
            "logg",
        ],
        "rename": {
            "Source": "source_id",
            "RA_ICRS": "ra",
            "DE_ICRS": "dec",
            "Plx": "parallax",
            "e_Plx": "parallax_error",
            "pmRA": "pmra",
            "pmDE": "pmdec",
            "e_pmRA": "pmra_error",
            "e_pmDE": "pmdec_error",
            "Gmag": "phot_g_mean_mag",
            "BPmag": "phot_bp_mean_mag",
            "RPmag": "phot_rp_mean_mag",
            "BP-RP": "bp_rp",
            "RV": "radial_velocity",
            "Teff": "teff_gspphot",
            "logg": "logg_gspphot",
        },
    },
    "2mass": {
        "columns": [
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
        "rename": {
            "RAJ2000": "ra",
            "DEJ2000": "dec",
            "Jmag": "j_mag",
            "e_Jmag": "j_mag_err",
            "Hmag": "h_mag",
            "e_Hmag": "h_mag_err",
            "Kmag": "k_mag",
            "e_Kmag": "k_mag_err",
            "2MASS": "tmass_id",
        },
        "crossmatch_columns": [
            "tmass_id",
            "j_mag",
            "j_mag_err",
            "h_mag",
            "h_mag_err",
            "k_mag",
            "k_mag_err",
        ],
    },
    "sdss": {
        "columns": [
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
        "rename": {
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
        },
        "crossmatch_columns": [
            "sdss_id",
            "sdss_u",
            "sdss_u_err",
            "sdss_g",
            "sdss_g_err",
            "sdss_r",
            "sdss_r_err",
            "sdss_i",
            "sdss_i_err",
            "sdss_z",
            "sdss_z_err",
        ],
    },
    "allwise": {
        "columns": [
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
        "rename": {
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
        },
        "crossmatch_columns": [
            "allwise_id",
            "w1_mag",
            "w1_mag_err",
            "w2_mag",
            "w2_mag_err",
            "w3_mag",
            "w3_mag_err",
            "w4_mag",
            "w4_mag_err",
            "wise_j_mag",
            "wise_h_mag",
            "wise_k_mag",
        ],
    },
    "panstarrs": {
        "columns": [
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
        "rename": {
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
        },
        "crossmatch_columns": [
            "ps1_id",
            "ps_g",
            "ps_g_err",
            "ps_r",
            "ps_r_err",
            "ps_i",
            "ps_i_err",
            "ps_z",
            "ps_z_err",
            "ps_y",
            "ps_y_err",
        ],
    },
    "galex": {
        "columns": ["objid", "RAJ2000", "DEJ2000", "FUVmag", "e_FUVmag", "NUVmag", "e_NUVmag"],
        "rename": {
            "objid": "galex_id",
            "RAJ2000": "ra",
            "DEJ2000": "dec",
            "FUVmag": "fuv_mag",
            "e_FUVmag": "fuv_mag_err",
            "NUVmag": "nuv_mag",
            "e_NUVmag": "nuv_mag_err",
        },
        "crossmatch_columns": [
            "galex_id",
            "fuv_mag",
            "fuv_mag_err",
            "nuv_mag",
            "nuv_mag_err",
        ],
    },
    "apass": {
        "columns": [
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
        "rename": {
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
        },
        "crossmatch_columns": [
            "apass_b",
            "apass_b_err",
            "apass_v",
            "apass_v_err",
            "apass_g",
            "apass_g_err",
            "apass_r",
            "apass_r_err",
            "apass_i",
            "apass_i_err",
        ],
    },
    "hipparcos": {
        "columns": [
            "HIP",
            "RAhms",
            "DEdms",
            "RAICRS",
            "DEICRS",
            "Vmag",
            "Plx",
            "e_Plx",
            "pmRA",
            "pmDE",
            "B-V",
            "SpType",
        ],
        "rename": {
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
        },
        "post_process": post_process_hipparcos,
        "crossmatch_columns": [
            "hip_id",
            "hip_vmag",
            "hip_parallax",
            "hip_parallax_err",
            "hip_pmra",
            "hip_pmdec",
            "hip_bv",
            "spectral_type",
        ],
    },
    "rosat": {
        "columns": ["1RXS", "RAJ2000", "DEJ2000", "Count", "e_Count", "HR1", "HR2", "Extent"],
        "rename": {
            "1RXS": "rosat_id",
            "RAJ2000": "ra",
            "DEJ2000": "dec",
            "Count": "xray_count",
            "e_Count": "xray_count_err",
            "HR1": "hardness_ratio1",
            "HR2": "hardness_ratio2",
            "Extent": "extent",
        },
        "crossmatch_columns": [
            "rosat_id",
            "xray_count",
            "xray_count_err",
            "hardness_ratio1",
            "hardness_ratio2",
            "extent",
        ],
    },
}
