#!/usr/bin/env bash
# debug-db.sh -- PostgreSQL diagnostics.
# Usage: ./scripts/debug/debug-db.sh COMMAND [ARGS]
# Commands:
#   tables                List all tables with row counts
#   count TABLE           Count rows in a table
#   last TABLE [N]        Show last N rows (default 5) ordered by created_at or id
#   query SQL             Execute arbitrary SQL
#   connections           Show active connections
#   size                  Show database size

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Load .env
if [[ -f "$PROJECT_ROOT/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$PROJECT_ROOT/.env"
    set +a
fi

# Parse DB URL
DB_URL="${DATABASE_URL_SYNC:-${DATABASE_URL:-postgresql://aetharis:aetharis@localhost:5432/aetharis}}"
# Strip async driver prefix
DB_URL="${DB_URL/postgresql+asyncpg/postgresql}"

if [[ $# -lt 1 ]]; then
    head -9 "$0" | tail -8
    exit 1
fi

COMMAND="$1"
shift

run_sql() {
    psql "$DB_URL" -At -c "$1" 2>&1
}

run_sql_table() {
    psql "$DB_URL" -c "$1" 2>&1
}

case "$COMMAND" in
    tables)
        echo "=== Tables ==="
        run_sql_table "
            SELECT schemaname, tablename,
                   pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
            FROM pg_tables
            WHERE schemaname = 'public'
            ORDER BY tablename;
        "
        echo ""
        echo "=== Row Counts ==="
        TABLES=$(run_sql "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;")
        for t in $TABLES; do
            COUNT=$(run_sql "SELECT count(*) FROM \"$t\";")
            printf "  %-40s %s rows\n" "$t" "$COUNT"
        done
        ;;

    count)
        if [[ $# -lt 1 ]]; then
            echo "Usage: $0 count TABLE"
            exit 1
        fi
        TABLE="$1"
        COUNT=$(run_sql "SELECT count(*) FROM \"$TABLE\";")
        echo "$TABLE: $COUNT rows"
        ;;

    last)
        if [[ $# -lt 1 ]]; then
            echo "Usage: $0 last TABLE [N]"
            exit 1
        fi
        TABLE="$1"
        N="${2:-5}"
        # Try ordering by created_at, fall back to id
        HAS_CREATED=$(run_sql "SELECT column_name FROM information_schema.columns WHERE table_name='$TABLE' AND column_name='created_at';" || true)
        if [[ -n "$HAS_CREATED" ]]; then
            ORDER_COL="created_at"
        else
            ORDER_COL="id"
        fi
        run_sql_table "SELECT * FROM \"$TABLE\" ORDER BY \"$ORDER_COL\" DESC LIMIT $N;"
        ;;

    query)
        if [[ $# -lt 1 ]]; then
            echo "Usage: $0 query 'SELECT ...'"
            exit 1
        fi
        SQL="$1"
        run_sql_table "$SQL"
        ;;

    connections)
        echo "=== Active Connections ==="
        run_sql_table "
            SELECT pid, usename, application_name, client_addr, state,
                   query_start, left(query, 80) AS query_excerpt
            FROM pg_stat_activity
            WHERE datname = current_database()
            ORDER BY query_start DESC NULLS LAST;
        "
        ;;

    size)
        echo "=== Database Size ==="
        run_sql_table "SELECT pg_size_pretty(pg_database_size(current_database())) AS db_size;"
        echo ""
        echo "=== Largest Tables ==="
        run_sql_table "
            SELECT tablename,
                   pg_size_pretty(pg_total_relation_size('public.'||tablename)) AS total_size
            FROM pg_tables
            WHERE schemaname = 'public'
            ORDER BY pg_total_relation_size('public.'||tablename) DESC
            LIMIT 10;
        "
        ;;

    *)
        echo "[FAIL] Unknown command: $COMMAND"
        echo "Valid commands: tables, count, last, query, connections, size"
        exit 1
        ;;
esac
