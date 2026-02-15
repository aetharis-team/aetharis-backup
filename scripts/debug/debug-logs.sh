#!/usr/bin/env bash
# debug-logs.sh -- Search and filter application logs.
# Usage: ./scripts/debug/debug-logs.sh [OPTIONS]
#   --level LEVEL         Filter by log level (ERROR, WARNING, INFO, DEBUG)
#   --module MODULE       Filter by logger name / module
#   --correlation-id ID   Filter by correlation ID
#   --last DURATION       Show logs from last duration (e.g. 5m, 1h, 30s)
#   --json                Output raw JSON lines
#   --follow              Follow log output (like tail -f)
#   --file FILE           Log file to search (default: docker logs)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

LEVEL=""
MODULE=""
CORRELATION_ID=""
LAST=""
RAW_JSON=false
FOLLOW=false
LOG_FILE=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --level)       LEVEL="$2"; shift 2 ;;
        --module)      MODULE="$2"; shift 2 ;;
        --correlation-id) CORRELATION_ID="$2"; shift 2 ;;
        --last)        LAST="$2"; shift 2 ;;
        --json)        RAW_JSON=true; shift ;;
        --follow)      FOLLOW=true; shift ;;
        --file)        LOG_FILE="$2"; shift 2 ;;
        -h|--help)
            head -7 "$0" | tail -6
            exit 0
            ;;
        *)
            echo "[WARN] Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

# Build docker logs command for backend service
get_logs() {
    if [[ -n "$LOG_FILE" ]]; then
        cat "$LOG_FILE"
    else
        local docker_args=()
        if [[ -n "$LAST" ]]; then
            docker_args+=(--since "$LAST")
        fi
        if [[ "$FOLLOW" == true ]]; then
            docker_args+=(--follow)
        fi
        # Try docker compose logs first, fall back to uvicorn output
        if docker compose -f "$PROJECT_ROOT/docker-compose.yml" ps --services 2>/dev/null | grep -q backend; then
            docker compose -f "$PROJECT_ROOT/docker-compose.yml" logs "${docker_args[@]}" backend 2>/dev/null
        else
            echo "[INFO] No docker backend service found. Searching journalctl or recent terminal output." >&2
            if command -v journalctl > /dev/null 2>&1; then
                local journal_args=(-u "uvicorn" --no-pager)
                if [[ -n "$LAST" ]]; then
                    journal_args+=(--since "-${LAST}")
                fi
                journalctl "${journal_args[@]}" 2>/dev/null || true
            fi
        fi
    fi
}

# Python filter script for structured logs
FILTER_SCRIPT='
import sys, json, re

level_filter = """'"$LEVEL"'""".upper()
module_filter = """'"$MODULE"'"""
cid_filter = """'"$CORRELATION_ID"'"""
raw_json = """'"$RAW_JSON"'""" == "true"

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue

    # Try to parse as JSON log
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        # Plain text log -- try regex matching
        if level_filter and level_filter not in line.upper():
            continue
        if module_filter and module_filter not in line:
            continue
        if cid_filter and cid_filter not in line:
            continue
        print(line)
        continue

    # Filter JSON logs
    if level_filter and data.get("level", "").upper() != level_filter:
        continue
    if module_filter and module_filter not in data.get("logger", ""):
        continue
    if cid_filter and data.get("correlation_id") != cid_filter:
        continue

    if raw_json:
        print(json.dumps(data))
    else:
        ts = data.get("timestamp", "?")
        lvl = data.get("level", "?")
        logger = data.get("logger", "?")
        msg = data.get("message", "?")
        cid = data.get("correlation_id", "")
        cid_str = f" [{cid}]" if cid else ""
        exc = data.get("exception", "")
        exc_str = f"\n  {exc}" if exc else ""
        print(f"{ts} [{lvl}] {logger}{cid_str}: {msg}{exc_str}")
'

get_logs | python3 -c "$FILTER_SCRIPT"
