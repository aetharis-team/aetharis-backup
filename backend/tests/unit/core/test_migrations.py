"""Tests for Alembic migration configuration."""

from pathlib import Path

import pytest
from alembic.config import Config

pytestmark = pytest.mark.unit


class TestAlembicConfig:
    """Verify Alembic is properly configured."""

    def test_alembic_ini_exists(self) -> None:
        ini_path = Path(__file__).parents[4] / "alembic.ini"
        assert ini_path.exists(), f"alembic.ini not found at {ini_path}"

    def test_alembic_config_loads(self) -> None:
        ini_path = Path(__file__).parents[4] / "alembic.ini"
        config = Config(str(ini_path))
        script_location = config.get_main_option("script_location")
        assert script_location is not None
        assert "migrations" in script_location

    def test_migrations_dir_exists(self) -> None:
        migrations_dir = Path(__file__).parents[3] / "migrations"
        assert migrations_dir.exists()
        assert (migrations_dir / "env.py").exists()
        assert (migrations_dir / "versions").exists()

    def test_env_py_imports_base(self) -> None:
        """env.py should reference our Base for autogenerate."""
        env_path = Path(__file__).parents[3] / "migrations" / "env.py"
        content = env_path.read_text(encoding="utf-8")
        assert "from backend.core.database import Base" in content
        assert "target_metadata = Base.metadata" in content
