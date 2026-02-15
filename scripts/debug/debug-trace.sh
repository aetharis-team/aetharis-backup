#!/usr/bin/env bash
# debug-trace.sh -- Trace a request by its correlation ID across all logs.
# Usage: ./scripts/debug/debug-trace.sh CORRELATION_ID [OPTIONS]
#   --file FILE     Search in a specific log file instead of docker logs
#   --last DURATION Only search logs from last duration (e.g. 1h, 30m)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 CORRELATION_ID [--file FILE] [--last DURATION]"
    echo ""
    echo "Traces a correlation ID across backend logs."
    echo "The correlation ID is returned in the X-Request-ID response header."
    exit 1
fi

CORRELATION_ID="$1"
shift

EXTRA_ARGS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --file)  EXTRA_ARGS+=(--file "$2"); shift 2 ;;
        --last)  EXTRA_ARGS+=(--last "$2"); shift 2 ;;
        *)       echo "[WARN] Unknown option: $1" >&2; exit 1 ;;
    esac
done

echo "=== Tracing Correlation ID: $CORRELATION_ID ==="
echo ""

# Use debug-logs.sh with correlation-id filter
"$SCRIPT_DIR/debug-logs.sh" --correlation-id "$CORRELATION_ID" "${EXTRA_ARGS[@]}"

RESULT=$?
if [[ $RESULT -ne 0 ]]; then
    echo "[WARN] No log entries found for correlation ID: $CORRELATION_ID"
    echo ""
    echo "Tips:"
    echo "  - Make sure the backend is running and logging to docker or a file"
    echo "  - The correlation ID is in the X-Request-ID response header"
    echo "  - Try: curl -v http://localhost:8000/health/live 2>&1 | grep x-request-id"
fi
