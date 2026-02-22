"""Tests for external catalog base ABC and ExternalMatch dataclass."""

from __future__ import annotations

import pytest

from backend.shared.external_catalogs.base import (
    CatalogError,
    ExternalCatalogSource,
    ExternalMatch,
)

# -- ExternalMatch dataclass --------------------------------------------------


class TestExternalMatch:
    def test_create_minimal(self):
        m = ExternalMatch(
            name="Sirius",
            ra=101.287,
            dec=-16.716,
            magnitude=-1.46,
            object_type="Star",
            source="simbad",
        )
        assert m.name == "Sirius"
        assert m.ra == 101.287
        assert m.dec == -16.716
        assert m.magnitude == -1.46
        assert m.object_type == "Star"
        assert m.source == "simbad"
        assert m.extra_data is None

    def test_create_with_extra_data(self):
        m = ExternalMatch(
            name="RR Lyr",
            ra=286.965,
            dec=42.784,
            magnitude=7.06,
            object_type="Variable Star",
            source="vsx",
            extra_data={"variability_type": "RRAB", "period": 0.5668},
        )
        assert m.extra_data is not None
        assert m.extra_data["variability_type"] == "RRAB"

    def test_magnitude_none(self):
        m = ExternalMatch(
            name="Unknown",
            ra=0.0,
            dec=0.0,
            magnitude=None,
            object_type="Galaxy",
            source="simbad",
        )
        assert m.magnitude is None

    def test_to_dict(self):
        m = ExternalMatch(
            name="Vega",
            ra=279.234,
            dec=38.783,
            magnitude=0.03,
            object_type="Star",
            source="simbad",
            extra_data={"spectral_type": "A0V"},
        )
        d = m.to_dict()
        assert d["name"] == "Vega"
        assert d["ra"] == 279.234
        assert d["dec"] == 38.783
        assert d["magnitude"] == 0.03
        assert d["object_type"] == "Star"
        assert d["source"] == "simbad"
        assert d["extra_data"]["spectral_type"] == "A0V"

    def test_to_dict_none_extra(self):
        m = ExternalMatch(
            name="Test",
            ra=0.0,
            dec=0.0,
            magnitude=None,
            object_type="Star",
            source="simbad",
        )
        d = m.to_dict()
        assert d["extra_data"] is None


# -- ABC contract tests -------------------------------------------------------


class TestExternalCatalogSourceABC:
    def test_cannot_instantiate_abc(self):
        with pytest.raises(TypeError):
            ExternalCatalogSource()  # type: ignore[abstract]

    def test_concrete_must_implement_all(self):
        class Incomplete(ExternalCatalogSource):
            @property
            def source_name(self) -> str:
                return "incomplete"

        with pytest.raises(TypeError):
            Incomplete()  # type: ignore[abstract]

    def test_concrete_implementation_works(self):
        class Complete(ExternalCatalogSource):
            @property
            def source_name(self) -> str:
                return "test"

            async def query_region(
                self,
                ra: float,
                dec: float,
                radius_deg: float = 0.05,
                limit: int = 100,
            ) -> list[ExternalMatch]:
                return []

            async def search_by_name(self, name: str) -> ExternalMatch | None:
                return None

        source = Complete()
        assert source.source_name == "test"


# -- CatalogError -------------------------------------------------------------


class TestCatalogError:
    def test_catalog_error_is_exception(self):
        err = CatalogError("SIMBAD timeout")
        assert isinstance(err, Exception)
        assert str(err) == "SIMBAD timeout"
