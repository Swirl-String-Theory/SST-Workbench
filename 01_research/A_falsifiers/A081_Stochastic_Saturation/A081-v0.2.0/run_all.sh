#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
python -m pytest -q tests
python -m src.workflow --gpu "${1:-arc}" --generator "${SST_EULER_GENERATOR:?Set source}" --a075 "${SST_A075_ROOT:?Set source}"
