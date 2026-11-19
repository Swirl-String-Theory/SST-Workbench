#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m pytest -q tests_a080
python run_science.py --config configs/smoke.json --label smoke --output-parent ..
