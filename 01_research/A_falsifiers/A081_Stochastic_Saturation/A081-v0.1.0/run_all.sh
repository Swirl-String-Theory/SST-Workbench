#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m pytest -q tests
python src/falsifier.py --n 96 --n-fine 144 --output SST_Stochastic_Saturation_v0.1.0-outputs/pilot_N96
python src/make_report.py
python src/manifest.py
python - <<'PY'
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
base=Path('.')
out=base/'SST_Stochastic_Saturation_v0.1.0_outputs.zip'
with ZipFile(out,'w',ZIP_DEFLATED) as z:
  for p in sorted((base/'SST_Stochastic_Saturation_v0.1.0-outputs').rglob('*')):
    if p.is_file(): z.write(p,p.relative_to(base))
(out.with_suffix(out.suffix+'.sha256')).write_text(hashlib.sha256(out.read_bytes()).hexdigest()+'  '+out.name+'\n')
PY
