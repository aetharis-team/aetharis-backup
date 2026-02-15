#!/usr/bin/env bash
# start-debug.sh -- Launch uvicorn with debugpy for VS Code attach debugging.
# Usage: ./scripts/start-debug.sh [--port PORT] [--host HOST]
#
# After running this script, attach VS Code using the "FastAPI Debug" launch config.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

DEBUG_PORT="${1:-5678}"
HOST="${2:-0.0.0.0}"

cd "$PROJECT_ROOT"

# Ensure debugpy is installed
if ! .venv/bin/python3 -c "import debugpy" 2>/dev/null; then
    echo "[WARN] debugpy not installed. Installing..."
    .venv/bin/pip install debugpy
fi

echo "=== Starting Aetharis with debugpy ==="
echo "  debugpy listening on: $HOST:$DEBUG_PORT"
echo "  uvicorn on: http://localhost:8000"
echo "  Attach VS Code with 'FastAPI Debug' configuration"
echo ""

exec .venv/bin/python3 -m debugpy \
    --listen "$HOST:$DEBUG_PORT" \
    --wait-for-client \
    -m uvicorn backend.main:app \
    --reload \
    --host 0.0.0.0 \
    --port 8000
