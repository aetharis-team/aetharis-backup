# Testing

## Backend Tests

Aetharis uses pytest with pytest-asyncio for backend testing.

### Running Tests

```bash
# All tests
python3 -m pytest backend/tests/ -x --tb=short

# Unit tests only
python3 -m pytest backend/tests/ -m unit

# Integration tests (requires running DB/Redis)
python3 -m pytest backend/tests/ -m integration

# E2E API regression tests
python3 -m pytest backend/tests/ -m e2e

# With coverage
python3 -m pytest backend/tests/ --cov=backend --cov-report=html
```

### Test Structure

Tests mirror the source code structure:

```
backend/tests/
  modules/
    cosmic_queries/
    discovery_engine/
    launch_risk/
    globe_3d/
  core/
  shared/
  api/
  conftest.py          # Shared fixtures (db session, client, factories)
```

### Fixtures

- `db_session` -- Async SQLAlchemy session with transaction rollback
- `async_client` -- httpx AsyncClient pointed at the test app
- `admin_user` / `regular_user` -- Pre-created user fixtures
- Factory Boy factories for all domain models

## Frontend Tests

```bash
cd frontend
npm test              # Run with Vitest
npm run test:ui       # Interactive UI mode
```

## Linting and Type Checking

```bash
# Python
python3 -m ruff check backend/       # Linter
python3 -m ruff format --check backend/  # Formatter
python3 -m mypy backend/             # Type checker

# TypeScript
cd frontend && npx tsc --noEmit      # Type checker
```
