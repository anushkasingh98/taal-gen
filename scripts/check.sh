#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
uv run ruff check .
uv run mypy --strict engine app
uv run python scripts/check_purity.py
uv run python -m pytest
