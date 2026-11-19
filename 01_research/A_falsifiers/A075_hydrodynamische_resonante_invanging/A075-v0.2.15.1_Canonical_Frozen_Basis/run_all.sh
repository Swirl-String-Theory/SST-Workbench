#!/bin/sh
set -eu
cd "$(dirname "$0")"
case "${1:-}" in
 SELFTEST) exec python -m pytest -q tests;;
 VERIFY) python tools/verify_source_package.py;exec python tools/canonical_basis.py BASIS_VERIFY;;
 BASIS_VERIFY|LANE_STATUS) exec python tools/canonical_basis.py BASIS_VERIFY;;
 EULER_VERIFY) shift;exec python tools/canonical_basis.py EULER_VERIFY "$@";;
 FRAMEWORK_STAGE) shift;exec python tools/canonical_basis.py FRAMEWORK_STAGE --target "${1:?provide new target}";;
 PILOT) exec python -m ruban_equilibrium.diagnose_krylov_v0215 "$@";;
 *) echo "Unknown action" >&2;exit 2;;
esac
