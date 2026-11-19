#!/bin/sh
set -eu
cd "$(dirname "$0")"
"${SST_PYTHON:-python}" verify_selfcontained.py
"${SST_PYTHON:-python}" -m pytest -q tests_a080
"${SST_PYTHON:-python}" run_science.py --config configs/smoke.json --label technical_smoke --output-parent ..
