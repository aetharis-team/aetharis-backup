# Installation

## Prerequisites

- Python 3.12+
- Node.js 20+
- Docker and Docker Compose (for PostgreSQL and Redis)

## Automated Setup

The recommended way to set up the development environment:

```bash
git clone https://github.com/aetharis-team/aetharis.git
cd aetharis
python3 dev.py
```

This script handles infrastructure startup, dependency installation, database
migrations, and launches both backend and frontend.

## Manual Setup

### 1. Infrastructure

Start PostgreSQL and Redis via Docker:

```bash
docker compose up -d
```

### 2. Backend

```bash
# Create virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -e ".[dev]"

# Run database migrations
alembic upgrade head

# Start the API server
uvicorn backend.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.
OpenAPI documentation is served at `http://localhost:8000/docs`.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at `http://localhost:5173`.

## Environment Variables

Copy `.env.example` to `.env` and adjust values as needed. Key variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection string |
| `SECRET_KEY` | (generated) | JWT signing key |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed CORS origins |
