#!/usr/bin/env bash
# debug-health.sh -- Check health of API, PostgreSQL, and Redis.
# Usage: ./scripts/debug/debug-health.sh [--api-url URL]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Load .env if present
if [[ -f "$PROJECT_ROOT/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$PROJECT_ROOT/.env"
    set +a
fi

API_URL="${1:-http://localhost:8000}"

PASS="[OK]"
FAIL="[FAIL]"

overall=0

# -- API health ----------------------------------------------------------------
echo "=== API Health ==="
if curl -sf --max-time 5 "$API_URL/health/live" > /dev/null 2>&1; then
    echo "  Liveness:  $PASS"
else
    echo "  Liveness:  $FAIL (curl $API_URL/health/live)"
    overall=1
fi

ready_response=$(curl -sf --max-time 5 "$API_URL/health/ready" 2>/dev/null || echo '{"status":"error"}')
ready_status=$(echo "$ready_response" | python3 -c "import sys,json; print(json.load(sys.stdin).get('status','error'))" 2>/dev/null || echo "error")
if [[ "$ready_status" == "ok" ]]; then
    echo "  Readiness: $PASS"
else
    echo "  Readiness: $FAIL ($ready_response)"
    overall=1
fi

# -- PostgreSQL ----------------------------------------------------------------
echo ""
echo "=== PostgreSQL ==="
# Extract host/port/user from DATABASE_URL
DB_URL="${DATABASE_URL:-postgresql+asyncpg://aetharis:aetharis@localhost:5432/aetharis}"
DB_HOST=$(echo "$DB_URL" | sed -E 's|.*@([^:/]+).*|\1|')
DB_PORT=$(echo "$DB_URL" | sed -E 's|.*:([0-9]+)/.*|\1|')
DB_USER=$(echo "$DB_URL" | sed -E 's|.*://([^:]+):.*|\1|')

if command -v pg_isready > /dev/null 2>&1; then
    if pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -q 2>/dev/null; then
        echo "  Status:    $PASS (host=$DB_HOST port=$DB_PORT)"
    else
        echo "  Status:    $FAIL (pg_isready -h $DB_HOST -p $DB_PORT -U $DB_USER)"
        overall=1
    fi
else
    echo "  Status:    [SKIP] pg_isready not found"
fi

# -- Redis ---------------------------------------------------------------------
echo ""
echo "=== Redis ==="
REDIS_URL_VAL="${REDIS_URL:-redis://localhost:6379/0}"
REDIS_HOST=$(echo "$REDIS_URL_VAL" | sed -E 's|redis://([^:/]+).*|\1|')
REDIS_PORT=$(echo "$REDIS_URL_VAL" | sed -E 's|redis://[^:]+:([0-9]+).*|\1|')

if command -v redis-cli > /dev/null 2>&1; then
    if redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" ping 2>/dev/null | grep -q PONG; then
        echo "  Status:    $PASS (host=$REDIS_HOST port=$REDIS_PORT)"
    else
        echo "  Status:    $FAIL (redis-cli -h $REDIS_HOST -p $REDIS_PORT ping)"
        overall=1
    fi
else
    echo "  Status:    [SKIP] redis-cli not found"
fi

# -- Docker containers ---------------------------------------------------------
echo ""
echo "=== Docker Containers ==="
if command -v docker > /dev/null 2>&1; then
    docker compose -f "$PROJECT_ROOT/docker-compose.yml" ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}" 2>/dev/null || echo "  [WARN] docker compose ps failed"
else
    echo "  [SKIP] docker not found"
fi

echo ""
if [[ $overall -eq 0 ]]; then
    echo "=== Overall: $PASS ==="
else
    echo "=== Overall: $FAIL ==="
    exit 1
fi
