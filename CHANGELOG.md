# Changelog

All notable changes to Aetharis will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-02-13

### Added

- Centralized configuration with Pydantic Settings v2 (`backend/core/config.py`)
- Async SQLAlchemy database layer (`backend/core/database.py`)
- Alembic async migration setup with autogenerate support
- 33 unit tests (config: 23, database: 6, migrations: 4)
- ADR-003: Schema PostgreSQL multi-schema
- D2 diagram: Schema database

## [0.1.0] - 2026-02-13

### Added

- Project initialization with full directory structure (backend + frontend)
- `pyproject.toml` with all backend dependencies (FastAPI, SQLAlchemy async, Pydantic, httpx, asteval, sgp4)
- Docker Compose configuration (PostgreSQL 16 + PostGIS + Redis 7)
- Testing infrastructure (pytest, pytest-asyncio, Factory Boy, conftest.py)
- Quality tooling (ruff strict, mypy strict, pip-audit)
- CI/CD pipeline (GitHub Actions: lint, type-check, test, audit)
- Documentation structure (`aetharis-docs/` with ADRs, guide, D2 diagrams)
- ADR-001: Architecture modulaire
- ADR-002: Stack technique
- Guide chapter 1: Presentation produit
- D2 diagram: Architecture globale
