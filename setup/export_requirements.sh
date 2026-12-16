#!/usr/bin/env bash
# pyproject.toml is the source of truth; these files are generated from uv.lock.
set -euo pipefail
cd "$(dirname "$0")/.."
uv export --frozen --no-dev --no-hashes --no-emit-project -o setup/requirements.txt
uv export --frozen --only-dev --no-hashes --no-emit-project -o setup/requirements-dev.txt
