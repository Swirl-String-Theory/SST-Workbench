# app_07 Report API 1.0.0 — planned Canonical Framework v1.2.0 handoff

**Status:** proposed connector contract. Framework v1.2.0 itself is **NOT** bundled, run, connected or certified in this release.

## Ownership boundary

1. The falsifier and framework OWN numerical execution, source verification, pre-registered hypotheses, measured results, gate decisions and scientific status.
2. The framework MUST export a versioned `report_contract.json` conforming to `app07/schemas/report_contract_v1.schema.json`. Every PASS requires a declared evidence reference and textual justification. Evidence SHA-256 is distinguished from independent verification of the physics.
3. The reporting service validates the contract, draws truthful plots from supplied numbers, and prints all supplied JSON **verbatim** in BOTH the full report appendix and `contract.pdf`. It produces a full `report.pdf`, editable `report.tex`, `REPORT_RESULT.json`, checksums and small evidence ZIP.
4. app_07 NEVER executes scientific kernels, never chooses a missing gate verdict, never turns an unexecuted GPU backend into PASS, and never returns scientific certification. It does not accept `CERTIFIED` without a future separately authenticated framework certificate.
5. **Fail closed:** input JSON invalid => no PDF. Output folder must be new/empty to prevent accidental overwrites. CLI exit code 2 on validation/compilation errors. Check both exit code and response `status=PASS`.

## Offline API — recommended integration (no internet server)

Request (`report_request.json`):

```json
{
  "api_version": "1.0.0",
  "action": "render",
  "contract_path": "C:\\...\\A081_report_contract.json",
  "output_directory": "C:\\...\\A081_REPORT_OUTPUT",
  "engine": "pdflatex"
}
```

```bat
python -m app07 request --json "D:\\Run\\report_request.json" --response "D:\\Run\\report_response.json"
```

Python embedded API:

```python
from app07 import validate_contract, render_contract
from pathlib import Path
import json
contract_path = Path(r'D:\Run\report_contract.json')
validate_contract(json.loads(contract_path.read_text(encoding='utf-8')))
result = render_contract(contract_path, r'D:\Run\report_output', engine='pdflatex')
assert result['result']['framework_certification_performed'] is False
```

## Two compulsory PDF artifacts

- `report.pdf`: research question, research scope, source evidence, mathematical methods, actual runs, gate matrix, measured plots (only when observations exist), interpretation, references and **full original contract**.
- `contract.pdf`: readable, multipage printout of the **exact same original JSON bytes** shown in the appendix. Also keep `report_contract.json` and record SHA-256 on the cover/manifest.

**Scientific provenance:** if a ledger lacks experimental time-series data, app_07 does not invent a Q(t) curve. If GPU execution is blocked, its gate stays BLOCKED. A valid report is NOT a valid experimental result.

## Migration plan v1.2.0 (no direct modifications to the framework in this project)

Define a future framework adapter that serializes its existing run ledger, gate plan, scientific contract, source hashes, backend results and references into this `report_contract.json`. Validate schema, issue subprocess command, check `report_response.json`, compare source contract SHA-256 and record the returned report SHA-256 in the framework artifact manifest. The PDF never becomes the sole machine-readable evidence.

**Blind/reveal:** the framework MUST submit only the redacted BLIND contract during blind analysis, separately calling the service with revealed evidence after a legitimate reveal. Renderer must not be given target labels or private keys in the blind contract.
