#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
case "${1:-}" in
 SELFTEST) shift; python -m pytest -q tests "$@" ;;
 VERIFY) python -m ruban_equilibrium.reoptimize_v0214 VERIFY ;;
 REOPTIMIZE) python -m ruban_equilibrium.reoptimize_v0214 "$@" ;;
 *) echo 'Usage: run_all.sh SELFTEST | VERIFY | REOPTIMIZE'; exit 2;;
esac
