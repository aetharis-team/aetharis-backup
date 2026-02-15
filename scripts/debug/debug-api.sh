#!/usr/bin/env bash
# debug-api.sh -- Test an API endpoint with full request/response details.
# Usage: ./scripts/debug/debug-api.sh METHOD PATH [BODY]
# Examples:
#   ./scripts/debug/debug-api.sh GET /health/live
#   ./scripts/debug/debug-api.sh POST /api/v1/auth/login '{"email":"a@b.com","password":"pass"}'
#   ./scripts/debug/debug-api.sh GET /api/v1/auth/me          # auto-injects auth token

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

if [[ $# -lt 2 ]]; then
    echo "Usage: $0 METHOD PATH [BODY]"
    echo "  METHOD: GET, POST, PUT, DELETE, PATCH"
    echo "  PATH:   e.g. /health/live or /api/v1/auth/me"
    echo "  BODY:   JSON body (optional, for POST/PUT/PATCH)"
    exit 1
fi

METHOD="${1^^}"
PATH_ARG="$2"
BODY="${3:-}"
BASE_URL="${API_URL:-http://localhost:8000}"
URL="${BASE_URL}${PATH_ARG}"

# Load .env for token file location
if [[ -f "$PROJECT_ROOT/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$PROJECT_ROOT/.env"
    set +a
fi

# Build curl args
CURL_ARGS=(
    -s
    -w '\n--- Response Info ---\nHTTP Status: %{http_code}\nTime Total: %{time_total}s\nTime Connect: %{time_connect}s\nSize Download: %{size_download} bytes\n'
    -X "$METHOD"
    -H "Content-Type: application/json"
    -D /dev/stderr
)

# Auto-inject auth token if available
TOKEN_FILE="$PROJECT_ROOT/.debug-token"
if [[ -f "$TOKEN_FILE" ]]; then
    TOKEN=$(cat "$TOKEN_FILE")
    CURL_ARGS+=(-H "Authorization: Bearer $TOKEN")
    echo "[INFO] Using saved auth token from $TOKEN_FILE"
fi

# Add body if provided
if [[ -n "$BODY" ]]; then
    CURL_ARGS+=(-d "$BODY")
fi

echo "=== Request ==="
echo "  $METHOD $URL"
if [[ -n "$BODY" ]]; then
    echo "  Body: $BODY"
fi
echo ""

echo "=== Response Headers ==="
RESPONSE=$(curl "${CURL_ARGS[@]}" "$URL" 2>&1)
echo ""

echo "=== Response Body ==="
# Try to pretty-print JSON
BODY_PART=$(echo "$RESPONSE" | sed -n '/^--- Response Info ---$/q;p')
if echo "$BODY_PART" | python3 -m json.tool 2>/dev/null; then
    : # python already printed it
else
    echo "$BODY_PART"
fi

echo ""
echo "$RESPONSE" | sed -n '/^--- Response Info ---$/,$ p'

# Save token if this was a login response
if [[ "$PATH_ARG" == *"/auth/login"* ]]; then
    ACCESS_TOKEN=$(echo "$BODY_PART" | python3 -c "import sys,json; print(json.load(sys.stdin).get('access_token',''))" 2>/dev/null || true)
    if [[ -n "$ACCESS_TOKEN" ]]; then
        echo "$ACCESS_TOKEN" > "$TOKEN_FILE"
        echo ""
        echo "[INFO] Auth token saved to $TOKEN_FILE (auto-injected in future requests)"
    fi
fi
