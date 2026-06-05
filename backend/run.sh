#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source .venv/bin/activate
export PYTHONPATH="$(pwd)"
exec uvicorn main:app --host 0.0.0.0 --port 8000 --reload
