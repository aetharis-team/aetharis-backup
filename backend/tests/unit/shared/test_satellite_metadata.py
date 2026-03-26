"""Tests for satellite column metadata (IVOA UCD compliance)."""

from __future__ import annotations

import pytest

from backend.shared.data_sources.satellite_metadata import (
    DENSITY_ANALYSIS_COLUMN_META,
    GROUND_TRACK_COLUMN_META,
    HIGH_RISK_OBJECT_COLUMN_META,
    OMM_COLUMN_META,
    ORBITAL_INFO_COLUMN_META,
    VISIBILITY_COLUMN_META,
    get_satellite_column_meta,
)
from backend.shared.data_sources.vizier_catalogs import ColumnMeta

# -- Registry completeness ---------------------------------------------------


class TestRegistryCompleteness:
    """Verify that every schema field has a corresponding ColumnMeta entry."""

    def test_orbital_info_covers_all_fields(self) -> None:
        from backend.modules.globe_3d.schemas import OrbitalInfoResponse

        schema_fields = set(OrbitalInfoResponse.model_fields.keys())
        meta_fields = set(ORBITAL_INFO_COLUMN_META.keys())
        assert meta_fields == schema_fields

    def test_ground_track_covers_all_fields(self) -> None:
        from backend.modules.globe_3d.schemas import GroundTrackPoint

        schema_fields = set(GroundTrackPoint.model_fields.keys())
        meta_fields = set(GROUND_TRACK_COLUMN_META.keys())
        assert meta_fields == schema_fields

    def test_visibility_covers_all_fields(self) -> None:
        from backend.modules.globe_3d.schemas import VisibilityResponse

        schema_fields = set(VisibilityResponse.model_fields.keys())
        meta_fields = set(VISIBILITY_COLUMN_META.keys())
        assert meta_fields == schema_fields

    def test_high_risk_object_covers_all_fields(self) -> None:
        from backend.modules.launch_risk.schemas import HighRiskObjectSchema

        schema_fields = set(HighRiskObjectSchema.model_fields.keys())
        meta_fields = set(HIGH_RISK_OBJECT_COLUMN_META.keys())
        assert meta_fields == schema_fields

    def test_density_analysis_covers_all_fields(self) -> None:
        from backend.modules.launch_risk.schemas import DensityAnalysisSchema

        schema_fields = set(DensityAnalysisSchema.model_fields.keys())
        meta_fields = set(DENSITY_ANALYSIS_COLUMN_META.keys())
        assert meta_fields == schema_fields

    def test_omm_covers_required_fields(self) -> None:
        from backend.shared.data_sources.celestrak import _OMM_REQUIRED_FIELDS

        omm_keys = set(OMM_COLUMN_META.keys())
        assert _OMM_REQUIRED_FIELDS.issubset(omm_keys), (
            f"Missing OMM required fields: {_OMM_REQUIRED_FIELDS - omm_keys}"
        )


# -- ColumnMeta type validity ------------------------------------------------


ALL_REGISTRIES = [
    ("ORBITAL_INFO", ORBITAL_INFO_COLUMN_META),
    ("GROUND_TRACK", GROUND_TRACK_COLUMN_META),
    ("VISIBILITY", VISIBILITY_COLUMN_META),
    ("HIGH_RISK_OBJECT", HIGH_RISK_OBJECT_COLUMN_META),
    ("DENSITY_ANALYSIS", DENSITY_ANALYSIS_COLUMN_META),
    ("OMM", OMM_COLUMN_META),
]


class TestColumnMetaValidity:
    """Verify that all ColumnMeta entries have valid fields."""

    @pytest.mark.parametrize("registry_name,registry", ALL_REGISTRIES)
    def test_all_entries_are_column_meta(
        self, registry_name: str, registry: dict[str, ColumnMeta]
    ) -> None:
        for key, meta in registry.items():
            assert isinstance(meta, ColumnMeta), f"{registry_name}.{key} is not ColumnMeta"

    @pytest.mark.parametrize("registry_name,registry", ALL_REGISTRIES)
    def test_dtype_is_valid(self, registry_name: str, registry: dict[str, ColumnMeta]) -> None:
        valid_dtypes = {"float", "str", "int", "bool"}
        for key, meta in registry.items():
            assert meta.dtype in valid_dtypes, (
                f"{registry_name}.{key} has invalid dtype '{meta.dtype}'"
            )

    @pytest.mark.parametrize("registry_name,registry", ALL_REGISTRIES)
    def test_ucd_is_non_empty(self, registry_name: str, registry: dict[str, ColumnMeta]) -> None:
        for key, meta in registry.items():
            assert meta.ucd, f"{registry_name}.{key} has empty UCD"

    @pytest.mark.parametrize("registry_name,registry", ALL_REGISTRIES)
    def test_description_is_non_empty(
        self, registry_name: str, registry: dict[str, ColumnMeta]
    ) -> None:
        for key, meta in registry.items():
            assert meta.description, f"{registry_name}.{key} has empty description"


# -- IVOA UCD format ---------------------------------------------------------


