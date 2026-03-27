# Deployment Guide

This guide covers deploying Aetharis with Docker Compose in production.

## Prerequisites

- Docker Engine 24+
- Docker Compose v2+
- A Linux server with at least 4 GB RAM

## Environment Variables

Create a `.env` file at the project root with the following **required** variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `POSTGRES_PASSWORD` | PostgreSQL password | *(strong random string)* |
| `REDIS_PASSWORD` | Redis password | *(strong random string)* |
| `SECRET_KEY` | JWT signing key | *(strong random string)* |

The following variables have defaults but can be overridden:

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_DB` | `aetharis` | Database name |
| `POSTGRES_USER` | `aetharis` | Database user |
| `DOMAIN` | `localhost` | Public domain (used for CORS) |
| `HTTP_PORT` | `80` | Port exposed by the frontend |
| `APP_ENV` | `production` | Application environment |

The `DATABASE_URL` and `REDIS_URL` connection strings are composed automatically
inside `docker-compose.prod.yml` from the variables above.

## Services

The production stack (`docker-compose.prod.yml`) runs four services:

| Service | Image | Purpose |
|---------|-------|---------|
| `postgres` | `postgis/postgis:16-3.4` | PostgreSQL 16 with PostGIS |
| `redis` | `redis:7-alpine` | Redis 7 for caching and rate limiting |
| `backend` | *(built from `backend/Dockerfile`)* | FastAPI application server |
| `frontend` | *(built from `frontend/Dockerfile`)* | Static frontend served by Nginx |

## Launch

```bash
# Build images and start all services
docker compose -f docker-compose.prod.yml up -d --build

# Check health
docker compose -f docker-compose.prod.yml ps
```

## Database Migrations

Migrations run with Alembic inside the backend container:

```bash
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

Run this after the first deployment and after any release that includes new
migrations.

## Security Hardening

The backend container runs with:

- `read_only: true` -- read-only root filesystem
- `no-new-privileges` -- prevents privilege escalation
- `cap_drop: ALL` -- drops all Linux capabilities
- A `/tmp` tmpfs mount for temporary files

## Stopping and Restarting

```bash
# Stop all services (preserves data volumes)
docker compose -f docker-compose.prod.yml down

# Stop and remove data volumes (destructive)
docker compose -f docker-compose.prod.yml down -v
```

## Troubleshooting

Check service logs:

```bash
docker compose -f docker-compose.prod.yml logs backend --tail=100
docker compose -f docker-compose.prod.yml logs postgres --tail=100
```

Verify health endpoints:

```bash
curl http://localhost:8000/health/live
curl http://localhost:8000/health/ready
```
