#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONUTF8=1

if [[ -n "${LISTENING_PYTHON:-}" ]]; then
  PY_CMD="$LISTENING_PYTHON"
elif [[ -x "$SCRIPT_DIR/.venv/bin/python" ]]; then
  PY_CMD="$SCRIPT_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY_CMD="python3"
else
  PY_CMD="python"
fi

if [[ $# -eq 0 ]]; then
  nohup "$PY_CMD" "$SCRIPT_DIR/server.py" --open --reuse --auto-exit >/dev/null 2>&1 &
else
  exec "$PY_CMD" "$SCRIPT_DIR/server.py" "$@"
fi
