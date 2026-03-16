#!/usr/bin/env bash
# quality-health.sh -- Verify quality infrastructure is in place
# Exit code 0 if all checks pass, 1 if any fails.

set -uo pipefail

cd "$(git rev-parse --show-toplevel)"

passed=0
failed=0

check() {
  local label="$1"
  local ok="$2"
  if [ "$ok" -eq 1 ]; then
    echo "[OK] $label"
    passed=$((passed + 1))
  else
    echo "[FAIL] $label"
    failed=$((failed + 1))
  fi
}

# --- Infrastructure qualite ---

# Husky pre-commit
if [ -x .husky/pre-commit ]; then
  check "husky pre-commit" 1
else
  check "husky pre-commit -- missing or not executable" 0
fi

# Husky pre-push
if [ -x .husky/pre-push ]; then
  check "husky pre-push" 1
else
  check "husky pre-push -- missing or not executable" 0
fi

# package.json prepare script
if grep -q '"prepare": "husky"' package.json 2>/dev/null; then
  check "package.json prepare=husky" 1
else
  check "package.json prepare=husky -- missing" 0
fi

# .venv + ruff + mypy
if [ -d .venv ] && .venv/bin/ruff --version >/dev/null 2>&1 && .venv/bin/mypy --version >/dev/null 2>&1; then
  check ".venv + ruff + mypy" 1
else
  check ".venv + ruff + mypy -- missing or broken" 0
fi

# --- Baselines CI ---

ci_backend=".github/workflows/backend-ci.yml"

# type: ignore baseline (first baseline= in backend-ci.yml)
type_ignore_baseline=$( { grep -oP 'baseline=\K[0-9]+' "$ci_backend" 2>/dev/null || true; } | sed -n '1p')
type_ignore_count=$( { grep -rn "# type: ignore" backend/ --include="*.py" 2>/dev/null || true; } | grep -v "tests/" | wc -l)
if [ -n "$type_ignore_baseline" ] && [ "$type_ignore_count" -le "$type_ignore_baseline" ]; then
  check "type:ignore $type_ignore_count <= $type_ignore_baseline" 1
else
  check "type:ignore $type_ignore_count > ${type_ignore_baseline:-?} -- exceeded baseline" 0
fi

# noqa + pragma baseline (second baseline= in backend-ci.yml)
suppress_baseline=$( { grep -oP 'baseline=\K[0-9]+' "$ci_backend" 2>/dev/null || true; } | sed -n '2p')
noqa_count=$( { grep -rn "# noqa" backend/ --include="*.py" 2>/dev/null || true; } | grep -v "tests/" | wc -l)
pragma_count=$( { grep -rn "pragma: no cover" backend/ --include="*.py" 2>/dev/null || true; } | grep -v "tests/" | wc -l)
suppress_total=$((noqa_count + pragma_count))
if [ -n "$suppress_baseline" ] && [ "$suppress_total" -le "$suppress_baseline" ]; then
  check "noqa+pragma $suppress_total <= $suppress_baseline" 1
else
  check "noqa+pragma $suppress_total > ${suppress_baseline:-?} -- exceeded baseline" 0
fi

# ts-suppress baseline (from frontend-ci.yml)
ci_frontend=".github/workflows/frontend-ci.yml"
ts_baseline=$( { grep -oP 'baseline=\K[0-9]+' "$ci_frontend" 2>/dev/null || true; } | sed -n '1p')
ts_count=$( { grep -rn "@ts-expect-error\|@ts-ignore" frontend/src/ --include="*.ts" --include="*.tsx" 2>/dev/null || true; } | grep -v ".test." | wc -l)
if [ -n "$ts_baseline" ] && [ "$ts_count" -le "$ts_baseline" ]; then
  check "ts-suppress $ts_count <= $ts_baseline" 1
else
  check "ts-suppress $ts_count > ${ts_baseline:-?} -- exceeded baseline" 0
fi

# vitest autoUpdate
if grep -q "autoUpdate: true" frontend/vite.config.ts 2>/dev/null; then
  check "vitest autoUpdate" 1
else
  check "vitest autoUpdate -- missing in vite.config.ts" 0
fi

# --- Workflows CI ---

# backend-ci.yml: must contain ruff, mypy, baselines, pytest
if [ -f "$ci_backend" ] \
  && grep -q "ruff check" "$ci_backend" \
  && grep -q "mypy" "$ci_backend" \
  && grep -q "baseline=" "$ci_backend" \
  && grep -q "pytest" "$ci_backend"; then
  check "backend-ci.yml intact" 1
else
  check "backend-ci.yml -- missing or incomplete (need ruff, mypy, baselines, pytest)" 0
fi

# frontend-ci.yml: must contain --coverage
if [ -f "$ci_frontend" ] && grep -q "\-\-coverage" "$ci_frontend"; then
  check "frontend-ci.yml --coverage" 1
else
  check "frontend-ci.yml -- missing or no --coverage" 0
fi

# main-guard.yml
if [ -f ".github/workflows/main-guard.yml" ]; then
  check "main-guard.yml present" 1
else
  check "main-guard.yml -- missing" 0
fi

# --- Summary ---
total=$((passed + failed))
echo "---"
echo "Quality health: $passed/$total checks passed"

if [ "$failed" -gt 0 ]; then
  exit 1
fi