# Valid UCD1+ atoms (subset covering all atoms used in this module)
VALID_UCD_ATOMS = frozenset(
    {
        "meta.id",
        "meta.main",
        "meta.number",
        "meta.code",
        "meta.code.error",
        "meta.code.qual",
        "meta.id.cross",
        "meta.id.assoc",
        "src.orbital",
        "src.orbital.inclination",
        "src.orbital.eccentricity",
        "src.orbital.meanMotion",
        "src.orbital.meanAnomaly",
        "src.orbital.node",
        "src.orbital.periastron",
        "src.class",
        "time.epoch",
        "time.period.revolution",
        "pos.earth.lat",
        "pos.earth.lon",
        "pos.distance",
        "pos.earth",
        "pos.az.alt",
        "pos.az.azi",
        "phys.size.volume",
        "phys.density",
        "meta.note",
    }
)


class TestUCDFormat:
    """Verify that UCDs follow IVOA UCD1+ syntax."""

    @pytest.mark.parametrize("registry_name,registry", ALL_REGISTRIES)
    def test_ucd_atoms_are_known(self, registry_name: str, registry: dict[str, ColumnMeta]) -> None:
        for key, meta in registry.items():
            atoms = meta.ucd.split(";")
            for atom in atoms:
                assert atom in VALID_UCD_ATOMS, (
                    f"{registry_name}.{key}: unknown UCD atom '{atom}' in '{meta.ucd}'"
                )


# -- Specific UCD correctness ------------------------------------------------


class TestSpecificUCDs:
    """Verify key UCDs match IVOA standards for orbital elements."""

    def test_inclination_ucd(self) -> None:
        assert ORBITAL_INFO_COLUMN_META["inclination_deg"].ucd == "src.orbital.inclination"
        assert OMM_COLUMN_META["INCLINATION"].ucd == "src.orbital.inclination"

    def test_eccentricity_ucd(self) -> None:
        assert ORBITAL_INFO_COLUMN_META["eccentricity"].ucd == "src.orbital.eccentricity"
        assert OMM_COLUMN_META["ECCENTRICITY"].ucd == "src.orbital.eccentricity"

    def test_mean_motion_ucd(self) -> None:
        assert ORBITAL_INFO_COLUMN_META["mean_motion_rev_day"].ucd == "src.orbital.meanMotion"
        assert OMM_COLUMN_META["MEAN_MOTION"].ucd == "src.orbital.meanMotion"

    def test_raan_ucd(self) -> None:
        assert ORBITAL_INFO_COLUMN_META["raan_deg"].ucd == "src.orbital.node"
        assert OMM_COLUMN_META["RA_OF_ASC_NODE"].ucd == "src.orbital.node"

    def test_arg_perigee_ucd(self) -> None:
        assert ORBITAL_INFO_COLUMN_META["arg_perigee_deg"].ucd == "src.orbital.periastron"
        assert OMM_COLUMN_META["ARG_OF_PERICENTER"].ucd == "src.orbital.periastron"

    def test_mean_anomaly_ucd(self) -> None:
        assert OMM_COLUMN_META["MEAN_ANOMALY"].ucd == "src.orbital.meanAnomaly"

    def test_epoch_ucd(self) -> None:
        assert OMM_COLUMN_META["EPOCH"].ucd == "time.epoch"

    def test_norad_id_ucd(self) -> None:
        assert ORBITAL_INFO_COLUMN_META["norad_id"].ucd == "meta.id;meta.main"
        assert OMM_COLUMN_META["NORAD_CAT_ID"].ucd == "meta.id;meta.main"

    def test_period_ucd(self) -> None:
        assert ORBITAL_INFO_COLUMN_META["period_minutes"].ucd == "time.period.revolution"


# -- Serialization -----------------------------------------------------------


class TestSerialization:
    """Verify ColumnMeta serializes correctly."""

    def test_orbital_info_serialization(self) -> None:
        meta = ORBITAL_INFO_COLUMN_META["inclination_deg"]
        data = meta.model_dump()
        assert data == {
            "ucd": "src.orbital.inclination",
            "unit": "deg",
            "description": "Orbital inclination relative to the equatorial plane",
            "dtype": "float",
        }

    def test_omm_serialization(self) -> None:
        meta = OMM_COLUMN_META["NORAD_CAT_ID"]
        data = meta.model_dump()
        assert data["ucd"] == "meta.id;meta.main"
        assert data["dtype"] == "int"


# -- Accessor function -------------------------------------------------------


class TestAccessor:
    """Verify the get_satellite_column_meta accessor."""

    def test_returns_all_registries(self) -> None:
        result = get_satellite_column_meta()
        assert set(result.keys()) == {
            "OrbitalInfoResponse",
            "GroundTrackPoint",
            "VisibilityResponse",
            "HighRiskObjectSchema",
            "DensityAnalysisSchema",
            "OMM",
        }

    def test_registries_are_non_empty(self) -> None:
        for name, registry in get_satellite_column_meta().items():
            assert len(registry) > 0, f"Registry {name} is empty"
