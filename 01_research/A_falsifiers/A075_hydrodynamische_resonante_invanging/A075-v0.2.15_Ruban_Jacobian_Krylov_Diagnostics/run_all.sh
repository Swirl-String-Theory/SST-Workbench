#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
SELFTEST) shift; python -m pytest -q tests "$@";;
VERIFY) shift; python tools/verify_source_package.py && python -m ruban_equilibrium.diagnose_krylov_v0215 SELFTEST_INPUT --n 1280;;
PILOT) shift; python -m ruban_equilibrium.diagnose_krylov_v0215 PILOT "$@";;
FRAMEWORK_PREFLIGHT) shift; python tools/framework_112_bridge.py PREFLIGHT --framework-root "$1";;
APP07_REPORT) shift; python tools/build_app07_contract.py --run-dir "$1" && python tools/render_app07_v0215.py --run-dir "$1";;
*) echo 'Usage SELFTEST|VERIFY|PILOT|FRAMEWORK_PREFLIGHT|APP07_REPORT' >&2; exit 2;;
esac
