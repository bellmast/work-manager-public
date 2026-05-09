#!/usr/bin/env bash
# Run a check-in flow standalone (without an external agent CLI).
# Usage: bash checkin.sh daily-start
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
PYTHON="${PYTHON:-python}"
exec "$PYTHON" main.py "$1"
