#!/bin/sh
# Run from the repository root with the development dependencies installed.
set -eu
ruff check backend scripts
ruff format --check backend scripts
python -m pytest -q
python scripts/evaluate.py --check
(cd frontend && npm ci && npm run lint && npm run typecheck && npm run build)
