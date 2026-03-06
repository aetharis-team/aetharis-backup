#!/usr/bin/env bash
# Smoke test: verify the app works end-to-end after docker compose up.
# Usage: bash scripts/smoke-test.sh [BASE_URL]
#
# Defaults to http://localhost:80 (prod compose) or pass a custom URL.
# Exit code 0 = all checks passed, 1 = at least one failure.

set -euo pipefail

BASE_URL="${1:-http://localhost:80}"
BACKEND_URL="${2:-http://localhost:8000}"
PASS=0
FAIL=0
ERRORS=""

check() {
  local label="$1"
  local url="$2"
  local expected="${3:-200}"

  status=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 "$url" 2>/dev/null || echo "000")

  if [ "$status" = "$expected" ]; then
    echo "[OK]   $label ($status)"
    ((PASS++))
  else
    echo "[FAIL] $label (got $status, expected $expected)"
    ((FAIL++))
    ERRORS="$ERRORS\n  - $label: $status"
  fi
}

echo "=== Aetharis Smoke Test ==="
echo "Backend: $BACKEND_URL"
echo "Frontend: $BASE_URL"
echo ""

# Health checks
echo "--- Health ---"
check "Liveness" "$BACKEND_URL/health/live"
check "Readiness" "$BACKEND_URL/health/ready"

# OpenAPI schema
echo ""
echo "--- OpenAPI ---"
check "OpenAPI JSON" "$BACKEND_URL/openapi.json"
check "Swagger UI" "$BACKEND_URL/docs"

# Auth endpoints (expect 422 on POST without body, not 500)
echo ""
echo "--- Auth ---"
check "POST /auth/login (no body -> 422)" "$BACKEND_URL/api/v1/auth/login" "422"

# Module endpoints (GET list endpoints, expect 401 without auth)
echo ""
echo "--- Modules ---"
check "Cosmic Queries" "$BACKEND_URL/api/v1/modules/cosmic_queries/" "401"
check "Discovery Engine" "$BACKEND_URL/api/v1/modules/discovery_engine/" "401"
check "Launch Risk" "$BACKEND_URL/api/v1/modules/launch_risk/" "401"
check "Globe 3D" "$BACKEND_URL/api/v1/modules/globe_3d/" "401"

# Frontend (if available)
echo ""
echo "--- Frontend ---"
check "Frontend index" "$BASE_URL" "200"

# Summary
echo ""
echo "=== Results ==="
echo "Passed: $PASS"
echo "Failed: $FAIL"

if [ "$FAIL" -gt 0 ]; then
  echo -e "\nFailures:$ERRORS"
  exit 1
fi

echo "All checks passed."
