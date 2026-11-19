#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
python -m pytest -q tests
args=(--gpu "${1:-arc}" --suite "${2:-smoke}")
if [[ "${3:-}" == "CONFIRM" ]]; then args+=(--confirm-cost); fi
python -m src.workflow "${args[@]}"
