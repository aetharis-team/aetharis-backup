# Aetharis

[![Backend CI](https://github.com/aetharis-team/aetharis/actions/workflows/backend-ci.yml/badge.svg)](https://github.com/aetharis-team/aetharis/actions/workflows/backend-ci.yml)
[![Frontend CI](https://github.com/aetharis-team/aetharis/actions/workflows/frontend-ci.yml/badge.svg)](https://github.com/aetharis-team/aetharis/actions/workflows/frontend-ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Modular space operations platform -- orbital analysis, anomaly detection, launch risk assessment.

## Architecture

- **Backend**: FastAPI REST API with PostgreSQL + Redis
- **Frontend**: React + TypeScript + Tailwind CSS
- **Modules**: Cosmic Queries, Discovery Engine, Launch Risk, Globe 3D

## Quick Start

```bash
# One-command setup (recommended)
python3 dev.py
```

Or manually:

```bash
# Start infrastructure
docker compose up -d

# Install backend dependencies
pip install -e ".[dev]"

# Run migrations
alembic upgrade head

# Start backend
uvicorn backend.main:app --reload --port 8000

# Start frontend
cd frontend && npm install && npm run dev
```

## Development

```bash
# Tests
python3 -m pytest backend/tests/ -x --tb=short

# Linting
python3 -m ruff check backend/
python3 -m mypy backend/

# All checks
python3 -m ruff check backend/ && python3 -m mypy backend/ && python3 -m pytest backend/tests/ -x
```

## Project Structure

```
aetharis/
  backend/         # FastAPI application
    core/          # Config, DB, auth, middleware
    modules/       # 4 domain modules
    api/v1/        # Transversal endpoints
    shared/        # Data sources, catalogs, orbital, LLM
    migrations/    # Alembic
    tests/         # pytest + Factory Boy
  frontend/        # React + TypeScript
    src/
      api/         # HTTP client + TanStack Query
      core/        # Auth, layout, settings
      modules/     # 4 module UIs
      shared/      # Design system components
      store/       # Zustand stores
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, commit conventions,
and architecture guidelines.

## Citation

If you use Aetharis in your research, please cite it. A `CITATION.cff` file will
be available in a future release for machine-readable citation metadata.

## License

[MIT](LICENSE)
